"""Human-oriented DECIDE/REVOKE wrapper over the frozen B0-S1 ledger API."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Callable, Optional

_PKG_ROOT = Path(__file__).resolve().parent.parent / "chordin_event_crawler"
_REPO_ROOT = Path(__file__).resolve().parent.parent
for _path in (_REPO_ROOT, _PKG_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from pipeline import review_log  # noqa: E402
from scripts import review_candidates as _frozen_cli  # noqa: E402


def _add_common_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--review-file", required=True)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--obs-a", required=True)
    parser.add_argument("--obs-b", required=True)
    parser.add_argument("--reason", required=True, choices=sorted(review_log.REASONS))
    parser.add_argument("--actor", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--yes", action="store_true",
                      help="explicitly skip interactive confirmation")
    mode.add_argument("--preview", action="store_true",
                      help="show a read-only preview and exit without writing")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="record_decision")
    commands = parser.add_subparsers(dest="operation", required=True)
    decide_parser = commands.add_parser("decide", help="record ACCEPT/REJECT/DEFER")
    _add_common_arguments(decide_parser)
    decide_parser.add_argument("--decision", required=True,
                               choices=sorted(review_log.DECISIONS))

    revoke_parser = commands.add_parser("revoke", help="revoke a prior decision")
    _add_common_arguments(revoke_parser)
    revoke_parser.add_argument("--decision-idx", required=True, type=int)
    return parser


def _read_expected_hash(snapshot: Path) -> str:
    try:
        data = snapshot.read_bytes()
    except OSError as exc:
        raise review_log.ReviewError(f"cannot read candidate snapshot: {exc}") from exc
    return review_log.snapshot_sha256(data)


def _candidate_history(args: argparse.Namespace, expected_sha: str) -> dict[str, Any]:
    result = review_log.history(
        args.review_file,
        snapshot=args.snapshot,
        obs_a=args.obs_a,
        obs_b=args.obs_b,
        reason=args.reason,
    )
    if (result.get("snapshot_status") != "verified"
            or result.get("snapshot_sha256") != expected_sha
            or not result.get("candidate_filter_applied")):
        raise review_log.ReviewError(
            "snapshot changed or candidate could not be verified; no write attempted")
    if len(result.get("candidates", [])) > 1:
        raise review_log.ReviewError("candidate history is not unique")
    return result


def _candidate_key(args: argparse.Namespace, expected_sha: str,
                   result: dict[str, Any]) -> Optional[tuple[str, str, str, str]]:
    candidates = result.get("candidates", [])
    if candidates:
        return tuple(candidates[0]["candidate_key"])
    # With no prior events, history() validates the unordered pair but returns
    # no canonical row. Do not mislabel the caller's order as canonical.
    return None


def _preview_text(args: argparse.Namespace, expected_sha: str,
                  result: dict[str, Any]) -> str:
    key = _candidate_key(args, expected_sha, result)
    candidates = result.get("candidates", [])
    status = candidates[0]["status"] if candidates else result.get("status", "UNSEEN")
    count = candidates[0]["record_count"] if candidates else 0
    lines = [
        f"operation: {args.operation.upper()}",
        f"snapshot_sha256: {expected_sha}",
        (f"candidate_key: ({key[0]}, {key[1]}, {key[2]}, {key[3]})" if key else
         f"candidate_pair_requested: {{{args.obs_a}, {args.obs_b}}} (unordered; canonical order resolved by B0-S1)"),
        f"current_status: {status}",
        f"history_record_count: {count}",
    ]
    if args.operation == "decide":
        lines.append(f"requested_decision: {args.decision}")
    else:
        lines.append(f"requested_revoke_decision_idx: {args.decision_idx}")
    lines.append(f"actor: {args.actor}")
    if args.preview:
        lines.append("preview_only: true; no write performed")
    else:
        lines.append("This preview is not a write; frozen B0-S1 will revalidate before committing.")
    return "\n".join(lines) + "\n"


def _matching_history_row(result: dict[str, Any], key: tuple[str, str, str, str]
                          ) -> Optional[dict[str, Any]]:
    return next((candidate for candidate in result.get("candidates", [])
                 if tuple(candidate.get("candidate_key", ())) == key), None)


def _readback_observation(review_file: Path, expected_sha: str,
                          args: argparse.Namespace) -> str:
    """Return a non-attributing observation of current ledger state for 5A/5B."""
    try:
        result = review_log.history(review_file)
    except review_log.ReviewError as exc:
        return f"Readback unavailable ({exc}); this does not resolve the write outcome."
    pair = {args.obs_a, args.obs_b}
    rows = [candidate for candidate in result.get("candidates", [])
            if candidate.get("candidate_key", (None,))[0] == expected_sha
            and {candidate["candidate_key"][1], candidate["candidate_key"][2]} == pair
            and candidate["candidate_key"][3] == args.reason]
    if len(rows) == 1:
        row = rows[0]
        return (f"Current ledger observation (not attributed to this operation): "
                f"status={row['status']}, record_count={row['record_count']}.")
    if not rows:
        return ("No matching candidate record is visible in the current ledger read; "
                "this does not prove the operation was not committed.")
    return "Multiple matching ledger rows are visible; stop for manual inspection."


def _confirm(input_fn: Callable[[], str]) -> bool:
    print("Confirm this operation? [y/N] ", end="", file=sys.stderr, flush=True)
    try:
        answer = input_fn()
    except EOFError:
        return False
    return answer.strip().lower() in {"y", "yes"}


def _write_kwargs(replace: Optional[Callable[..., Any]],
                  fsync_dir: Optional[Callable[..., Any]]) -> dict[str, Any]:
    kwargs: dict[str, Any] = {}
    if replace is not None:
        kwargs["replace"] = replace
    if fsync_dir is not None:
        kwargs["fsync_dir"] = fsync_dir
    return kwargs


def main(argv: Optional[list[str]] = None, *, input_fn: Optional[Callable[[], str]] = None,
         replace: Optional[Callable[..., Any]] = None,
         fsync_dir: Optional[Callable[..., Any]] = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
        if not args.actor.strip():
            parser.error("--actor must be non-empty")
        if args.operation == "revoke" and args.decision_idx <= 0:
            parser.error("--decision-idx must be a positive integer")

        snapshot = Path(args.snapshot)
        review_file = Path(args.review_file)
        expected_sha = _read_expected_hash(snapshot)
        before = _candidate_history(args, expected_sha)
        preview = _preview_text(args, expected_sha, before)

        if args.preview:
            sys.stdout.write(preview)
            return review_log.EXIT_OK

        if not args.yes:
            confirmer = input if input_fn is None else input_fn
            if not _confirm(confirmer):
                print("Cancelled; no write performed.", file=sys.stderr)
                return review_log.EXIT_INVALID

        kwargs = _write_kwargs(replace, fsync_dir)
        try:
            if args.operation == "decide":
                written = review_log.decide(
                    review_file, snapshot, args.obs_a, args.obs_b, args.reason,
                    args.decision, args.actor,
                    expected_snapshot_sha256=expected_sha, **kwargs,
                )
            else:
                written = review_log.revoke(
                    review_file, snapshot, args.obs_a, args.obs_b, args.reason,
                    args.decision_idx, args.actor,
                    expected_snapshot_sha256=expected_sha, **kwargs,
                )
        except review_log.ReviewError as exc:
            label = str(exc.code)
            if label in {str(review_log.EXIT_REPLACED_NOT_DURABLE),
                         str(review_log.EXIT_REPLACE_UNKNOWN)}:
                observation = _readback_observation(review_file, expected_sha, args)
                if label == str(review_log.EXIT_REPLACED_NOT_DURABLE):
                    print(f"error [5A]: {exc}", file=sys.stderr)
                    print("File replacement occurred, but directory durability is unconfirmed. "
                          "Check history; do not retry blindly.", file=sys.stderr)
                else:
                    print(f"error [5B]: {exc}", file=sys.stderr)
                    print("Replacement outcome is unknown. Stop and inspect manually; "
                          "do not retry blindly.", file=sys.stderr)
                print(observation, file=sys.stderr)
                return _frozen_cli._PROCESS_EXIT_CODES[label]
            print(f"error [{label}]: {exc}", file=sys.stderr)
            return exc.code if isinstance(exc.code, int) else 1

        try:
            after = review_log.history(review_file)
        except review_log.ReviewError as exc:
            print(f"Write completed, but ledger readback failed: {exc}", file=sys.stderr)
            return exc.code if isinstance(exc.code, int) else review_log.EXIT_INVALID

        key = (written["snapshot_sha256"], written["candidate"]["obs_a"],
               written["candidate"]["obs_b"], written["candidate"]["reason"])
        current = _matching_history_row(after, key)
        if current is None:
            print("Write completed, but the committed candidate was not present in readback; "
                  "do not retry blindly.", file=sys.stderr)
            return review_log.EXIT_INVALID

        sys.stdout.write(preview)
        sys.stdout.write(f"write_record: {written['action']}\n")
        if written["action"] == "DECIDE":
            sys.stdout.write(f"decision_idx: {written['decision_idx']}\n")
        else:
            sys.stdout.write(f"revokes_decision_idx: {written['revokes_decision_idx']}\n")
        sys.stdout.write(f"readback_status: {current['status']}\n")
        sys.stdout.write(f"readback_record_count: {current['record_count']}\n")
        for event in current["events"]:
            if event["action"] == "DECIDE":
                sys.stdout.write(f"event: DECIDE #{event['decision_idx']} {event['decision']}\n")
            else:
                sys.stdout.write(f"event: REVOKE -> #{event['revokes_decision_idx']}\n")
        sys.stdout.write("Candidate review does not merge or confirm candidates.\n")
        return review_log.EXIT_OK
    except review_log.ReviewError as exc:
        print(f"error [{exc.code}]: {exc}", file=sys.stderr)
        return exc.code if isinstance(exc.code, int) else _frozen_cli._PROCESS_EXIT_CODES.get(str(exc.code), 1)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else review_log.EXIT_INVALID
    except OSError as exc:
        print(f"error [2]: {exc}", file=sys.stderr)
        return review_log.EXIT_INVALID


if __name__ == "__main__":
    raise SystemExit(main())
