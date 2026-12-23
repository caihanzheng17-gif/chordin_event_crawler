#!/usr/bin/env python3
"""GSO (广州交响乐团) single-source runtime entry point (formal Runtime activation).

Chain (mirrors run_shoac.py / run_gzdjy.py three-state termination, M2 §3.3)::

    gso.discover(today)                       # four 2026/27 season-series pages
      -> per concert: fetch_concert -> parse_detail -> build_events_from_detail
      -> audit_log.start(source="gso", ...)    # header + fsync FIRST
      -> RunHandle.append_event(e, observed_at) # NDJSON event rows
      -> RunHandle.finish(outcome, emitted, 0, now)
      -> sqlite_store.rebuild(audit_dir, out_db) # three-table SQLite

Contract / reuse:
  * reuses the UNCHANGED ``sources.gso`` adapter (``discover`` / ``crawl_season`` /
    ``parse_detail`` / ``build_events_from_detail`` / ``fetch_*``) and the frozen
    ``pipeline.audit_log`` / ``pipeline.sqlite_store``. No Frozen Core,
    build_event, normalize, classifier, recommendation, dedup, or identity edits.
  * This is the ONLY new runtime entry for GSO this stage; it does not add an
    abstraction layer, does not modify any existing file.

  * OFFLINE (default): fixtures under ``fixtures/gso/`` are injected through the
    two seams ``crawl_season`` already accepts — ``fetch_season_html`` (a season
    series page) and ``fetch_detail_html`` (a single concert page). Fixture
    filenames: ``season_<series>.html`` and ``concert_<date>.html``. NOTE: the
    bundled concert fixtures are dated 2026-09/11 (before any default ``today``),
    so an offline GSO run with today >= those dates legitimately yields 0 events
    (ok_zero) — the honest evidence comes from a ``--real`` run on the live season.

  * REAL mode (``--real``): drives ``gso.crawl_season`` against the live site
    (``gso.fetch_season`` / ``gso.fetch_concert``), feeding the same parse chain.
    A single concert page that fails is recorded and skipped; a discovery-level
    failure aborts (State A). Real mode does not modify the adapter.

Three-state termination (identical to the other run_*.py):
  * State A - collect failed before any append: finish("full_failure", 0, 1, now)
                and fall back to abort_close().
  * State B - append_event() failed mid-run: MUST abort_close() (never finish).
  * State C - normal completion: finish(outcome, actual_appends, 0, now).

Honesty: GSO exposes NO ticket-status token and its 网上购票 button points at a
legacy Xinghai PHP endpoint that currently 404s; ticket_status stays UNKNOWN and
the buy link is surfaced only as a BUY_URL_* diagnostic — never a fabricated
ON_SALE or ticket URL.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import gso  # noqa: E402

_DISCOVERY_STATUS = "PARTIAL"  # four 2026/27 series pages; no sitewide index/sitemap


class _OfflineFixtures:
    """Offline fetch seam for GSO (fixtures/gso/). Maps a season-series URL to
    ``season_<series>.html`` and a concert URL to ``concert_<date>.html``."""

    def __init__(self, fixtures_dir: Path):
        self.fixtures_dir = fixtures_dir

    def _read(self, name: str) -> str:
        path = self.fixtures_dir / name
        if not path.is_file():
            raise gso.GSOError(f"fixture not found: {path}")
        return path.read_text(encoding="utf-8")

    def fetch_season_html(self, url: str) -> str:
        for series, path in gso.SEASON_PATHS.items():
            if path.strip("/") in url or url.rstrip("/").endswith(path.rstrip("/")):
                # Fixture files drop the hyphen (happy-hour -> season_happyhour).
                return self._read(f"season_{series.replace('-', '')}.html")
        raise gso.GSOError(f"no fixture mapping for season url: {url}")

    def fetch_detail_html(self, url: str) -> str:
        match = re.search(r"concert-(\d{4}-\d{2}-\d{2})", url)
        if not match:
            raise gso.GSOError(f"no concert date in url: {url}")
        return self._read(f"concert_{match.group(1)}.html")


def _collect_events(seams: _OfflineFixtures, today: date) -> list:
    """Offline discovery + per-concert build. A concert whose season page is
    discovered but has no ``concert_<date>.html`` detail fixture is skipped
    (honest — no fabricated event), mirroring run_shoac's per-project skip."""
    events = []
    skipped = 0
    for concert in gso.discover(fetch=seams.fetch_season_html, today=today):
        try:
            html = seams.fetch_detail_html(concert.source_url)
        except gso.GSOError:
            skipped += 1
            continue
        events.extend(gso.build_events_from_detail(html, concert, today))
    if skipped:
        print(f"  OFFLINE_SKIP  : {skipped} concert(s) without a detail fixture")
    return events


def _collect_events_real(today: date):
    events = gso.crawl_season(
        fetch_season_html=gso.fetch_season,
        fetch_detail_html=gso.fetch_concert,
        today=today,
    )
    return events, []


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "gso"


def _args(argv=None):
    ap = argparse.ArgumentParser(
        description="GSO (广州交响乐团) single-source Runtime: season discovery -> "
                    "per-concert detail -> Events -> audit NDJSON -> SQLite. "
                    "Default = offline (fixtures, no network); --real = live.")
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
    print(f"=== run_gso ({mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}")

    try:
        run_id, handle = audit_log.start(
            source=gso.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_gso@runtime",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    events = None
    try:
        if args.real:
            events, _ = _collect_events_real(today)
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
