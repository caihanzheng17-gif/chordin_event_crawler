#!/usr/bin/env python3
"""CNSO official schedule -> Event -> audit NDJSON -> SQLite Runtime.

The official calendar is paginated. Runtime scans a bounded prefix (default
pages 1–8), fetches linked details for future Beijing cards, and keeps a
calendar-confirmed event if a detail request fails. It reuses the existing
CNSO adapter, audit log and SQLite projection; it does not publish a delivery.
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

from chordins_core.pipeline import audit_log, sqlite_store  # noqa: E402
from chordins_core.sources import cnso  # noqa: E402


class _LiveFetch:
    def fetch_page(self, path: str) -> str:
        return cnso.fetch(path)

    def fetch_detail(self, url: str) -> str:
        return cnso.fetch(url)


class _OfflineFixtures:
    def __init__(self, fixtures_dir: Path):
        self.fixtures_dir = fixtures_dir

    def fetch_page(self, path: str) -> str:
        if path == cnso.SCHEDULE_PATH:
            name = "schedule_page_1.html"
        elif path.endswith("/ycrc_8.shtml"):
            name = "schedule_page_8.html"
        else:
            # The checked-in sample set is deliberately limited to pages that
            # contain the three acceptance sessions.
            return ""
        return (self.fixtures_dir / name).read_text(encoding="utf-8")

    def fetch_detail(self, url: str) -> str:
        suffix_to_name = {
            "2022a53cd873473e8e9aee3304db6586.shtml": "detail_20261210.html",
            "8098c6b81a1f4065befb344db2ea2722.shtml": "detail_20261218.html",
            "30503588ca8c49719f2be3157e4d4b76.shtml": "detail_20270123.html",
            "2b0377e30ed749b5bfcc5be22695ccf1.shtml": "detail_20270221.html",
        }
        name = suffix_to_name.get(url.rsplit("/", 1)[-1])
        return (self.fixtures_dir / name).read_text(encoding="utf-8") if name else ""


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "cnso"


def _collect_events(fetcher, today: date, max_pages: int = cnso.SCHEDULE_MAX_PAGES):
    """Return calendar-confirmed Beijing Events and page-level failures."""
    first_html = fetcher.fetch_page(cnso.SCHEDULE_PATH)
    if not first_html:
        raise cnso.CNSOError("official schedule page returned an empty body")
    paths = cnso.schedule_page_paths(first_html, max_pages=max_pages)
    pages = [(paths[0], first_html)]
    failures: list[tuple[str, str]] = []
    for path in paths[1:]:
        try:
            pages.append((path, fetcher.fetch_page(path)))
        except Exception as exc:
            failures.append((path, f"{type(exc).__name__}: {exc}"))

    items = []
    seen_urls = set()
    for _, page_html in pages:
        for item in cnso.parse_schedule_page(page_html):
            if item.detail_url in seen_urls:
                continue
            seen_urls.add(item.detail_url)
            if item.event_date < today.isoformat():
                continue
            if item.venue.strip().casefold() not in {
                "北京音乐厅", "beijing concert hall", "国家大剧院",
                "国家大剧院音乐厅", "国家大剧院歌剧院", "国家大剧院小剧场",
                "国家大剧院戏剧场", "中山音乐堂",
            }:
                continue
            items.append(item)

    events = []
    for item in items:
        detail_html = None
        try:
            detail_html = fetcher.fetch_detail(item.detail_url)
        except Exception as exc:
            failures.append((item.detail_url, f"{type(exc).__name__}: {exc}"))
        event = cnso.schedule_item_to_event(item, detail_html=detail_html, today=today)
        if event is not None:
            events.append(event)
    return events, failures, len(paths)


def _parse_today(value: str | None) -> date:
    return date.fromisoformat(value) if value else date.today()


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="CNSO official schedule Runtime: bounded calendar pages -> detail enrichment -> audit -> SQLite")
    parser.add_argument("--audit-dir", required=True, help="dedicated empty NDJSON audit directory")
    parser.add_argument("--out", required=True, help="target SQLite path")
    parser.add_argument("--real", action="store_true", help="fetch the official CNSO site; default uses fixtures")
    parser.add_argument("--fixtures-dir", default=None, help="override the CNSO fixture directory")
    parser.add_argument("--max-pages", type=int, default=cnso.SCHEDULE_MAX_PAGES,
                        help="maximum official schedule pages to scan (default 8)")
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
    fetcher = _LiveFetch() if args.real else _OfflineFixtures(Path(args.fixtures_dir) if args.fixtures_dir else _default_fixtures_dir())

    try:
        _, handle = audit_log.start(
            source=cnso.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_cnso@schedule-runtime",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed {exc}", file=sys.stderr)
        return 1

    failures: list[tuple[str, str]] = []
    try:
        events, failures, pages_scanned = _collect_events(fetcher, today, args.max_pages)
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
    print(f"MODE: {'REAL' if args.real else 'OFFLINE'}; pages_scanned={pages_scanned}; events={written}; page_errors={len(failures)}")
    for event in events:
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
