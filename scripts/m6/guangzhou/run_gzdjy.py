#!/usr/bin/env python3
"""M-gzdjy — 广州大剧院 (Guangzhou Grand Theatre) single-source runtime entry
point (minimal integration, three-state termination mirroring run_shoac.py).

Chain::

    fetch_discovery() / offline discover(decoded_rows)   # FULL programme catalogue
      -> per program: fetch+parse detail page (programme/performer/price)
      -> split_sessions(date_text) -> one concrete Event per session
      -> build_event / venue+hall override / event_id regen / validate / lifecycle
      -> audit_log.start(source="gzdjy", ...)   # header + fsync first
      -> RunHandle.append_event(e, observed_at) # NDJSON event rows
      -> RunHandle.finish(outcome, emitted, 0, now)
      -> sqlite_store.rebuild(audit_dir, out_db) # three-table SQLite

Contract / reuse (Task A):
  * reuses the UNCHANGED frozen building blocks ``pipeline.build_event`` /
    ``pipeline.validate`` / ``pipeline.dedup.make_event_id`` /
    ``pipeline.lifecycle.apply_lifecycle`` / ``pipeline.classify`` /
    ``pipeline.audit_log`` / ``pipeline.sqlite_store``. No Frozen Core, CITY_TZ,
    normalize, classifier, or recommendation edits.
  * This is the ONLY new runtime entry for gzdjy; it does NOT add a framework.

  * OFFLINE (default): the only network call made is NONE. Fixtures under
    ``fixtures/gzdjy/`` are injected via a fetch seam:
      * ``searchV5_all.json``      -> decoded searchV5 rows -> ``discover()``.
      * ``detail_<programId>.html`` -> per-program detail page (source_url body).
    A programme with no matching detail fixture still builds Events from the
    discovery row (date/city/venue/price from the row), keeping ticket_status
    UNKNOWN (no per-scene state anyway).

  * REAL mode (``--real``): calls ``sources.gzdjy.fetch_discovery`` +
    ``fetch_detail_page`` against the live endpoints, feeding the same parse
    chain. A single programme that fails is recorded and skipped; a discovery-
    level failure aborts (State A). Real mode does NOT modify any source/Frozen
    file.

Three-state termination (M2 §3.3, identical to run_*.py):
  * State A - collect failed before any append: finish("full_failure", 0,
                page_errors>=1) and fall back to abort_close().
  * State B - append_event() failed mid-run: MUST abort_close() (never finish).
  * State C - normal completion: finish(outcome, actual_successful_appends, 0).

Honesty: ticket_status is UNKNOWN (the per-scene ``GetStrPriceInfoByTicketId``
read returned empty this phase); ON_SALE is never fabricated. ``query_eligible``
follows M2 (complete run_meta + no corruption), NOT recommendability — that is
decided downstream by the frozen ``recommend.is_recommendable``.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

# --- Resolve the package root relative to THIS file (stable, CWD-independent).
_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import gzdjy  # noqa: E402


class _OfflineFixtures:
    """Offline fetch seam for gzdjy (fixtures/gzdjy/, no network)."""

    def __init__(self, fixtures_dir: Path):
        self.rows = _load_json(fixtures_dir / "searchV5_all.json")
        self._detail_html: dict[str, str] = {}
        for f in sorted(fixtures_dir.glob("detail_*.html")):
            pid = f.name[len("detail_"): -len(".html")]
            self._detail_html[pid] = f.read_text(encoding="utf-8")

    def discovery_rows(self) -> list:
        return self.rows

    def detail_for(self, program_id: str) -> Optional[gzdjy._Detail]:
        html = self._detail_html.get(str(program_id))
        if html is None:
            return None
        return gzdjy.parse_detail(html)


def _load_json(path: Path):
    if not path.is_file():
        raise FileNotFoundError(f"fixture not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _collect_events(seams: _OfflineFixtures, today: date) -> list:
    """Offline: discovery rows -> per-program detail (if any) -> one Event per
    concrete session.

    M7-H: the FULL catalogue is passed through the unchanged build pipeline
    (build_event -> frozen classifier -> validate). The former ``音乐会``
    category-name prefilter no longer gates Event building, because that
    prefilter preempted classification and dropped 歌剧/室内乐 etc. that the
    frozen classifier would have labelled CLASSICAL. CLASSICAL is decided ONLY
    by the frozen classifier; non-classical rows fall out as NON_CLASSICAL
    downstream (not recommendable)."""
    events: list = []
    for program in gzdjy.discover(seams.discovery_rows()):
        detail = seams.detail_for(program.program_id)
        if detail is not None:
            events.extend(gzdjy.build_events_from_detail(
                program, detail, today=today))
        else:
            events.extend(gzdjy.build_program_events(program, today=today))
    return events


def _collect_events_real(today: date):
    """REAL: live discovery + detail, one Event per session, per-program failures
    recorded and skipped; discovery-level failure propagates (State A).

    M7-H: the FULL live catalogue passes through the unchanged build pipeline
    (no ``音乐会`` category-name gate). The frozen classifier is authoritative
    for CLASSICAL; non-classical rows become NON_CLASSICAL (not recommendable)."""
    programs = gzdjy.fetch_discovery(today=today)
    events: list = []
    failures: list = []
    for program in programs:
        try:
            detail = gzdjy.fetch_detail_page(program)
            if detail is not None:
                events.extend(gzdjy.build_events_from_detail(
                    program, detail, today=today))
            else:
                events.extend(gzdjy.build_program_events(program, today=today))
        except Exception as exc:
            failures.append((program.program_id, f"{type(exc).__name__}: {exc}"))
            print(f"  REAL_SKIP program {program.program_id}: {exc}",
                  file=sys.stderr)
    return events, failures


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "gzdjy"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="gzdjy (广州大剧院) single-source Runtime: "
                    "discover (FULL catalogue) -> detail -> per-session Events "
                    "-> audit NDJSON -> SQLite. Default = offline (fixtures, no "
                    "network); --real = live collection.")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call gzdjy live network functions; "
                             "default offline (no network)")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/fixtures/gzdjy)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD (client-side past-date gate + year rollover)")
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
    print(f"=== run_gzdjy (task-A, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}")

    try:
        run_id, handle = audit_log.start(
            source=gzdjy.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_gzdjy@taskA",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    events = None
    real_failures: list = []
    try:
        if args.real:
            events, real_failures = _collect_events_real(today)
        else:
            seams = _OfflineFixtures(fixtures_dir)
            events = _collect_events(seams, today)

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

    print(f"DISCOVERY     : UNKNOWN  # Route A: single-source enumeration, "
          f"termination reason not exposed distinctly")

    if args.real:
        print(f"REAL_MODE     : true  (# {len(real_failures)} programme-level "
              f"network/parse failures recorded)")
        for pid, reason in real_failures:
            print(f"  REAL_FAIL     : program={pid} reason={reason}")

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
