#!/usr/bin/env python3
"""R1-B — 江苏大剧院 (Nanjing) single-source Runtime (minimal integration,
three-state termination mirroring run_gzdjy.py / run_shoac.py).

Chain::

    discover() (unauth POST newOperasDetail, paginated PageHelper JSON)
      -> concert-hall scope prefilter (音乐厅) + single-day guard
      -> build_event / validate / event_id / music_scope (frozen classifier)
      -> audit_log.start(source="njsjy", ...)   # header fsync first
      -> RunHandle.append_event(e, ...)         # NDJSON event rows
      -> RunHandle.finish(outcome, emitted, ...)
      -> sqlite_store.rebuild(audit_dir, out_db)

Contract / reuse (R1-B):
  * reuses the UNCHANGED frozen building blocks build_event / validate /
    make_event_id / lifecycle / classify / audit_log / sqlite_store.
  * Only the R1 owner-approved CITY_TZ + _CITY_CANONICAL additions were made;
    no other Frozen Core / normalize / classifier edits.

  * OFFLINE (default): NO network. Fixture ``fixtures/njsjy/newOperasDetail.json``
    (real captured data) is injected via the fetch seam.
  * REAL mode (--real): calls the live newOperasDetail endpoint, same parse chain.

Honesty (verified 2026-12-09 + M7-P1-A-R 2026-12-19): the unauth discovery layer
exposes project-level records ONLY — no per-scene wall-clock start_time and no
per-scene ticket state (those live on the signed HostChannel/ticketing/CMS API
which is deliberately NOT reversed). Per Owner "先发现，后完善", the adapter
(`sources/njsjy.py`) promotes a confirmed CLASSICAL single-day concert-hall event
to VERIFIED + recommendable even though start_time stays None and program/
performers/ticket stay UNKNOWN — a missing supplementable field is not an
authenticity gap. Events whose music_scope is not confirmed stay NEEDS_CHECK
(authenticity/classification gap), and ticket_status is never upgraded.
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
from chordins_core.sources import njsjy  # noqa: E402


def _load_json(path: Path):
    if not path.is_file():
        raise FileNotFoundError(f"fixture not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _fixture_fetcher(fixtures_dir: Path):
    doc = _load_json(fixtures_dir / "newOperasDetail.json")
    def _fetch(page: int, size: int) -> bytes:
        return json.dumps(doc, ensure_ascii=False).encode("utf-8")
    return _fetch


def _collect_events_offline(fixtures_dir: Path, today: date) -> list:
    fetcher = _fixture_fetcher(fixtures_dir)
    return njsjy.build_all_from_fetcher(fetcher, today=today)


def _collect_events_real(today: date) -> tuple:
    events: list = []
    failures: list = []
    try:
        projects = njsjy.discover(None, today=today)
        events = njsjy._build_all(projects, today=today)
    except Exception as exc:  # discovery-level failure -> State A (caller aborts)
        raise
    return events, failures


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "njsjy"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="njsjy (江苏大剧院) single-source Runtime: discover -> concert-hall "
                    "prefilter -> project Events -> audit NDJSON -> SQLite. "
                    "Default offline (fixtures, no network); --real = live.")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call the live newOperasDetail endpoint")
    parser.add_argument("--fixtures-dir", default=None)
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD (client-side future-window + past gate)")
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
    print(f"=== run_njsjy (R1-B, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}")

    try:
        run_id, handle = audit_log.start(
            source=njsjy.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_njsjy@r1",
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
    print("NOTE: confirmed CLASSICAL events are VERIFIED+recommendable even without a "
          "signature-free start_time (Owner 先发现后完善); start_time/program/performers/"
          "ticket stay UNKNOWN (never fabricated).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
