#!/usr/bin/env python3
"""R4 — Hong Kong Arts Festival (hkaf) single-source Runtime (minimal
integration, three-state termination mirroring run_hkphil.py).

Chain::

    discover() (GET /page-data/en/programme/page-data.json, Gatsby JSON, NO JS)
      -> programme index (Permalink, Sc/En titles)
      -> per-programme detail page-data.json
      -> one Event per concrete HK performance (Asia/Hong_Kong wall-clock,
         StartTime(UTC)+8h, multi-performance programmes split per {N})
      -> PAST-DATE GATE: drop sessions before today
      -> build_event / validate / event_id / music_scope (frozen classifier)
      -> audit_log.start(source="hkaf", ...)   # header fsync first
      -> RunHandle.append_event(e, ...)        # NDJSON event rows
      -> RunHandle.finish(outcome, emitted, ...)
      -> sqlite_store.rebuild(audit_dir, out_db)

Time semantics (VERIFIED, see R4 report): StartTime/EndTime are REAL UTC; the
site shows Asia/Hong_Kong wall-clock (TimeRemark/DateText anchors). Event
date/time = StartTime(UTC) + 8h. A performance with an unparseable time, or at
a non-HK venue, is dropped (never guessed, never mislabelled).

Reuse / contract (R4):
  * reuses the UNCHANGED frozen building blocks build_event / validate /
    make_event_id / classify / audit_log / sqlite_store.
  * City config 香港 (Asia/Hong_Kong) was already added by R2 owner approval —
    no Frozen Core / classifier / M4 edits.

  * OFFLINE (default): NO network. Fixtures in fixtures/hkaf/ are injected via
    the fetch seams (list page-data + a handful of detail page-data).
  * REAL mode (--real): calls the live hk.artsfestival.org page-data JSON.

Honesty (verified 2026-12-10): page-data exposes pricing and time but NO
explicit ticket state -> ticket_status stays UNKNOWN. music_scope is judged by
the frozen Chinese-keyword classifier on the real Sc title + programme text;
events the classifier can't rate fall to None -> NEEDS_CHECK, reported honestly.
"""
from __future__ import annotations

import argparse
import json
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
from chordins_core.sources import hkaf  # noqa: E402


def _fixture_list_fetcher(fixtures_dir: Path):
    p = fixtures_dir / "list_page.json"
    if not p.is_file():
        raise hkaf.HKAFError(f"list fixture not found: {p}")
    return lambda: p.read_text(encoding="utf-8")


def _fixture_detail_fetcher(fixtures_dir: Path):
    details = fixtures_dir / "details"
    def _fetch(permalink: str):
        fn = permalink.replace("/", "_") + ".json"
        p = details / fn
        if not p.is_file():
            raise hkaf.HKAFError(f"detail fixture not found: {p}")
        return json.loads(p.read_text(encoding="utf-8"))
    return _fetch


def _apply_past_date_gate(events: List, today: date) -> List:
    gate = today.isoformat()
    kept: List = []
    for e in events:
        if not e.event_date:
            continue
        if e.event_date < gate:
            continue
        kept.append(e)
    return kept


def _collect_events_offline(fixtures_dir: Path, today: date) -> list:
    events = hkaf.build_all_from_fetcher(
        list_fetcher=_fixture_list_fetcher(fixtures_dir),
        detail_fetcher=_fixture_detail_fetcher(fixtures_dir),
        today=today,
    )
    return _apply_past_date_gate(events, today)


def _collect_events_real(today: date) -> tuple:
    events = hkaf.build_all_from_fetcher(today=today)
    return _apply_past_date_gate(events, today), []


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "hkaf"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="hkaf (Hong Kong Arts Festival) single-source Runtime: discover -> "
                    "per-performance Events -> past-date gate -> audit NDJSON -> SQLite. "
                    "Default offline (fixtures, no network); --real = live.")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call live hk.artsfestival.org page-data JSON")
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
    print(f"=== run_hkaf (R4, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}  (history gate: events before today dropped)")

    try:
        run_id, handle = audit_log.start(
            source=hkaf.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_hkaf@r4",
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
