#!/usr/bin/env python3
"""HK-LCSD (康乐及文化事务署官方音乐节目) single-source Discovery Runtime.

Chain::

    discover() XML (section_highlight.xml, public, no JS)
      -> programme LEADS (page_id/title/start-end/detail_path)
      -> filter_future (drop ended + clearly past) -> live leads
      -> per-lead detail page (SSR HTML, HK wall-clock times)
      -> one Event per CONFIRMED concrete HK performance
      -> audit NDJSON (events) -> sqlite_store.rebuild
      -> leads printed + persisted as discovery evidence (not Events)

Discovery vs Confirmed (Chordin principle):
  * A LEAD (title + date-range from XML) that has NO concrete date+time+venue =
    NOT turned into an Event: it is reported/persisted as a discovered lead for
    later maturityhol, and is NOT projected as a recommendable M4 row.
  * Only CONFIRMED performances (date + time + positively-HK venue) become Events.

Time: the LCSD detail pages show HK WALL-CLOCK directly (no UTC); the adapter
feeds build_event "YYYY-MM-DD HH:MM" unchanged (no timezone shift).

Reuse / contract (HK-LCSD):
  * reuses UNCHANGED build_event/validate/make_event_id/classify/audit_log/
    sqlite_store. CITY_TZ 香港 (Asia/Hong_Kong) already added by R2 owner.
  * OFFLINE (default): XML + detail fixtures injected via fetch seams.
  * REAL mode (--real): live LCSD XML + detail pages.

Honesty: ticket_status is UNKNOWN (page shows prices + buy link which are NOT
sale evidence). music_scope is the frozen classifier's call on the real title;
中乐/舞蹈/讲座 are not forced CLASSICAL.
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
from chordins_core.sources import lcsd  # noqa: E402


def _fixture_xml_fetcher(fixtures_dir: Path):
    p = fixtures_dir / "section_highlight.xml"
    if not p.is_file():
        p = fixtures_dir / "music_highlight_live.xml"
    if not p.is_file():
        raise lcsd.LCSDError(f"XML fixture not found in {fixtures_dir}")
    return lambda: p.read_text(encoding="utf-8")


def _fixture_detail_fetcher(fixtures_dir: Path):
    def _fetch(lead: lcsd.ProgrammeLead):
        p = fixtures_dir / f"detail_{lead.page_id}.html"
        if not p.is_file():
            raise lcsd.LCSDError(f"detail fixture not found: {p}")
        return p.read_text(encoding="utf-8")
    return _fetch


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "lcsd"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="lcsd (HK LCSD music-programme discovery) Runtime: XML discover -> "
                    "confirm details -> per-performance Events -> audit NDJSON -> SQLite. "
                    "Default offline (fixtures, no network); --real = live.")
    parser.add_argument("--audit-dir", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--fixtures-dir", default=None)
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--today", default=None)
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
    print(f"=== run_lcsd (HK-LCSD, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")

    try:
        run_id, handle = audit_log.start(
            source=lcsd.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_lcsd@hk-lcsd",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    # Collect events + leads (discovery evidence).
    events: List = []
    leads: List = []
    try:
        if args.real:
            events, leads = lcsd.build_confirmed_from_fetcher(
                detail_fetcher=None, today=today)
        else:
            events, leads = lcsd.build_confirmed_from_fetcher(
                xml_fetcher=_fixture_xml_fetcher(fixtures_dir),
                detail_fetcher=_fixture_detail_fetcher(fixtures_dir),
                today=today)

        # Persist leads as DISCOVERY evidence (audit only; NOT Events/projection).
        leads_file = audit_dir / "leads.jsonl"
        with open(leads_file, "w", encoding="utf-8") as lf:
            for l in leads:
                lf.write(json_line(l) + "\n")
        print(f"LEADS_DISCOVERED : {len(leads)}  -> {leads_file}")

        events_written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            events_written += 1
        outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED  : {events_written}  (confirmed concrete performances)")
    except Exception as exc:
        terminated = "full_failure" if events is None else "abort"
        try:
            if events is None:
                handle.finish("full_failure", 0, 1, audit_log.now_local_iso())
            else:
                handle.abort_close()
        except Exception:
            pass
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


def json_line(lead) -> str:
    import json
    return json.dumps({
        "type": "lead",
        "source": lcsd.SOURCE_NAME,
        "page_id": lead.page_id,
        "title": lead.title,
        "start_date": lead.start_date,
        "end_date": lead.end_date,
        "detail_path": lead.detail_path,
        "section": lead.section,
    }, ensure_ascii=False)


if __name__ == "__main__":
    raise SystemExit(main())
