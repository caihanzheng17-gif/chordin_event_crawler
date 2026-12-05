#!/usr/bin/env python3
"""KAJIMOTO (梶本音楽事務所) — national promoter single-source runtime entry.

Chain (mirrors ``run_shoac.py`` / ``run_sso_offline.py`` three-state
termination, M2 §3.2/§3.3/§6)::

    fetch/parse the /concerts/schedule/ Discovery page            # SSR cards
      -> build_events_from_schedule(html, today)                 # List[Event]
           (one Event per China-region session; Japan/Korea stops dropped)
      -> audit_log.start(source="kajimoto", ...)   # header + fsync first
      -> RunHandle.append_event(e, observed_at)    # NDJSON event rows
      -> RunHandle.finish(outcome, emitted, 0, now)  # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)   # three-table SQLite

Contract / reuse (全国-layer authorization):
  * reuses the UNCHANGED building blocks ``sources.kajimoto`` (``parse_schedule`` /
    ``china_entries`` / ``build_events_from_schedule`` / ``fetch_schedule``) and
    the frozen ``pipeline.audit_log`` / ``pipeline.sqlite_store``, and the
    existing M4-S3 recommendation entry unchanged.
  * This is the ONLY new runtime entry point for KAJIMOTO this stage; it does
    NOT add an abstraction layer, does NOT implement ``run_source``, and does
    NOT modify Event V1.1 schema or any Frozen Core file.

  * **OFFLINE (default)**. ``fetch_schedule`` (network) is NEVER called unless
    ``--real`` is passed. Offline payloads come from ``fixtures/kajimoto/`` via
    an injected fetch seam:
      * ``schedule_full.html``  -> the real captured schedule page (355 cards,
        includes 上海/北京/香港 + many JP/KR stops) used as ``discover()`` input.
        ``schedule.html`` (the small V1.4 fixture) is used when
        ``--schedule-fixture schedule.html`` is passed explicitly.

  * **REAL mode (``--real``)**. Calls ``sources.kajimoto.fetch_schedule()``
    against the live SSR page, feeding the same build/audit/sqlite chain.
    Real mode does NOT modify ``sources/kajimoto.py``, Event Schema, Frozen
    Core, recommendation, dedup, identity, or the Review Layer.

Three-state termination (identical to the other run_*.py, M2 §3.3):
  * State A - collect/build failed before any append: ``finish("full_failure", 0,
                page_errors>=1, now)`` and fall back to ``abort_close()``.
  * State B - append_event() failed mid-run: MUST ``abort_close()`` (never
                finish) -> replay=incomplete -> query_eligible=0.
  * State C - normal completion: ``finish(outcome, actual_successful_appends,
                0, now)``; events_emitted is the real count.

Discovery completeness: ``/concerts/schedule/`` is a single SSR page; the
adapter does not expose a pagination-cap or an empty-page-end signal, so the
source-level ``discovery`` status is reported **UNKNOWN** (Route A-style honesty,
mirroring SSO/SHOAC) — we never claim Discovery COMPLETE from a stop we cannot
classify.

City gate (全国): only the China-region cities KAJIMOTO ACTUALLY surfaces are
accepted (currently 上海 / 北京 / 香港 — see ``sources.kajimoto.CHINA_CITY_SET``).
A venue name is never treated as a city; a session whose location line has no
structured ``city／venue`` split is dropped (never reverse-inferred from a venue).

``query_eligible`` follows M2 §3.1/§4.3: complete run_meta + no corruption — NOT
a sign that events are recommendable (recommendability is decided downstream by
the frozen ``recommend.is_recommendable`` / ``recommendation_filter``).
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Optional

# --- Resolve the package root relative to THIS file (stable, CWD-independent).
_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..",
                                          "chordin_event_crawler"))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from pipeline import audit_log  # noqa: E402
from pipeline import sqlite_store  # noqa: E402
from sources import kajimoto  # noqa: E402


# Route-A style: KAJIMOTO single-page Discovery does not expose a distinct
# discovery termination reason (same honesty as SSO/SHOAC).
_DISCOVERY_STATUS_ROUTE_A = "UNKNOWN"


class _OfflineFixtures:
    """Offline fetch seam for the KAJIMOTO adapter.

    Serves the frozen ``fixtures/kajimoto/`` schedule page as the Discovery
    surface. The schedule itself already encodes one concrete session per card,
    so ``build_events_from_schedule`` yields each China session as an Event
    (no per-project detail fetch is needed for the main chain).
    """

    def __init__(self, fixtures_dir: Path, schedule_name: str = "schedule_full.html"):
        self.schedule_html = _load_fixture(fixtures_dir / schedule_name)

    def fetch_schedule(self) -> str:
        return self.schedule_html


def _load_fixture(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"fixture not found: {path}")
    return path.read_text(encoding="utf-8")


def _collect_events(seams: _OfflineFixtures, today: date) -> list:
    """Drive the Discovery->build chain with the injected schedule fixture."""
    return kajimoto.build_events_from_schedule(seams.fetch_schedule(), today=today)


def _collect_events_real(today: date):
    """Drive the live Discovery->build chain against the SSR schedule page.

    Dependency order::
        kajimoto.fetch_schedule()                     # Discovery (single SSR page)
          -> kajimoto.build_events_from_schedule(html, today)   # Event construction

    A transport/parse failure propagates (State A abort in main) — KAJIMOTO's
    Discovery is a single page, so there is no per-program partial recovery.
    Returns ``(events, failures)``.
    """
    failures: list = []
    try:
        html = kajimoto.fetch_schedule()
        events = kajimoto.build_events_from_schedule(html, today=today)
    except Exception as exc:
        failures.append(("schedule", f"{type(exc).__name__}: {exc}"))
        return [], failures
    return events, failures


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "fixtures" / "kajimoto"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="KAJIMOTO single-source Runtime: "
                    "Discovery schedule -> build_events -> audit NDJSON -> SQLite. "
                    "Default = offline (injected fixture, no network); "
                    "--real = live KAJIMOTO schedule fetch")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call KAJIMOTO live fetch_schedule; "
                             "default offline (no network)")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/fixtures/kajimoto)")
    parser.add_argument("--schedule-fixture", default="schedule_full.html",
                        help="offline schedule fixture name "
                             "(default schedule_full.html; use schedule.html for "
                             "the small V1.4 Shanghai/Beijing-only fixture)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD passed to build_events_from_schedule "
                             "(past-date gate); default date.today()")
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
    fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir \
        else _default_fixtures_dir()

    mode = "REAL" if args.real else "OFFLINE"
    print(f"=== run_kajimoto (全国, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir   : {fixtures_dir}")
        print(f"  schedule-fixture: {args.schedule_fixture}")
    print(f"  audit-dir      : {audit_dir}")
    print(f"  out            : {out_db}")
    print(f"  today          : {today.isoformat()}")

    # State any: create + fsync a fresh header BEFORE any crawl (audit_log.start
    # contract). A crash afterward leaves a replay-detectable incomplete.
    try:
        run_id, handle = audit_log.start(
            source=kajimoto.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_kajimoto@national",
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
            seams = _OfflineFixtures(fixtures_dir, args.schedule_fixture)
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
            # State A: collect failed before any append.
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

    print(f"DISCOVERY     : {_DISCOVERY_STATUS_ROUTE_A}  "
          f"# Route A: discovery termination reason not exposed distinctly")

    if args.real:
        print(f"REAL_MODE     : true  (# {len(real_failures)} Discovery-level "
              f"network/parse failures recorded)")
        for label, reason in real_failures:
            print(f"  REAL_FAIL     : {label} reason={reason}")
        for e in events:
            print(f"  REAL_EVENT    : city={e.city} date={e.event_date} "
                  f"venue={e.venue}/{e.venue_hall} name={e.event_name!r}")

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
