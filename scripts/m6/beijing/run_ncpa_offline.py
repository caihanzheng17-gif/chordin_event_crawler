#!/usr/bin/env python3
"""BJ-SH-S3 — NCPA (国家大剧院) single-source OFFLINE integration point.

Only the *国家大剧院 actual venue* sessions (歌剧院 / 戏剧场 / 音乐厅 /
小剧场) in the target date window are fed to the production recommendation
chain. 北京艺术中心, 台湖剧场 / 台湖露天剧场 and every other campus are
excluded *before* ``calendar_to_events()``, from the raw calendar session's
VNAME-derived campus/hall (NOT from the built ``Event.venue`` string — the
built-string split cannot distinguish 北京艺术中心露天剧场 from the campus,
so the filter is keyed on `_split_campus_hall` output).

Chain (mirrors ``run_sso_offline.py``, BJ-SH-S2, three-state termination M2
§3.2/§6)::

    fixtures/ncpa/calendar_2026_09/10/11.json
      -> ncpa.parse_calendar        # List[DiscoveredSession] (campus + hall)
      -> venue + window filter      # keep NCPA actual halls in [W0, W1]
      -> ncpa.calendar_to_events    # List[Event] (build_event + lifecycle)
      -> audit_log.start(source="NCPA", ...)    # header + fsync first
      -> RunHandle.append_event(e, observed_at) # NDJSON event rows
      -> RunHandle.finish(outcome, n, 0, now)   # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db) # three-table SQLite

Contract / reuse (BJ-SH-S3 authorization):
  * reuses the UNCHANGED frozen ``sources.ncpa`` (``parse_calendar`` /
    ``calendar_to_events`` / ``_split_campus_hall``) and the frozen
    ``pipeline.audit_log`` / ``pipeline.sqlite_store``, and the production
    recommendation entry ``run_m4_s3_recommendations.run()`` (consumed by the
    test, mirroring BJ-SH-S2).
  * This is the ONLY new runtime entry point for NCPA this stage; it does NOT
    add an abstraction layer and does NOT modify any existing file.
  * **OFFLINE-ONLY by construction.** ``sources.ncpa`` exposes NO network path
    for the calendar fixtures — the months are read from the frozen
    ``fixtures/ncpa/`` files on disk and parsed by ``parse_calendar``. There is
    no network toggle and no path that can reach the wire.

Three-state termination (identical to the other run_*.py, M2 §3.3):
  * State A - collect/build failed before any append: ``finish("full_failure",
                0, page_errors>=1, now)``; fall back to abort_close.
  * State B - append_event() failed mid-run: MUST ``abort_close()`` (never
                finish) -> replay=incomplete -> query_eligible=0.
  * State C - normal completion: ``finish(outcome, actual_successful_appends,
                0, now)``; events_emitted is the real count.

See BJ-SH-S3-R1 (venue-boundary verification) for the per-venue breakdown:
this stage deliberately excludes 北京艺术中心 / 台湖 so the NCPA sample stays
with the 国家大剧院 actual venues only (DQ-B0 §3.2).
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, timedelta
from pathlib import Path

# --- Resolve the package root relative to THIS file (stable, CWD-independent).
_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import ncpa  # noqa: E402


# --- Target date window (inclusive, both ends). -----------------------------
WINDOW_START = date(2026, 11, 22)
WINDOW_END = date(2026, 12, 21)

# NCPA *actual* halls (the only venues that belong to the 国家大剧院 sample).
# 北京艺术中心, 台湖剧场 / 台湖露天剧场 are independent venues (DQ-B0 §3.2) and
# are excluded. 露天剧场 (open-air) is intentionally ABSENT here so an
# "北京艺术中心-露天剧场" session can never pass the venue gate.
NCPA_HALLS = {"歌剧院", "戏剧场", "音乐厅", "小剧场"}


def filter_ncpa_sessions(
    sessions,
    window_start: date = WINDOW_START,
    window_end: date = WINDOW_END,
    halls: set = NCPA_HALLS,
):
    """Keep only 国家大剧院 actual-venue sessions in the date window.

    The gate reads the VNAME-derived ``campus`` / ``venue_hall`` set by
    ``ncpa._split_campus_hall`` (mirrors BJ-SH-S3-R1) — NOT the built
    ``Event.venue`` string, so 北京艺术中心 (incl. its 露天剧场 variant) and
    台湖 can never leak in. Pure: returns a new list, never mutates input.
    """
    kept = []
    for s in sessions:
        if s.campus != ncpa.DEFAULT_VENUE:
            continue
        if s.venue_hall not in halls:
            continue
        try:
            y, m, d = (int(p) for p in s.show_date.split("-"))
            day = date(y, m, d)
        except (ValueError, TypeError):
            continue
        if not (window_start <= day <= window_end):
            continue
        kept.append(s)
    return kept


def _load_fixture_sessions(fixtures_dir: Path):
    """Parse the three frozen NCPA calendar months into DiscoveredSessions."""
    sessions = []
    for month in ("2026-09", "2026-10", "2026-11"):
        path = fixtures_dir / f"calendar_{month.replace('-', '_')}.json"
        if not path.is_file():
            raise FileNotFoundError(f"fixture not found: {path}")
        sessions.extend(ncpa.parse_calendar(path.read_bytes(), month=month))
    return sessions


def _parse_today(value) -> date:
    if not value:
        return WINDOW_START
    return date.fromisoformat(value)


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "ncpa"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="NCPA single-source offline Runtime: "
                    "fixtures -> venue/window filter -> calendar_to_events -> "
                    "audit NDJSON -> SQLite (offline-only, no network)")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/fixtures/ncpa)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD cutoff passed to calendar_to_events "
                             "(default WINDOW_START 2026-11-22); must be <= window end")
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
    fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir \
        else _default_fixtures_dir()

    print("=== run_ncpa_offline (BJ-SH-S3, offline-only) ===")
    print(f"  fixtures-dir : {fixtures_dir}")
    print(f"  window       : {WINDOW_START} .. {WINDOW_END}")
    print(f"  audit-dir    : {audit_dir}")
    print(f"  out          : {out_db}")
    print(f"  today        : {today.isoformat()}")

    # State any: create + fsync a fresh header BEFORE crawl I/O (audit_log.py
    # start() contract). A crash afterward leaves a replay-detectable incomplete.
    try:
        run_id, handle = audit_log.start(
            source=ncpa.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_ncpa_offline@bj-sh-s3",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    events = None
    try:
        # 2) Offline fixture read -> venue/window filter -> Event construction.
        #    The venue gate is applied to the SESSION list (VNAME-derived campus
        #    + hall) BEFORE calendar_to_events, per BJ-SH-S3 §三.4.
        sessions = _load_fixture_sessions(fixtures_dir)
        kept = filter_ncpa_sessions(sessions, WINDOW_START, WINDOW_END)
        print(f"SESSION_DISCARDED: {len(sessions) - len(kept)} "
              "(non-NCPA-venue or out-of-window)")
        events = ncpa.calendar_to_events(kept, today=today)

        # 3) Append each Event; count actual successful appends (State C honesty).
        events_written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            events_written += 1

        # 4) Normal completion (State C).
        outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {events_written}")

    except Exception as exc:
        # Unified single termination point (M2 §3.3).
        terminated = None
        if events is None:
            # State A: collect failed before any append -> explicit full_failure.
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
            # State B / any append-or-later failure -> abort, never finish.
            try:
                handle.abort_close()
                terminated = "state_b_abort"
            except Exception:
                terminated = "state_b_abort_failed"
        print(f"RUN_ERROR      : {exc}", file=sys.stderr)
        print(f"TERMINATION    : {terminated}", file=sys.stderr)
        return 3

    # 5) In-process rebuild (no subprocess; M2 §5).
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
