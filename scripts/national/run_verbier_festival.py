#!/usr/bin/env python3
"""Verbier Festival Shenzhen — formal single-source Runtime entry (M7).

Verbier is an INDEPENDENT source: it fetches the festival's own programme page
(``www.verbierfestivalshenzhen.com``) directly and does NOT depend on Wu
Promotion running first.  Wu merely serves as an announcement/discovery lead;
the event facts come from the festival site itself, so provenance stays
``source=verbier_festival``.

Chain (mirrors ``run_szyyt.py`` / ``run_cpo.py`` three-state termination)::

    verbier_festival.fetch(_SOURCE_URL)                 # Real programme page
      -> verbier_festival.build_events_from_schedule(   # List[Event]
             html, source_url, today=...)
      -> audit_log.start(source="verbier_festival", ...)  # header + fsync first
      -> RunHandle.append_event(e, observed_at)          # NDJSON event rows
      -> RunHandle.finish(outcome, written, errors, now) # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)         # three-table SQLite

Three-state termination (identical to run_szyyt.py, design PHASE2_S1 §3.2):
  * State A - collect failed before any append: ``finish("full_failure", 0,
                page_errors>=1, now)``.
  * State B - append_event() failed mid-run: MUST ``abort_close()`` (never
                finish) -> replay=incomplete -> query_eligible=0.
  * State C - normal completion: ``finish(outcome, actual_successful_appends,
                errors, now)``; events_emitted is the real count.

OFFLINE (default) uses the captured real fixture
``fixtures/verbier_festival/programme_2027.html`` (byte-identical to the live
page); REAL (``--real``) fetches the live programme URL.  Either mode writes
standard NDJSON that the M4 formal recommendation entry consumes directly.

This mirrors the project's formal source runners; it is NOT a published
delivery and does NOT touch ``current_run.json``.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log, sqlite_store  # noqa: E402
from chordins_core.sources import verbier_festival  # noqa: E402


# Formal source uses the REAL programme URL.  Offline replaces only the HTML
# payload (via the fixture); the source_url carried on every Event stays this
# real URL either way.
SOURCE_URL = "https://www.verbierfestivalshenzhen.com/en/news/index-95.html"


class _LiveFetch:
    def fetch_programme(self, url: str) -> str:
        return verbier_festival.fetch(url)


class _OfflineFixture:
    def __init__(self, fixtures_dir: Path):
        self.fixtures_dir = fixtures_dir

    def fetch_programme(self, url: str) -> str:
        return (self.fixtures_dir / "programme_2027.html").read_text(encoding="utf-8")


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "verbier_festival"


def _collect_events(fetcher, source_url: str, today: date):
    """Return (events, failures) from the programme page.

    A transport/parse failure is surfaced as a failure tuple so the runner can
    record page_errors and emit a full_failure State-A run (never fabricate).
    """
    try:
        html = fetcher.fetch_programme(source_url)
    except Exception as exc:
        return [], [(source_url, f"{type(exc).__name__}: {exc}")]
    try:
        events = verbier_festival.build_events_from_schedule(html, source_url, today=today)
    except Exception as exc:
        return [], [(source_url, f"{type(exc).__name__}: {exc}")]
    return events, []


def _parse_today(value: str | None) -> date:
    return date.fromisoformat(value) if value else date.today()


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="Verbier Festival Shenzhen Runtime: programme page -> Event -> audit -> SQLite")
    parser.add_argument("--audit-dir", required=True, help="dedicated empty NDJSON audit directory")
    parser.add_argument("--out", required=True, help="target SQLite path")
    parser.add_argument("--real", action="store_true",
                        help="fetch the LIVE programme URL; default uses the fixture")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override the verbier fixture directory")
    parser.add_argument("--today", default=None, help="past-date gate, YYYY-MM-DD")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    today = _parse_today(args.today)
    audit_dir = Path(args.audit_dir)
    out_db = args.out
    fetcher = _LiveFetch() if args.real else _OfflineFixture(
        Path(args.fixtures_dir) if args.fixtures_dir else _default_fixtures_dir())

    try:
        run_id, handle = audit_log.start(
            source=verbier_festival.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_verbier_festival@m7",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")
    print(f"MODE          : {'REAL' if args.real else 'OFFLINE'}")

    events, failures = [], []
    try:
        events, failures = _collect_events(fetcher, SOURCE_URL, today)
    except Exception as exc:
        try:
            handle.finish("full_failure", 0, max(1, len(failures)), audit_log.now_local_iso())
        except Exception:
            try:
                handle.abort_close()
            except Exception:
                pass
        print(f"RUN_ERROR      : {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3

    written = 0
    try:
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            written += 1
        outcome = "partial_failure" if failures else ("ok_with_output" if written else "ok_zero")
        handle.finish(outcome, written, len(failures), audit_log.now_local_iso())
    except Exception as exc:
        try:
            handle.abort_close()
        except Exception:
            pass
        print(f"RUN_ERROR      : {type(exc).__name__}: {exc}", file=sys.stderr)
        print("TERMINATION    : state-B abort_close -> incomplete", file=sys.stderr)
        return 3

    print(f"EVENTS_RECORDED: {written}; errors={len(failures)}")
    for event in sorted(events, key=lambda e: (e.event_date or "", e.venue or "")):
        print(f"EVENT: {event.event_date} {event.start_time or '(time unknown)'} "
              f"| {event.venue} | {event.event_name} | {event.music_scope}/{event.data_status}")
    for url, reason in failures:
        print(f"PAGE_ERROR: {url}: {reason}")

    try:
        result = sqlite_store.rebuild(audit_dir, out_db)
    except Exception as exc:
        print(f"REBUILD_ERROR  : {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print(f"REBUILD_STATUS=OK observations={result.observations} "
          f"events_projected={result.events_projected} runs_rebuilt={result.runs_rebuilt}")
    for w in result.warnings:
        print(f"  WARNING skipped {w.ndjson_path}: {w.reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
