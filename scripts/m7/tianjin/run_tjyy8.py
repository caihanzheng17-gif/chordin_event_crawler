#!/usr/bin/env python3
"""R1-E — 天津演艺网 (Tianjin) single-source Runtime (minimal integration,
three-state termination mirroring run_njsjy.py / run_gzdjy.py / run_shoac.py).

Chain::

    discover() (GET /show/?type=7&page=N, server-rendered HTML list)
      -> per-id detail (GET /show/detail/{id}, server-rendered HTML)
      -> one Event per concrete session (wall-clock YYYY-MM-DD HH:MM)
      -> PAST-DATE GATE: drop sessions before today
      -> build_event / validate / event_id / music_scope (frozen classifier)
      -> audit_log.start(source="tjyy8", ...)   # header fsync first
      -> RunHandle.append_event(e, ...)         # NDJSON event rows
      -> RunHandle.finish(outcome, emitted, ...)
      -> sqlite_store.rebuild(audit_dir, out_db)

Past-date gate (R1-E §四): only today and future concrete sessions reach
candidate processing. History must not enter merely because the list/detail
pages are still reachable. This is a *history* guard — the 30-day product WINDOW
is applied separately downstream by the frozen recommendation filter and is NOT
re-implemented here. We keep every today/future event and its source_url.

Reuse / contract (R1-E):
  * reuses the UNCHANGED frozen building blocks build_event / validate /
    make_event_id / classify / audit_log / sqlite_store.
  * Only the R1-E owner-approved CITY_TZ (天津) + _CITY_CANONICAL (天津市)
    additions were made; no other Frozen Core / normalize / classifier edits.

  * OFFLINE (default): NO network. HTML fixtures in fixtures/tjyy8/ are injected
    via the fetch seams. Unknown detail ids (no fixture) are skipped gracefully.
  * REAL mode (--real): calls the live tjyy8.com pages, same parse chain.

Honesty (verified 2026-12-09): the public server-rendered HTML exposes wall-clock
sessions (date + start_time), venue, price and an explicit ticket state
("正在售票" -> ON_SALE). We map ONLY observed page states; unknown states stay
UNKNOWN. music_scope is decided by the frozen classifier — bare "…音乐会" titles
stay NEEDS_CHECK, only true classical signals reach CLASSICAL+VERIFIED. No state
is fabricated.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import tjyy8  # noqa: E402


def _fixture_list_fetcher(fixtures_dir: Path):
    def _fetch(page: int) -> bytes:
        p = fixtures_dir / f"list_type7_page{page}.html"
        if not p.is_file():
            # No fixture for this page = empty page -> discover() stops the
            # pagination loop (matches the live site having only ~2 pages).
            return b"<html></html>"
        return p.read_bytes()
    return _fetch


def _fixture_detail_fetcher(fixtures_dir: Path):
    def _fetch(pid: str) -> bytes:
        p = fixtures_dir / f"detail_{pid}.html"
        if not p.is_file():
            raise tjyy8.TJYY8Error(f"detail fixture not found: detail_{pid}.html")
        return p.read_bytes()
    return _fetch


def _apply_past_date_gate(events: List, today: date) -> List:
    """History guard: keep only sessions dated today or later. Sessions without
    a date (defensive) are also dropped so they never enter candidate handling."""
    gate = today.isoformat()
    kept: List = []
    for e in events:
        if not e.event_date:
            continue
        if e.event_date < gate:
            continue  # historical — page reachable but must not enter
        kept.append(e)
    return kept


def _collect_events_offline(fixtures_dir: Path, today: date) -> list:
    events = tjyy8.build_all_from_fetcher(
        _fixture_list_fetcher(fixtures_dir),
        _fixture_detail_fetcher(fixtures_dir),
        today=today)
    return _apply_past_date_gate(events, today)


def _collect_events_real(today: date) -> tuple:
    events = tjyy8.build_all_from_fetcher(None, None, today=today)
    return _apply_past_date_gate(events, today), []


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "tjyy8"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="tjyy8 (天津演艺网) single-source Runtime: discover -> per-session "
                    "Events -> past-date gate -> audit NDJSON -> SQLite. "
                    "Default offline (fixtures, no network); --real = live.")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call the live tjyy8.com pages")
    parser.add_argument("--fixtures-dir", default=None)
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD (history gate boundary: keep today + future)")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    audit_dir = Path(args.audit_dir)
    out_db = args.out
    fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir \
        else _default_fixtures_dir()
    today = _parse_today(args.today)

    mode = "REAL" if args.real else "OFFLINE"
    print(f"=== run_tjyy8 (R1-E, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}  (history gate: events before today dropped)")

    try:
        run_id, handle = audit_log.start(
            source=tjyy8.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_tjyy8@r1e",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    events = None
    try:
        events = _collect_events_offline(fixtures_dir, today) \
            if not args.real else _collect_events_real(today)[0]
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
