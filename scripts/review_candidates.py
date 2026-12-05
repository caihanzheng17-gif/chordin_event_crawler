"""Local CLI for the V1.8-B0-S1 candidate review ledger."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Optional

_PKG_ROOT = Path(__file__).resolve().parent.parent / "chordin_event_crawler"
if str(_PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(_PKG_ROOT))

from pipeline import review_log  # noqa: E402

_PROCESS_EXIT_CODES = {
    review_log.EXIT_REPLACED_NOT_DURABLE: 5,
    review_log.EXIT_REPLACE_UNKNOWN: 7,
}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="review_candidates")
    parser.add_argument("operation", choices=("history", "decide", "revoke"))
    parser.add_argument("--review-file", required=True)
    parser.add_argument("--snapshot")
    parser.add_argument("--snapshot-sha256")
    parser.add_argument("--obs-a")
    parser.add_argument("--obs-b")
    parser.add_argument("--reason")
    parser.add_argument("--decision", choices=sorted(review_log.DECISIONS))
    parser.add_argument("--decision-idx", type=int)
    parser.add_argument("--actor")
    return parser


def main(argv: Optional[list[str]] = None, *, replace=None, fsync_dir=None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
        if args.operation == "history":
            if any((args.obs_a, args.obs_b, args.reason)) and not (args.obs_a and args.obs_b and args.reason):
                parser.error("candidate history requires --obs-a, --obs-b, and --reason together")
            result = review_log.history(
                args.review_file, snapshot=args.snapshot, obs_a=args.obs_a,
                obs_b=args.obs_b, reason=args.reason)
        else:
            if (not args.snapshot or not args.snapshot_sha256 or not args.obs_a
                    or not args.obs_b or not args.reason or not args.actor):
                parser.error("write operations require --snapshot, --snapshot-sha256, --obs-a, --obs-b, --reason, and --actor")
            kwargs: dict[str, Any] = {}
            if replace is not None:
                kwargs["replace"] = replace
            if fsync_dir is not None:
                kwargs["fsync_dir"] = fsync_dir
            if args.operation == "decide":
                if not args.decision:
                    parser.error("decide requires --decision")
                result = review_log.decide(args.review_file, args.snapshot, args.obs_a,
                    args.obs_b, args.reason, args.decision, args.actor,
                    expected_snapshot_sha256=args.snapshot_sha256, **kwargs)
            else:
                if args.decision_idx is None:
                    parser.error("revoke requires --decision-idx")
                result = review_log.revoke(args.review_file, args.snapshot, args.obs_a,
                    args.obs_b, args.reason, args.decision_idx, args.actor,
                    expected_snapshot_sha256=args.snapshot_sha256, **kwargs)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
        return 0
    except review_log.ReviewError as exc:
        label = str(exc.code)
        print(f"error [{label}]: {exc}", file=sys.stderr)
        if isinstance(exc.code, int):
            return exc.code
        return _PROCESS_EXIT_CODES.get(label, 1)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2


if __name__ == "__main__":
    raise SystemExit(main())
