#!/usr/bin/env python3
"""Wu Promotion — national tour PROJECT-LEAD runtime (DISCOVERY / early-warning).

This is the national-project layer that SEPARATES nationwide *project leads* from
the per-city *concrete Events* the existing ``run_wu_promotion.py`` produces.

It discovers national tour projects (from the homepage "Tour Dates" slider and
the /en/news index), tracks each project's per-city maturity (ANNOUNCED vs
STOP_CONFIRMED), and persists them to a PURPOSE-BUILT project-lead SQLite
(``--out``). A project lead is NEVER an Event: this script does NOT write an
audit run_meta / observation stream and does NOT feed the M4 recommendation
path. Concrete per-city Events continue to flow through ``run_wu_promotion.py``
unchanged.

Modes (mirror the Wu runtime):
  * **OFFLINE (default)**. Reads frozen ``fixtures/wu_promotion/tour_slider.html``
    (homepage slider) plus ``news_<id>.html`` for the articles in ``--news-ids``
    (default the China-bearing fixtures). No network.
  * **REAL (``--real``)**. Calls ``wu_promotion.fetch_homepage()`` and, per
    article id, ``fetch_news(news_id)``; per-tour failures are recorded and
    skipped. A discovery-level (homepage) failure aborts.

A project whose article lacks a homepage window is still recorded as an
announced project (no date window is invented). Repeated runs upsert by stable
key, so early leads are never lost.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Optional

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.sources import wu_project_lead as P  # noqa: E402
from chordins_core.sources import wu_promotion as W  # noqa: E402

_DEFAULT_NEWS_IDS = (1411, 1424, 1432, 1436, 1437, 1441, 1447, 1448)


class _OfflineSeam:
    """Offline fetch seam: homepage slider + per-article fixtures."""

    def __init__(self, fixtures_dir: Path, news_ids):
        self.home_html = (fixtures_dir / "tour_slider.html").read_text(encoding="utf-8")
        self._news: dict[str, str] = {}
        for nid in news_ids:
            p = fixtures_dir / f"news_{int(nid)}.html"
            if p.is_file():
                self._news[str(int(nid))] = p.read_text(encoding="utf-8")

    def fetch_homepage(self) -> str:
        return self.home_html

    def fetch_news(self, news_id: int) -> Optional[str]:
        return self._news.get(str(int(news_id)))


def _collect(seam, news_ids) -> list:
    return P.discover_project_feed(
        seam.fetch_homepage(),
        {str(nid): html for nid, html in seam._news.items()},
    )


def _collect_real(fixtures_dir: Path, news_ids):
    """Live discovery. ``_resolve_real_news_ids`` lists articles dynamically;
    per-article failures are collected, never fatal to other tours."""
    home = W.fetch_homepage()
    news: dict[str, str] = {}
    failures: list = []
    for nid in news_ids:
        try:
            news[str(int(nid))] = W.fetch_news(int(nid))
        except Exception as exc:
            failures.append((nid, f"{type(exc).__name__}: {exc}"))
            print(f"  REAL_SKIP news {nid}: {exc}", file=sys.stderr)
    return P.discover_project_feed(home, news), failures


def _resolve_real_news_ids(args, fixtures_dir) -> tuple:
    if args.news_ids and args.news_ids.strip():
        ids = []
        for chunk in args.news_ids.split(","):
            chunk = chunk.strip()
            if chunk:
                try:
                    ids.append(int(chunk))
                except ValueError:
                    pass
        if ids:
            return tuple(ids)
    try:
        indexed = W.parse_news_index(W.fetch_news_index())
        ids = [nid for nid, _t, _u in indexed]
        if ids:
            return tuple(ids)
    except Exception as exc:
        print(f"  WARNING /en/news index discovery failed ({exc}); defaults",
              file=sys.stderr)
    return _DEFAULT_NEWS_IDS


def _parse_news_ids(value, fixtures_dir) -> tuple:
    if not value:
        return _DEFAULT_NEWS_IDS
    ids = []
    for chunk in value.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            news_id = int(chunk)
        except ValueError:
            continue
        if (fixtures_dir / f"news_{news_id}.html").is_file():
            ids.append(news_id)
    return tuple(ids) or _DEFAULT_NEWS_IDS


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "wu_promotion"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="Wu Promotion national project-lead Discovery: homepage slider "
                    "+ /en/news -> project leads with per-city maturity, persisted "
                    "to a project-lead SQLite (NEVER Events / recommendation).")
    parser.add_argument("--out", required=True, help="target project-lead SQLite path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: fetch live homepage + news (default offline)")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/"
                             "fixtures/wu_promotion)")
    parser.add_argument("--news-ids", default=None,
                        help="comma-separated tour news ids to scan (default: the "
                             "China-bearing fixtures)")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir \
        else _default_fixtures_dir()
    mode = "REAL" if args.real else "OFFLINE"
    print(f"=== run_wu_project_lead (全国项目线索, {mode}) ===")
    print(f"  out            : {args.out}")

    if args.real:
        news_ids = _resolve_real_news_ids(args, fixtures_dir)
        projects, failures = _collect_real(fixtures_dir, news_ids)
    else:
        news_ids = _parse_news_ids(args.news_ids, fixtures_dir)
        seam = _OfflineSeam(fixtures_dir, news_ids)
        projects = _collect(seam, news_ids)
        failures = []

    observed_at = datetime.now().astimezone().isoformat(timespec="seconds")
    store = P.ProjectTrackerStore(args.out)
    try:
        for lead in projects:
            store.upsert(lead, observed_at)
        print(f"PROJECTS_DISCOVERED: {len(projects)}")
        print(f"PROJECTS_PERSISTED : {store.count()}")
        for lead in sorted(projects, key=lambda l: l.key):
            matured = [c for c, s in lead.city_maturity.items() if s == P.STAGE_STOP_CONFIRMED]
            print(f"  {lead.group!r}  win={lead.window_start or '-'}..{lead.window_end or '-'}  "
                  f"confirmed={','.join(matured) or '-'}")
    finally:
        store.close()

    if args.real:
        print(f"REAL_MODE: true (#{len(failures)} per-tour failures)")
        for nid, reason in failures:
            print(f"  REAL_FAIL news={nid} reason={reason}")
    print("NOTE: project leads are NEVER Events; concrete per-city Events flow "
          "through run_wu_promotion.py unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
