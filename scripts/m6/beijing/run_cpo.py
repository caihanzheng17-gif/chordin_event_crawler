#!/usr/bin/env python3
"""CPO official season schedule -> Event -> audit NDJSON -> SQLite Runtime.

The 2026-27 season is announced as one season-schedule article that renders each
session as an inline program card (date / venue / title / cast / programme). The
homepage program-page list still shows only the previous season, and no per-event
``art_1701`` page exists for the current season yet — so this Runtime fetches the
season article and routes each future Beijing card through the unchanged
pipeline (build_event -> classify -> validate -> apply_lifecycle). It reuses the
existing CNSO-style audit log + SQLite projection and does not publish a delivery.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log, sqlite_store  # noqa: E402
from chordins_core.sources import cpo  # noqa: E402


# Default season-schedule article (2026-27). Overridable via --season-url.
DEFAULT_SEASON_URL = "http://www.cpolive.com/art/2026/9/18/art_1694_49322.html"


class _LiveFetch:
    def fetch_season(self, url: str) -> str:
        return cpo.fetch_program_page(url)


class _OfflineFixture:
    def __init__(self, fixtures_dir: Path):
        self.fixtures_dir = fixtures_dir

    def fetch_season(self, url: str) -> str:
        return (self.fixtures_dir / "season_schedule_2026_27.html").read_text(encoding="utf-8")


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "cpo"


def _collect_events(fetcher, season_url: str, today: date):
    """Return future Beijing Events from the season article + fetch failures."""
    try:
        html = fetcher.fetch_season(season_url)
    except Exception as exc:
        return [], [(season_url, f"{type(exc).__name__}: {exc}")]
    cards = cpo.parse_season_schedule(html, season_url)
    events = []
    for card in cards:
        ev = cpo.season_card_to_event(card, today=today)
        if ev is not None:
            events.append(ev)
    return events, []


def _parse_today(value: str | None) -> date:
    return date.fromisoformat(value) if value else date.today()


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="CPO season-schedule Runtime: season article -> future Beijing Events -> audit -> SQLite")
    parser.add_argument("--audit-dir", required=True, help="dedicated empty NDJSON audit directory")
    parser.add_argument("--out", required=True, help="target SQLite path")
    parser.add_argument("--real", action="store_true", help="fetch cpolive.com; default uses the fixture")
    parser.add_argument("--fixtures-dir", default=None, help="override the CPO fixture directory")
    parser.add_argument("--today", default=None, help="past-date gate, YYYY-MM-DD")
    parser.add_argument("--season-url", default=DEFAULT_SEASON_URL, help="season-schedule article URL")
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
        _, handle = audit_log.start(
            source=cpo.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_cpo@season-schedule-runtime",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed {exc}", file=sys.stderr)
        return 1

    events, failures = [], []
    try:
        events, failures = _collect_events(fetcher, args.season_url, today)
    except Exception as exc:
        try:
            handle.finish("full_failure", 0, max(1, len(failures)), audit_log.now_local_iso())
        except Exception:
            handle.abort_close()
        print(f"RUN_ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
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
        print(f"RUN_ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3

    print(f"RUN_ID: {handle.run_id}")
    print(f"NDJSON: {handle.path}")
    print(f"MODE: {'REAL' if args.real else 'OFFLINE'}; cards_future_events={written}; errors={len(failures)}")
    for event in sorted(events, key=lambda e: (e.event_date or "", e.venue or "")):
        print(f"EVENT: {event.event_date} {event.start_time or '(time unknown)'} | {event.venue} | {event.event_name}")
    for page, reason in failures:
        print(f"PAGE_ERROR: {page}: {reason}")
    try:
        result = sqlite_store.rebuild(audit_dir, out_db)
    except Exception as exc:
        print(f"REBUILD_ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print(f"REBUILD_STATUS=OK observations={result.observations} events_projected={result.events_projected}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
