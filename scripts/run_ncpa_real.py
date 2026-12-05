#!/usr/bin/env python3
"""M6 — NCPA real-mode runner (single-source real network collection).

Fetches the live NCPA calendar through the frozen adapter's existing real
transport (``sources.ncpa.fetch_calendar``, a plain GET with no anti-bot wall
as of 2026-09; verified live 2026-11-23/24 in the M6 read-only probe), applies
the same NCPA *actual-venue* + date-window gate the offline runner already
defines, builds validated Events via the frozen ``calendar_to_events``, then
writes an isolated audit NDJSON + SQLite with the shared three-state
termination (mirrors ``run_ncpa_offline.py``).

Chain::

    ncpa.fetch_calendar(month)          # real HTTP by default (injectable)
      -> ncpa.parse_calendar            # List[DiscoveredSession]
      -> venue + window filter          # NCPA actual halls in [W0, W1]
      -> ncpa.calendar_to_events        # List[Event]
      -> audit_log -> NDJSON -> sqlite_store.rebuild -> SQLite

Design / boundaries (M6 authorization):
  * Reuses the UNCHANGED frozen ``sources.ncpa`` (``fetch_calendar`` /
    ``parse_calendar`` / ``calendar_to_events`` / ``_split_campus_hall``) and
    the shared ``run_ncpa_offline`` filter + constants + three-state
    termination, and the frozen ``pipeline.audit_log`` / ``pipeline.sqlite_store``.
  * This is a NEW isolated entry point: it does NOT touch the production
    recommendation chain, does NOT publish, and does NOT change the current
    pointer. All output goes to caller-supplied fresh directories.
  * The month fetch is injectable for offline tests only (no network in tests):
    module-level ``GET_CALENDAR`` defaults to the real ``ncpa.fetch_calendar``
    and is monkeypatched in tests to serve frozen fixture payloads.
  * Deliberately NOT implemented this stage (M6 scope): detail-page
    program/performers enrichment and wticket price/status enrichment (the
    wticket layer was observed busy, code 20000001; no retry added).
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, timedelta
from pathlib import Path

# --- Resolve the package root relative to THIS file (CWD-independent).
_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..",
                                          "chordin_event_crawler"))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)
# The real-mode runner and the offline runner share the venue/window gate.
_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

from pipeline import audit_log  # noqa: E402
from pipeline import sqlite_store  # noqa: E402
from sources import ncpa  # noqa: E402
import run_ncpa_offline as offline  # noqa: E402


# --- Reuse the offline runner's window + NCPA actual-hall gate. --------------
WINDOW_START = offline.WINDOW_START
WINDOW_END = offline.WINDOW_END
NCPA_HALLS = offline.NCPA_HALLS
filter_ncpa_sessions = offline.filter_ncpa_sessions


# --- Injectability seam for offline tests (default = real network). ----------
def _real_calendar(month: str):
    """Real HTTP calendar fetch (via the frozen adapter)."""
    return ncpa.fetch_calendar(month)


# Module-level seam: tests monkeypatch this to serve fixture content.
GET_CALENDAR = _real_calendar


def _months_in_window(window_start: date = WINDOW_START,
                      window_end: date = WINDOW_END):
    """Return the ``"YYYY-MM"`` strings that overlap [window_start, window_end]."""
    months = []
    y, m = window_start.year, window_start.month
    while (y, m) <= (window_end.year, window_end.month):
        months.append(f"{y:04d}-{m:02d}")
        m += 1
        if m > 12:
            m = 1
            y += 1
    return months


def collect_sessions(months, fetch=None):
    """Collect + venue/window-filter the NCPA actual-hall sessions for months.

    ``fetch(month)`` returns a list of DiscoveredSession (defaults to the
    module-level ``GET_CALENDAR``). A single month's transport failure yields
    [] for that month (discovery never propagates), matching the adapter.
    """
    if fetch is None:
        fetch = GET_CALENDAR
    sessions = []
    for month in months:
        sessions.extend(fetch(month))
    return filter_ncpa_sessions(sessions, WINDOW_START, WINDOW_END)


def _parse_today(value) -> date:
    if not value:
        return WINDOW_START
    return date.fromisoformat(value)


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="NCPA single-source REAL network Runtime: "
                    "live calendar -> venue/window filter -> calendar_to_events "
                    "-> audit NDJSON -> SQLite (isolated, no publish)")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD cutoff passed to calendar_to_events "
                             "(default WINDOW_START 2026-11-22)")
    parser.add_argument("--months", default=None,
                        help="comma-separated YYYY-MM months to fetch "
                             "(default: months overlapping the WINDOW window)")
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
    if today > WINDOW_END:
        print(f"WINDOW_ERROR: today {today} is after window end {WINDOW_END}",
              file=sys.stderr)
        return 2
    months = args.months.split(",") if args.months \
        else _months_in_window(WINDOW_START, WINDOW_END)

    print("=== run_ncpa_real (M6, real network) ===")
    print(f"  months       : {months}")
    print(f"  window       : {WINDOW_START} .. {WINDOW_END}")
    print(f"  audit-dir    : {audit_dir}")
    print(f"  out          : {out_db}")
    print(f"  today        : {today.isoformat()}")

    try:
        run_id, handle = audit_log.start(
            source=ncpa.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_ncpa_real@m6",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    events = None
    try:
        kept = collect_sessions(months)
        print(f"COLLECT_NCPA_HALL_IN_WINDOW: {len(kept)}")
        events = ncpa.calendar_to_events(kept, today=today)

        events_written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            events_written += 1
        outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {events_written}")

    except Exception as exc:
        terminated = None
        if events is None:
            try:
                handle.finish("full_failure", 0, 1, audit_log.now_local_iso())
                terminated = "state_a_full_failure"
            except Exception:
                try:
                    handle.abort_close()
                    terminated = "state_a_abort"
                except Exception:
                    terminated = "state_a_abort_failed"
        else:
            try:
                handle.abort_close()
                terminated = "state_b_abort"
            except Exception:
                terminated = "state_b_abort_failed"
        print(f"RUN_ERROR      : {exc}", file=sys.stderr)
        print(f"TERMINATION    : {terminated}", file=sys.stderr)
        return 3

    try:
        result = sqlite_store.rebuild(audit_dir, out_db)
    except Exception as exc:
        print(f"REBUILD_ERROR  : {exc}", file=sys.stderr)
        print("target DB left untouched (temp cleaned, nothing replaced)",
              file=sys.stderr)
        return 2

    print("REBUILD_STATUS=OK")
    print(f"  runs_rebuilt     = {result.runs_rebuilt}")
    print(f"  files_skipped    = {result.files_skipped}")
    print(f"  observations     = {result.observations}")
    print(f"  events_projected = {result.events_projected}")
    for w in result.warnings:
        print(f"  WARNING skipped {w.ndjson_path}: {w.reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
