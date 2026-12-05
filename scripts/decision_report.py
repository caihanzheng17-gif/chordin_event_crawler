"""Read-only decision report over the frozen B0-S1 review ledger (V1.8-B1 S4).

This CLI renders, for a verified candidate-export snapshot, a human-readable
*decision report*: for each candidate it shows the candidate key, the derived
current status, and the full DECIDE/REVOKE decision chain — always taken
verbatim from the frozen ``pipeline.review_log.history()``. It deliberately
shows NO event details (unlike S1/S2); it consumes ``history()`` state directly
and never re-implements state derivation or revocation association.

Guarantees / boundaries:
  * Read-only: no ledger write, no lock, no temp file, no snapshot write.
  * Only the public frozen ``history()`` API is used. No private helpers from
    ``review_log``, S1 or S2 are imported or copied.
  * The report is bound to an exact snapshot byte SHA-256 and is withheld
    entirely when that snapshot cannot be verified or the candidate filter
    did not apply — so a report can never misattribute cross-snapshot or
    unfiltered ledger rows to a candidate.
  * ``UNSEEN`` with ``record_count: 0`` (never decided) is distinguished from
    ``UNSEEN`` with ``record_count > 0`` (all decisions revoked).
  * Decision reports do NOT merge or confirm candidates; ``merged`` /
    ``confirmed`` semantics are untouched.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

_REPO_ROOT = Path(__file__).resolve().parent.parent
_PKG_ROOT = _REPO_ROOT / "chordin_event_crawler"
for _path in (_REPO_ROOT, _PKG_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from pipeline import review_log  # noqa: E402

# Frozen process-exit mapping for the two durability semantics (B0-S1 / S3
# contract): 5A -> 5, 5B -> 7. This read-only report never reaches them (no
# writes), but the mapping is kept for faithful error propagation.
_PROCESS_EXIT_CODES = {
    str(review_log.EXIT_REPLACED_NOT_DURABLE): 5,
    str(review_log.EXIT_REPLACE_UNKNOWN): 7,
}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="decision_report")
    parser.add_argument("--review-file", required=True)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--obs-a")
    parser.add_argument("--obs-b")
    parser.add_argument("--reason")
    return parser


def _read_snapshot(path: Path) -> tuple[bytes, dict[str, Any]]:
    """Read snapshot bytes and parse the candidate-export document.

    Mirror of the S1/S2 read; used only to enumerate candidates for display.
    The authoritative candidate resolution / state binding is still performed
    by the frozen ``history()``."""

    try:
        data = path.read_bytes()
    except OSError as exc:
        raise review_log.ReviewError(f"cannot read candidate snapshot: {exc}") from exc
    doc = json.loads(data.decode("utf-8"))
    if not isinstance(doc, dict) or not isinstance(doc.get("candidates"), list):
        raise review_log.ReviewError("snapshot must be a candidate-export object with a candidates array")
    return data, doc


def _candidate_row(doc: dict[str, Any], obs_a: str, obs_b: str,
                   reason: Optional[str]) -> dict[str, Any]:
    """Return the single snapshot candidate row for the requested unordered pair.

    This is a display lookup only. ``history()`` has already performed the
    authoritative resolution (raising code 2 when not exactly one row), so this
    lookup is guaranteed to find exactly one row when we reach it with a
    ``candidate_filter_applied`` result."""

    wanted = {obs_a, obs_b}
    matches = []
    for row in doc["candidates"]:
        if not isinstance(row, dict):
            continue
        a, b = row.get("obs_a"), row.get("obs_b")
        if not isinstance(a, str) or not isinstance(b, str):
            continue
        if {a, b} == wanted and (reason is None or row.get("reason") == reason):
            matches.append(row)
    if len(matches) != 1:
        raise review_log.ReviewError(
            "candidate pair does not resolve to exactly one candidate in snapshot")
    return matches[0]


def _format_event(row: dict[str, Any]) -> str:
    if row["action"] == "DECIDE":
        return f"    DECIDE #{row['decision_idx']} {row['decision']} — actor={row['actor']} @ {row['at']}"
    return f"    REVOKE -> #{row['revokes_decision_idx']} — actor={row['actor']} @ {row['at']}"


def _status_line(key: tuple[str, str, str, str], history_item: Optional[dict[str, Any]],
                 selected: bool) -> list[str]:
    """Render one candidate's decision line from its (possibly absent) history item.

    ``history()`` only emits entries for candidates that have ledger events; an
    absent entry means no decisions were ever recorded for that candidate
    (``UNSEEN`` with ``record_count: 0``). A present entry carries ``status``,
    ``record_count`` and the ``events`` chain verbatim from ``history()``."""

    if history_item is None:
        status, count, events = "UNSEEN", 0, []
    else:
        status, count, events = (
            history_item["status"], history_item["record_count"], history_item["events"])
    lines = [f"candidate: {key[1]} <-> {key[2]} | {key[3]}",
             f"  status: {status}",
             f"  record_count: {count}"]
    if count == 0:
        lines.append("  decision_history: none")
    else:
        lines.append("  decision_history (ledger append order; at is display-only):")
        lines.extend(_format_event(event) for event in events)
    return lines


def _withheld_message() -> str:
    return "\n".join([
        "snapshot_status: snapshot_unverifiable",
        "candidate_filter_applied: false",
        "决定报告抑制：快照不可核验，未应用候选过滤；不把可能未过滤的台账归属到候选。",
        "如需全台账历史，请改用 B0-S1 history JSON 命令并自行确认其范围。",
        "",
    ])


def _generated_at() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _render(doc: dict[str, Any], sha: str, snapshot_path: Path,
            ledger_result: dict[str, Any], selected: Optional[dict[str, Any]],
            generated_at: str) -> str:
    history_by_key = {
        tuple(item["candidate_key"]): item
        for item in ledger_result.get("candidates", [])
    }
    rows = [selected] if selected is not None else doc["candidates"]
    lines = [
        f"snapshot_sha256: {sha}",
        "snapshot_status: verified",
        f"path_hint: {snapshot_path} (locator only; not identity)",
        f"report_scope: {'single-candidate' if selected is not None else 'snapshot'}",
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
        lines.append("")
        lines.extend(_status_line(key, history_by_key.get(key), selected is not None))
    lines.extend([
        "",
        "Decision reports do not merge or confirm candidates. "
        "merged/confirmed are not changed by any decision.",
        f"[generated: {generated_at}] (报告生成时间，非审核时间)",
    ])
    return "\n".join(lines) + "\n"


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

        # First query scoped to the snapshot; never render unfiltered rows.
        result = review_log.history(review_file, snapshot=snapshot_path)
        if result["snapshot_status"] != "verified" or not result.get("snapshot_sha256"):
            sys.stdout.write(_withheld_message())
            return review_log.EXIT_OK

        first_sha = result["snapshot_sha256"]
        _, doc = _read_snapshot(snapshot_path)
        doc_sha = review_log.snapshot_sha256(snapshot_path.read_bytes())
        if doc_sha != first_sha:
            raise review_log.ReviewError(
                "snapshot changed while the report was being assembled; report withheld")

        selected = None
        if args.obs_a is not None:
            # history() resolves the candidate authoritatively and raises code 2
            # if the pair does not resolve to exactly one row.
            selected = _candidate_row(doc, args.obs_a, args.obs_b, args.reason)
            result = review_log.history(
                review_file, snapshot=snapshot_path,
                obs_a=args.obs_a, obs_b=args.obs_b, reason=args.reason)
            if (result.get("snapshot_status") != "verified"
                    or result.get("snapshot_sha256") != doc_sha
                    or not result.get("candidate_filter_applied")):
                raise review_log.ReviewError(
                    "snapshot changed or candidate filter was not applied; report withheld")

        # Final guard: ensure candidate descriptions and history refer to the
        # exact same snapshot bytes.
        final_sha = review_log.snapshot_sha256(snapshot_path.read_bytes())
        if final_sha != doc_sha:
            raise review_log.ReviewError(
                "snapshot changed while the report was being assembled; report withheld")

        sys.stdout.write(_render(doc, doc_sha, snapshot_path, result, selected, _generated_at()))
        return review_log.EXIT_OK
    except review_log.ReviewError as exc:
        label = str(exc.code)
        if label in {str(review_log.EXIT_REPLACED_NOT_DURABLE),
                     str(review_log.EXIT_REPLACE_UNKNOWN)}:
            print(f"error [{label}]: {exc}", file=sys.stderr)
            return _PROCESS_EXIT_CODES.get(label, 1)
        print(f"error [{label}]: {exc}", file=sys.stderr)
        return exc.code if isinstance(exc.code, int) else 1
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"error [2]: {exc}", file=sys.stderr)
        return review_log.EXIT_INVALID
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else review_log.EXIT_INVALID


if __name__ == "__main__":
    raise SystemExit(main())
