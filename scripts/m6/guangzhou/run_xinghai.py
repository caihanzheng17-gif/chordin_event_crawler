#!/usr/bin/env python3
"""Xinghai (星海音乐厅) single-source runtime entry point (formal Runtime
activation).

Chain (mirrors run_shoac.py / run_gzdjy.py three-state termination, M2 §3.3)::

    fetch_discovery()                          # getHotProgramList (flat)
      -> discover(payload, today)              # programme list, past dropped
      -> per programme: crawl_program(program) # detail + schedule dates + sessions
             one concrete session -> one Event
      -> audit_log.start(source="xinghai", ...) # header + fsync FIRST
      -> RunHandle.append_event(e, observed_at) # NDJSON event rows
      -> RunHandle.finish(outcome, emitted, 0, now)
      -> sqlite_store.rebuild(audit_dir, out_db) # three-table SQLite

Contract / reuse:
  * reuses the UNCHANGED ``sources.xinghai`` adapter (``discover`` /
    ``crawl_program`` / ``parse_*`` / ``build_events`` / ``fetch_*``) and the
    frozen ``pipeline.audit_log`` / ``pipeline.sqlite_store``. No Frozen Core,
    build_event, normalize, classifier, recommendation, dedup, or identity edits.
  * This is the ONLY new runtime entry for Xinghai this stage; no abstraction
    layer, no existing-file modification.

  * OFFLINE (default): fixtures under ``fixtures/xinghai/`` are served through a
    seam that mirrors the adapter's crawl using its pure parse functions —
    ``discovery.json`` -> discover; ``detail_<id>.json`` -> parse_detail;
    ``scheduledates_<id>.json`` -> parse_schedule_dates;
    ``sessions_<id>_<date>.json`` -> parse_sessions; then ``build_events``.

  * REAL mode (``--real``): drives ``crawl_program`` against the live thvendor
    API. A programme that fails is recorded and skipped; a discovery-level
    failure aborts (State A). Real mode does not modify the adapter.

Three-state termination (identical to the other run_*.py).
Venue identity: pinned to the canonical 星海音乐厅 (venue_hall carries e.g.
交响乐演奏大厅 / 室内乐演奏厅) by the adapter — never split into 星海/音乐厅.
Ticket status: mapped from verified source signals only (allowBuy=Y -> ON_SALE,
售罄 -> SOLD_OUT, else UNKNOWN); never inferred from a buy link or文案.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from pathlib import Path

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import xinghai  # noqa: E402

_DISCOVERY_STATUS = "UNKNOWN"  # flat getHotProgramList; no paging termination signal


class _OfflineFixtures:
    """Offline fetch seam for Xinghai (fixtures/xinghai/). Mirrors
    ``crawl_program`` using the adapter's pure parse functions."""

    def __init__(self, fixtures_dir: Path):
        self.fixtures_dir = fixtures_dir

    def load(self, name: str) -> dict:
        path = self.fixtures_dir / name
        if not path.is_file():
            raise FileNotFoundError(f"fixture not found: {path}")
        return __import__("json").loads(path.read_text(encoding="utf-8"))

    def discovery_payload(self) -> dict:
        return self.load("discovery.json")

    def crawl(self, program: xinghai.DiscoveredProgram):
        detail_payload = self.load(f"detail_{program.program_id}.json")
        detail = xinghai.parse_detail(detail_payload, program)
        dates = xinghai.parse_schedule_dates(
            self.load(f"scheduledates_{program.program_id}.json"))
        events = []
        day_list = dates.dates or ([program.start_time] if program.start_time else [])
        for date_value in day_list:
            day = xinghai._date_part(date_value)
            if not day:
                continue
            try:
                sessions = xinghai.parse_sessions(
                    self.load(f"sessions_{program.program_id}_{day}.json"))
            except FileNotFoundError:
                sessions = []
            events.extend(xinghai.build_events(
                detail_payload, sessions, program=detail,
                schedule_temporary_error=dates.temporary_error))
        return events


def _collect_events(seams: _OfflineFixtures, today: date) -> list:
    events = []
    skipped = 0
    for program in xinghai.discover(seams.discovery_payload(), today=today):
        # A programme with no detail_<id>.json fixture cannot be drilled into;
        # skip it honestly (its Events would be unverifiable) rather than abort.
        if not (seams.fixtures_dir / f"detail_{program.program_id}.json").is_file():
            skipped += 1
            continue
        events.extend(seams.crawl(program))
    if skipped:
        print(f"  OFFLINE_SKIP  : {skipped} programme(s) without a detail fixture")
    return events


def _collect_events_real(today: date):
    payload = xinghai.fetch_discovery()
    events = []
    failures = []
    for program in xinghai.discover(payload, today=today):
        try:
            events.extend(xinghai.crawl_program(program))
        except Exception as exc:
            failures.append((program.program_id, f"{type(exc).__name__}: {exc}"))
            print(f"  REAL_SKIP program {program.program_id}: {exc}", file=sys.stderr)
    return events, failures


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "xinghai"


def _args(argv=None):
    ap = argparse.ArgumentParser(
        description="Xinghai (星海音乐厅) single-source Runtime: discovery -> "
                    "per-programme detail/schedule/sessions -> Events -> audit "
                    "NDJSON -> SQLite. Default = offline (fixtures, no network); "
                    "--real = live thvendor API.")
    ap.add_argument("--audit-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--fixtures-dir", default=None)
    ap.add_argument("--today", default=None)
    return ap.parse_args(argv)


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
    print(f"=== run_xinghai ({mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}")

    try:
        run_id, handle = audit_log.start(
            source=xinghai.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_xinghai@runtime",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    events = None
    real_failures = []
    try:
        if args.real:
            events, real_failures = _collect_events_real(today)
        else:
            events = _collect_events(_OfflineFixtures(fixtures_dir), today)

        written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            written += 1
        outcome = "ok_with_output" if written > 0 else "ok_zero"
        handle.finish(outcome, written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {written}")
    except Exception as exc:
        if events is None:
            try:
                handle.finish("full_failure", 0, 1, audit_log.now_local_iso())
                print("TERMINATION    : state_a_full_failure", file=sys.stderr)
            except Exception:
                try:
                    handle.abort_close()
                    print("TERMINATION    : state_a_abort", file=sys.stderr)
                except Exception:
                    print("TERMINATION    : state_a_abort_failed", file=sys.stderr)
        else:
            try:
                handle.abort_close()
                print("TERMINATION    : state_b_abort", file=sys.stderr)
            except Exception:
                print("TERMINATION    : state_b_abort_failed", file=sys.stderr)
        print(f"RUN_ERROR      : {exc}", file=sys.stderr)
        return 3

    print(f"DISCOVERY     : {_DISCOVERY_STATUS}")

    if args.real:
        print(f"REAL_MODE     : true  (# {len(real_failures)} programme-level "
              f"network/parse failures recorded)")
        for pid, reason in real_failures:
            print(f"  REAL_FAIL     : program={pid} reason={reason}")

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
