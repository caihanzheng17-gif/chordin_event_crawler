#!/usr/bin/env python3
"""ZJSO — 浙江交响乐团 single-source Runtime (minimal integration, three-state
termination mirroring run_tjyy8.py / run_njsjy.py / run_shoac.py).

Chain::

    sitemap (wp-sitemap-posts-tribe_events-1.xml)   # discover event detail URLs
    + iCal (/yugao/?ical=1)                         # structured start/end/summary/
                                                    # description/location
      -> per-event detail JSON-LD (confirm scheduling/absolute date)
      -> de-dup -> one Event per concrete scheduled performance
      -> PAST-DATE GATE: drop events before today
      -> build_event / validate / event_id / music_scope (frozen classifier)
      -> audit_log.start(source="zjso", ...)
      -> RunHandle.append_event(e)                   # NDJSON event rows
      -> RunHandle.finish(outcome, emitted, ...)
      -> sqlite_store.rebuild(audit_dir, out_db)

Past-date gate (mirrors R1-E §四): only today and future events reach candidate
processing; history must not enter merely because pages remain reachable. The
30-day product WINDOW is applied separately downstream by the frozen
recommendation filter and is NOT re-implemented here.

Reuse / contract:
  * reuses the UNCHANGED frozen building blocks build_event / validate /
    make_event_id / classify / audit_log / sqlite_store.
  * Only the ZJSO owner-approved CITY_TZ (杭州) + normalize._CITY_CANONICAL
    (杭州市) additions were made; no other Frozen Core / normalize / classifier edits.

  * OFFLINE (default): NO network. Fixtures in fixtures/zjso/ (the real captured
    sitemap XML, yugao.ics and event detail HTML) are injected via fetch seams.
  * REAL mode (--real): calls the live zjso.org structured surfaces.

Honesty (verified 2026-12-15): the official Tribe Events surfaces expose absolute
date + start_time (Asia/Shanghai), venue, full programme and performer names;
ticket status is NOT published (no on-sale state) -> stays UNKNOWN, which never
blocks a real event from the recommendation path. music_scope is decided by the
frozen classifier — a "…音乐会" title alone stays undetermined; genuine
repertoire signals (女高音/男高音/合唱/作曲家…) drive CLASSICAL. No state is
fabricated; cancelled/non-scheduled events are filtered.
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
from chordins_core.sources import zjso  # noqa: E402


def _fixture_sitemap_fetcher(fixtures_dir: Path):
    def _fetch() -> bytes:
        p = fixtures_dir / "wp-sitemap-posts-tribe_events-1.xml"
        if not p.is_file():
            return b"<urlset/>"
        return p.read_bytes()
    return _fetch


def _fixture_ical_fetcher(fixtures_dir: Path):
    def _fetch() -> bytes:
        p = fixtures_dir / "yugao.ics"
        if not p.is_file():
            return b"BEGIN:VCALENDAR\nEND:VCALENDAR"
        return p.read_bytes()
    return _fetch


def _fixture_detail_fetcher(fixtures_dir: Path):
    def _fetch(url: str) -> Optional[dict]:
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        p = fixtures_dir / f"event_{slug}.html"
        if not p.is_file():
            return None
        return zjso._json_ld_from_html(p.read_text(encoding="utf-8", errors="ignore"))
    return _fetch


def _apply_past_date_gate(events: List, today: date) -> List:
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
    events = zjso.build_all(
        sitemap_fetcher=_fixture_sitemap_fetcher(fixtures_dir),
        ical_fetcher=_fixture_ical_fetcher(fixtures_dir),
        detail_fetcher=_fixture_detail_fetcher(fixtures_dir),
        today=today)
    return _apply_past_date_gate(events, today)


def _collect_events_real(today: date) -> tuple:
    events = zjso.build_all(today=today)
    return _apply_past_date_gate(events, today), []


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "zjso"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="zjso (浙江交响乐团) Runtime: sitemap + iCal -> scheduled Events -> "
                    "past-date gate -> audit NDJSON -> SQLite. "
                    "Default offline (fixtures, no network); --real = live.")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call the live zjso.org structured surfaces")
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
    print(f"=== run_zjso (ZJSO, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}  (history gate: events before today dropped)")

    try:
        run_id, handle = audit_log.start(
            source=zjso.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_zjso@zjso",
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
