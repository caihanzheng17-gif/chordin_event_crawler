#!/usr/bin/env python3
"""BJ-SH-S5-2 — 北京音乐厅 single-source runtime entry point (offline-first).

Chain::

    fetch_list(yyyyMM)  per covered future month                   # network seam
      -> build_events(payload, today)                              # List[Event]
      -> audit_log.start(source=bmh.SOURCE_NAME, ...)              # header + fsync
      -> RunHandle.append_event(e, observed_at)                    # NDJSON event rows
      -> RunHandle.finish(outcome, emittable_count, 0, now)        # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)                   # three-table SQLite

This is the ONLY new Runtime entry point for 北京音乐厅, mirroring
``run_szyyt.py`` (Phase 2 S2) three-state termination.  It reuses the unchanged
frozen ``sources.beijing_music_hall`` / ``pipeline.audit_log`` /
``pipeline.sqlite_store`` exactly — no adapter, schema, or core change.

Month window: we fetch each natural month ``YYYY-MM`` that intersects the
inclusive recommendation window ``[today, today+WINDOW_DAYS]`` using the
existing ``pipeline.recommendation_filter.WINDOW_DAYS`` (30) constant.  Each
month is requested exactly once; the range spans month/year boundaries as
needed and always includes the window-end month.  Months are aggregated so
``build_events`` runs once per fetched month payload with the same ``today``
past-date gate the adapter already applies.

Three-state termination (mirrors run_szyyt.py, Phase 2 S2 design §3.2):
  * State A - fetch/build failed before any append: ``finish("full_failure",
               0, 1, now)`` (query_eligible may be 1, but zero event rows).
  * State B - append_event() failed mid-run: MUST ``abort_close()`` (never
               finish) -> replay=incomplete -> query_eligible=0.
  * State C - normal completion: ``finish(outcome, actual_successful_appends,
               0, now)``; events_emitted is the real append count.
"""

import argparse
from datetime import date, datetime, timedelta
import os
from pathlib import Path
import sys


# --- Resolve the package root relative to THIS file (stable, CWD-independent).
_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.pipeline.recommendation_filter import WINDOW_DAYS  # noqa: E402
from chordins_core.sources import beijing_music_hall as bmh  # noqa: E402


def _months_in_window(today: date, window_days: int = WINDOW_DAYS) -> list[str]:
    """Natural months ``YYYY-MM`` intersecting the inclusive window
    ``[today, today+window_days]``, in ascending order, no duplicates.

    Each month is yielded once.  Spans year/month boundaries and always
    includes the window-end month.  Example: today=2026-11-15, +30 -> the
    window end 2026-12-15, so months = ["2026-11", "2026-12"].
    """
    end_day = today + timedelta(days=window_days)
    months: list[str] = []
    cursor = today.replace(day=1)
    while cursor <= end_day:
        months.append(cursor.strftime("%Y-%m"))
        # advance to the first day of the next month
        if cursor.month == 12:
            cursor = cursor.replace(year=cursor.year + 1, month=1, day=1)
        else:
            cursor = cursor.replace(month=cursor.month + 1, day=1)
    return months


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="北京音乐厅 single-source E2E: fetch -> build_events -> audit NDJSON -> SQLite")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD past-date gate + window anchor; default date.today()")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    audit_dir = Path(args.audit_dir)
    out_db = args.out
    today = _parse_today(args.today)

    print(f"=== run_beijing_music_hall (BJ-SH-S5-2) ===")
    print(f"  audit-dir  : {audit_dir}")
    print(f"  out        : {out_db}")
    print(f"  today      : {today.isoformat()}")
    print(f"  window     : [{today.isoformat()} .. {(today + timedelta(days=WINDOW_DAYS)).isoformat()}] ({WINDOW_DAYS} days)")

    # State any: create + fsync a fresh header BEFORE network I/O (audit_log.py
    # contract; ordering matches run_szyyt.py). A crash/network failure yields a
    # replay-detectable `incomplete` run.
    try:
        run_id, handle = audit_log.start(
            source=bmh.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_beijing_music_hall@bj-sh-s5-2",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    months = _months_in_window(today)
    print(f"MONTHS        : {', '.join(months)}")

    crawled_events = None
    try:
        # 2) Fetch each covered month once and aggregate build_events results.
        #    crawled_events stays None until the ENTIRE fetch+build phase succeeds,
        #    so a fetch/build failure below is a State A (full_failure), never a
        #    State B (no event appended yet).  Mirrors run_szyyt.py semantics.
        aggregated: list = []
        for yyyy_mm in months:
            payload = bmh.fetch_list(yyyy_mm)
            # Opt in to official programme evidence: fetch each project's detail
            # 曲目 block and pass it to classification (best-effort — a failed
            # detail fetch falls back to title-only, never crashes).
            aggregated.extend(bmh.build_events(
                payload, today=today, program_fetch=bmh.fetch_project_detail,
            ))
        crawled_events = aggregated

        # 3) Append each Event; count actual successful appends (State C honesty).
        events_written = 0
        for event in crawled_events:
            handle.append_event(event, audit_log.now_local_iso())
            events_written += 1

        # 4) Normal completion (State C): events_emitted == real append count.
        outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {events_written}")

    except Exception as exc:
        # Unified single termination point (mirrors run_szyyt.py design §3.2).
        if handle.events_recorded == 0 and crawled_events is None:
            # State A: fetch/build failed before any append -> explicit full_failure.
            try:
                handle.finish("full_failure", 0, 1, audit_log.now_local_iso())
            except Exception:
                try:
                    handle.abort_close()
                except Exception:
                    pass
        else:
            # State B / any append-or-later failure -> abort, never finish.
            try:
                handle.abort_close()
            except Exception:
                pass
        print(f"RUN_ERROR      : {exc}", file=sys.stderr)
        print(f"TERMINATION    : state-B abort_close -> incomplete"
              if handle.events_recorded > 0 else
              f"TERMINATION    : state-A full_failure -> complete(0 events)",
              file=sys.stderr)
        return 3

    # 5) In-process rebuild (no subprocess; design §5).
    try:
        result = sqlite_store.rebuild(audit_dir, out_db)
    except Exception as exc:
        print(f"REBUILD_ERROR  : {exc}", file=sys.stderr)
        print("target DB left untouched (temp cleaned, nothing replaced)", file=sys.stderr)
        return 2

    print(f"REBUILD_STATUS=OK")
    print(f"  runs_rebuilt     = {result.runs_rebuilt}")
    print(f"  files_skipped    = {result.files_skipped}")
    print(f"  observations     = {result.observations}")
    print(f"  events_projected = {result.events_projected}")
    for w in result.warnings:
        print(f"  WARNING skipped {w.ndjson_path}: {w.reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
