#!/usr/bin/env python3
"""Runtime Data Layer — Phase 1: manual SQLite full-rebuild CLI.

Rebuilds the authoritative audit_log NDJSON into the three-table SQLite query
projection (crawl_runs / observations / events). This is a manually-invoked,
single-shot command — Phase 1 has no daemon, no scheduler, and no auto-rerun.

Run from the project root (where `pipeline`, `models`, `sources`, `tests` live):

    PYTHONIOENCODING=utf-8 python scripts/rebuild_sqlite.py --audit-dir <dir> --out <db.sqlite>

Behavior (per RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md):
  * reuses frozen audit_log.replay() — never re-parses NDJSON, run_id is taken
    from replay(), never inferred from a filename;
  * run_id=None files (missing_header without meta) are skipped from
    persistence with a warning / skipped-file diagnostic; other runs continue;
  * runs with a parseable run_id but a non-qualifying audit_status keep their
    observations but are excluded from the events query projection
    (query_eligible=0);
  * writes to a same-volume temp and atomically os.replace-swaps it over the
    target; the authoritative NDJSON is never overwritten;
  * never deletes or cancels a source/event just because it disappeared.
"""
import io
import sys
import argparse
from pathlib import Path

sys.path.insert(0, ".")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="ignore")

from chordins_core.pipeline import sqlite_store  # noqa: E402


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="Rebuild the Phase 1 SQLite query projection from audit NDJSON")
    parser.add_argument("--audit-dir", required=True,
                        help="directory containing the authoritative <prefix>-<run_id>.ndjson files")
    parser.add_argument("--out", required=True,
                        help="target SQLite file path (same-volume temp + os.replace)")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    audit_dir = Path(args.audit_dir)
    if not audit_dir.is_dir():
        print(f"ERROR audit_dir not found: {audit_dir}", file=sys.stderr)
        return 1

    print(f"=== Phase 1 rebuild ===")
    print(f"  audit-dir: {audit_dir}")
    print(f"  out      : {args.out}")

    try:
        result = sqlite_store.rebuild(audit_dir, args.out)
    except Exception as exc:
        print(f"REBUILD_ERROR={exc}", file=sys.stderr)
        print("target DB left untouched (temp cleaned, nothing replaced)", file=sys.stderr)
        return 2

    print(f"REBUILD_STATUS=OK")
    print(f"  runs_rebuilt   = {result.runs_rebuilt}")
    print(f"  files_skipped  = {result.files_skipped}")
    print(f"  observations   = {result.observations}")
    print(f"  events_projected = {result.events_projected}")

    for w in result.warnings:
        print(f"  WARNING  skipped  {w.ndjson_path}: {w.reason}")

    if result.files_skipped:
        print("NOTE: {} file(s) skipped (run_id=None); see WARNING lines. "
              "Their original NDJSON remains the authoritative evidence.".format(
                  result.files_skipped))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
