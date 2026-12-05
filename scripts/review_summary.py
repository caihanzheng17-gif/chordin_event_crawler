"""Read-only, human-readable summary of a candidate snapshot's review history.

This is a separate S2 CLI. It never writes the ledger or candidate snapshot and
does not expose the B0-S1 decide/revoke operations.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

_PKG_ROOT = Path(__file__).resolve().parent.parent / "chordin_event_crawler"
if str(_PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(_PKG_ROOT))

from pipeline import review_log  # noqa: E402


_EVENT_FIELDS = (
    "event_name", "city", "event_date", "start_time", "venue",
    "performers", "soloists", "conductor",
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="review_summary")
    parser.add_argument("--review-file", required=True)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--obs-a")
    parser.add_argument("--obs-b")
    parser.add_argument("--reason")
    return parser


def _read_snapshot(path: Path) -> tuple[bytes, dict[str, Any]]:
    data = path.read_bytes()
    doc = json.loads(data.decode("utf-8"))
    if not isinstance(doc, dict) or not isinstance(doc.get("candidates"), list):
        raise ValueError("snapshot must be a candidate-export object with a candidates array")
    return data, doc


def _matching_candidate(doc: dict[str, Any], obs_a: str, obs_b: str,
                        reason: Optional[str]) -> dict[str, Any]:
    """S1-equivalent candidate resolver (R2 copy; parity tested against S1)."""
    wanted = {obs_a, obs_b}
    matches = []
    for row in doc["candidates"]:
        if not isinstance(row, dict):
            continue
        a, b = row.get("obs_a"), row.get("obs_b")
        if (isinstance(a, str) and isinstance(b, str) and {a, b} == wanted
                and (reason is None or row.get("reason") == reason)):
            matches.append(row)
    if len(matches) != 1:
        raise review_log.ReviewError(
            "candidate pair does not resolve to exactly one candidate in snapshot")
    row = matches[0]
    if row.get("reason") not in review_log.REASONS:
        raise review_log.ReviewError("snapshot candidate has an unsupported reason")
    return row


def _observation_map(doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """S1-equivalent observations validator (R2 copy; parity tested against S1)."""
    observations = doc.get("observations", [])
    if not isinstance(observations, list):
        raise review_log.ReviewError("snapshot observations must be an array")
    result: dict[str, dict[str, Any]] = {}
    for row in observations:
        if not isinstance(row, dict) or not isinstance(row.get("obs_id"), str):
            raise review_log.ReviewError("snapshot contains an invalid observation row")
        obs_id = row["obs_id"]
        if obs_id in result:
            raise review_log.ReviewError(f"snapshot contains duplicate obs_id: {obs_id}")
        result[obs_id] = row
    return result


def _event_summary(observation: Optional[dict[str, Any]]) -> str:
    """S1-equivalent event summary (R2 copy; parity tested against S1)."""
    if observation is None:
        return "observation details unavailable in this snapshot"
    bits = [f"source={observation.get('source', 'unknown')}"]
    event = observation.get("event")
    if isinstance(event, dict):
        bits.extend(f"{key}={event[key]}" for key in _EVENT_FIELDS
                    if event.get(key) not in (None, ""))
    else:
        bits.append("event snapshot unavailable")
    return "; ".join(bits)


def _format_event(row: dict[str, Any]) -> str:
    if row["action"] == "DECIDE":
        detail = f"DECIDE #{row['decision_idx']} {row['decision']}"
    else:
        detail = f"REVOKE -> #{row['revokes_decision_idx']}"
    return f"  {detail} — actor={row['actor']} @ {row['at']}"


def _format_flag(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _render(doc: dict[str, Any], sha: str, snapshot_path: Path,
            ledger_result: dict[str, Any], selected: Optional[dict[str, Any]],
            generated_at: str) -> str:
    observations = _observation_map(doc)
    rows = [selected] if selected is not None else doc["candidates"]
    history_by_key = {
        tuple(item["candidate_key"]): item
        for item in ledger_result.get("candidates", [])
    }
    lines = [
        f"snapshot_sha256: {sha}",
        "snapshot_status: verified",
        f"path_hint: {snapshot_path} (locator only; not identity)",
        f"summary_scope: {'single-candidate' if selected is not None else 'snapshot'}",
        f"candidate_filter_applied: {str(selected is not None).lower()}",
        f"candidate_count: {len(rows)}",
    ]
    for row in rows:
        if not isinstance(row, dict):
            raise review_log.ReviewError("snapshot contains an invalid candidate row")
        a, b, reason = row.get("obs_a"), row.get("obs_b"), row.get("reason")
        if not all(isinstance(value, str) for value in (a, b, reason)):
            raise review_log.ReviewError("snapshot candidate is missing obs_a/obs_b/reason")
        if reason not in review_log.REASONS:
            raise review_log.ReviewError("snapshot candidate has an unsupported reason")
        key = (sha, a, b, reason)
        history = history_by_key.get(key, {"status": "UNSEEN", "record_count": 0, "events": []})
        lines.extend([
            "",
            f"candidate: {a} <-> {b} | {reason}",
            f"status: {history['status']}",
            f"record_count: {history['record_count']}",
            f"merged: {_format_flag(row.get('merged', 'not present'))}",
            f"confirmed: {_format_flag(row.get('confirmed', 'not present'))}",
            f"  side_a: {_event_summary(observations.get(a))}",
            f"  side_b: {_event_summary(observations.get(b))}",
        ])
        evidence = row.get("bridge_evidence")
        if evidence is not None:
            lines.append("  bridge_evidence: " + json.dumps(
                evidence, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
        events = history.get("events", [])
        if events:
            lines.append("  history (ledger append order; at is display-only):")
            lines.extend(_format_event(event) for event in events)
        else:
            lines.append("  history: none")
    lines.extend([
        "",
        "Candidate reviews do not merge or confirm candidates.",
        f"[generated: {generated_at}] (摘要生成时间，非审核时间)",
    ])
    return "\n".join(lines) + "\n"


def _generated_at() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _withheld_snapshot_message() -> str:
    return "\n".join([
        "snapshot_status: snapshot_unverifiable",
        "candidate_filter_applied: false",
        "摘要抑制：快照不可核验，未应用候选过滤；不把可能的未过滤台账归属到候选。",
        "如需全台账历史，请改用 B0-S1 history JSON 命令并自行确认其范围。",
        "",
    ])


def main(argv: Optional[list[str]] = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
        if bool(args.obs_a) != bool(args.obs_b):
            parser.error("--obs-a and --obs-b must be supplied together")
        if args.reason is not None and args.obs_a is None:
            parser.error("--reason requires --obs-a and --obs-b")

        review_file = Path(args.review_file)
        snapshot_path = Path(args.snapshot)
        # With no candidate filter, history() scopes events to the exact
        # snapshot hash and preserves B0-S1's append order and derived states.
        result = review_log.history(review_file, snapshot=snapshot_path)
        if result["snapshot_status"] != "verified" or not result.get("snapshot_sha256"):
            sys.stdout.write(_withheld_snapshot_message())
            return review_log.EXIT_OK

        first_sha = result["snapshot_sha256"]
        snapshot_bytes, doc = _read_snapshot(snapshot_path)
        doc_sha = review_log.snapshot_sha256(snapshot_bytes)
        if doc_sha != first_sha:
            raise review_log.ReviewError(
                "snapshot changed while the summary was being assembled; summary withheld")

        selected = None
        if args.obs_a is not None:
            selected = _matching_candidate(doc, args.obs_a, args.obs_b, args.reason)
            result = review_log.history(
                review_file, snapshot=snapshot_path,
                obs_a=args.obs_a, obs_b=args.obs_b, reason=args.reason)
            if (result.get("snapshot_status") != "verified"
                    or result.get("snapshot_sha256") != doc_sha
                    or not result.get("candidate_filter_applied")):
                raise review_log.ReviewError(
                    "snapshot changed or candidate filter was not applied; summary withheld")

        final_sha = review_log.snapshot_sha256(snapshot_path.read_bytes())
        if final_sha != doc_sha:
            raise review_log.ReviewError(
                "snapshot changed while the summary was being assembled; summary withheld")

        sys.stdout.write(_render(doc, doc_sha, snapshot_path, result, selected, _generated_at()))
        return review_log.EXIT_OK
    except review_log.ReviewError as exc:
        print(f"error [{exc.code}]: {exc}", file=sys.stderr)
        return exc.code if isinstance(exc.code, int) else 7
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"error [2]: {exc}", file=sys.stderr)
        return review_log.EXIT_INVALID
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else review_log.EXIT_INVALID


if __name__ == "__main__":
    raise SystemExit(main())
