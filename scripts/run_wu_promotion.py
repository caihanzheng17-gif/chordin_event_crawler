#!/usr/bin/env python3
"""Wu Promotion (吴氏策划) — national promoter single-source runtime entry.

Chain (mirrors ``run_kajimoto.py`` / ``run_shoac.py`` / ``run_sso_offline.py``
three-state termination, M2 §3.2/§3.3/§6)::

    fetch/parse the homepage "Tour Dates" slider         # Discovery surface
      -> parse_homepage_windows(home_html)               # {tour title -> window}
      -> per tour news article:
           parse_article(html, news_id)                  # group name recovered
           match_tour_window(group, windows)             # bind stop prose to window
           build_events_from_article(html, news_id, window,
                                     today=..., cities=...)  # List[Event]
      -> audit_log.start(source="wupromotion", ...)  # header + fsync first
      -> RunHandle.append_event(e, observed_at)    # NDJSON event rows
      -> RunHandle.finish(outcome, emitted, 0, now)  # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)   # three-table SQLite

Contract / reuse (全国-layer authorization):
  * reuses the UNCHANGED building blocks ``sources.wu_promotion``
    (``parse_homepage_windows`` / ``parse_article`` / ``match_tour_window`` /
    ``build_events_from_article`` / ``fetch_homepage`` / ``fetch_news``) and the
    frozen ``pipeline.audit_log`` / ``pipeline.sqlite_store``, and the existing
    M4-S3 recommendation entry unchanged.
  * This is the ONLY new runtime entry point for Wu Promotion this stage; it
    does NOT add an abstraction layer, does NOT implement ``run_source``, and
    does NOT modify Event V1.1 schema or any Frozen Core file.

  * **OFFLINE (default)**. ``fetch_homepage`` / ``fetch_news`` (network) are
    NEVER called unless ``--real`` is passed. Offline payloads come from
    ``fixtures/wu_promotion/`` via an injected fetch seam:
      * ``tour_slider.html``  -> the homepage Tour slider (Discovery): parsed by
        ``parse_homepage_windows`` into the tour windows.
      * ``news_<id>.html``    -> a per-tour news article, served by news id
        (``news_1411.html`` -> news_id 1411). A news id with NO matching fixture
        is skipped (honest — no fabricated event).

  * **REAL mode (``--real``)**. Calls ``sources.wu_promotion.fetch_homepage()``
    then, per tour news id, ``fetch_news(news_id)``, feeding the same
    build/audit/sqlite chain. A single tour that fails (transport/parse) is
    recorded in ``failures`` and skipped; a discovery-level (homepage) failure
    aborts (State A). Real mode does NOT modify ``sources/wu_promotion.py``,
    Event Schema, Frozen Core, recommendation, dedup, identity, or the Review
    Layer.

Three-state termination (identical to the other run_*.py, M2 §3.3):
  * State A - collect/build failed before any append: ``finish("full_failure", 0,
                page_errors>=1, now)`` and fall back to ``abort_close()``.
  * State B - append_event() failed mid-run: MUST ``abort_close()`` (never
                finish) -> replay=incomplete -> query_eligible=0.
  * State C - normal completion: ``finish(outcome, actual_successful_appends,
                0, now)``; events_emitted is the real count.

Discovery completeness: the Wu homepage Tour slider is a single page and the
adapter does not expose a pagination cap or an empty-page-end signal, so the
source-level ``discovery`` status is reported **UNKNOWN** (Route A-style
honesty, mirroring SSO/SHOAC/KAJIMOTO) — we never claim Discovery COMPLETE from
a stop we cannot classify.

City gate (multi-city, V1.5-B4-S1): the same tour article may carry several
China stops; the default cities bring through 上海 (strict) + 广州/深圳
(permissive) exactly as ``sources.wu_promotion.build_events_from_article``
already emits them — the adapter decides which per-city stop becomes an Event.
A venue name is never treated as a city, and no China stop is ever reverse
inferred.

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
from sources import wu_promotion  # noqa: E402


# Route-A style: Wu single-page Discovery does not expose a distinct discovery
# termination reason (same honesty as SSO/SHOAC/KAJIMOTO).
_DISCOVERY_STATUS_ROUTE_A = "UNKNOWN"

# Default per-city selection. ``build_events_from_article`` takes a ``cities``
# argument; we pass the full multi-city set (上海 strict + 广州/深圳 permissive)
# matching the smoke's --gzsz behaviour so every China stop the adapter already
# emits comes through unchanged.
_DEFAULT_CITIES = ("上海", "广州", "深圳")

# Default tour news ids that carry China stops (all have offline fixtures in
# fixtures/wu_promotion/: 1411 Verbier(debut)/1424 Budapest/1432 12 Cellists/
# 1436 Gerstein/1437 Khatia).
_DEFAULT_NEWS_IDS = (1411, 1424, 1432, 1436, 1437)


class _OfflineFixtures:
    """Offline fetch seam for the Wu Promotion adapter.

    Serves the frozen ``fixtures/wu_promotion/`` payloads:
      * ``tour_slider.html``  -> the homepage Tour slider, fed to
        ``parse_homepage_windows`` for the Discovery windows.
      * ``news_<id>.html``    -> a per-tour news article keyed by its news id
        (``news_1436.html`` -> news_id 1436). A news id with no matching
        fixture cannot produce an Event and is skipped (honest — no fabricated
        event).
    """

    def __init__(self, fixtures_dir: Path, news_ids):
        self.home_html = _load_fixture(fixtures_dir / "tour_slider.html")
        self._news: dict[int, str] = {}
        for news_id in news_ids:
            path = fixtures_dir / f"news_{int(news_id)}.html"
            if path.is_file():
                self._news[int(news_id)] = _load_fixture(path)

    def fetch_homepage(self) -> str:
        return self.home_html

    def fetch_news(self, news_id) -> Optional[str]:
        return self._news.get(int(news_id))


def _load_fixture(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"fixture not found: {path}")
    return path.read_text(encoding="utf-8")


def _collect_events(seams: _OfflineFixtures, today: date, cities: tuple) -> list:
    """Drive the homepage-Discovery -> per-tour build chain offline.

    Mirrors the real Wu flow's call sequence but every fetch is served from the
    frozen fixtures. Returns all Events across the resolvable tour articles.
    """
    windows = wu_promotion.parse_homepage_windows(seams.fetch_homepage())
    events: list = []
    for news_id in sorted(seams._news):
        html = seams.fetch_news(news_id)
        if html is None:
            # No article fixture -> cannot build an Event; skip (honest).
            continue
        events.extend(_bind_and_build(html, news_id, windows, today, cities))
    return events


def _collect_events_real(today: date, cities: tuple, news_ids: tuple):
    """Drive the live homepage-Discovery -> per-tour build chain.

    Call order (dependency-respecting)::

        wu_promotion.fetch_homepage()            # Discovery (Tour slider, 1 page)
          -> wu_promotion.parse_homepage_windows(home)   # {tour title -> window}
          -> per news_id:
               wu_promotion.fetch_news(news_id)  # article HTML
               -> wu_promotion.parse_article      # group name recover
               -> wu_promotion.match_tour_window  # bind to the right window
               -> wu_promotion.build_events_from_article(...)  # Event construction

    A single tour article that fails (transport/parse) is recorded in
    ``failures`` and skipped so one bad tour does not abort the whole walk; a
    discovery-level (homepage) failure propagates (State A abort in main).

    Returns ``(events, failures)`` where ``failures`` is ``[(news_id, reason)]``.
    """
    home = wu_promotion.fetch_homepage()
    windows = wu_promotion.parse_homepage_windows(home)
    events: list = []
    failures: list = []
    for news_id in news_ids:
        try:
            html = wu_promotion.fetch_news(news_id)
            events.extend(
                _bind_and_build(html, news_id, windows, today, cities))
        except Exception as exc:
            failures.append((news_id, f"{type(exc).__name__}: {exc}"))
            print(f"  REAL_SKIP news {news_id}: {exc}", file=sys.stderr)
    return events, failures


def _bind_and_build(html: str, news_id, windows, today: date, cities: tuple) -> list:
    """Parse one article, bind it to its tour window, and build its Events.

    The window is required by ``build_events_from_article`` (stop prose is
    anchored to the tour's month), so an article whose group cannot be matched
    to any homepage window is skipped rather than guessed.
    """
    art = wu_promotion.parse_article(html, str(news_id))
    group = wu_promotion._group_from_title(art.title) or ""
    _win_title, window = wu_promotion.match_tour_window(group, windows)
    if window is None:
        return []
    return wu_promotion.build_events_from_article(
        html, str(news_id), window, today=today, cities=cities)


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "fixtures" / "wu_promotion"


def _parse_cities(value: str) -> tuple:
    if not value or value.strip().lower() == "gzsz":
        return _DEFAULT_CITIES
    cities = tuple(c.strip() for c in value.split(",") if c.strip())
    return cities or _DEFAULT_CITIES


def _parse_news_ids(value: str, fixtures_dir: Path) -> tuple:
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
            # Not an int; skip it honestly (no fabrication) and move on.
            print(f"  WARNING invalid --news-ids entry {chunk!r} ignored",
                  file=sys.stderr)
            continue
        # Detail-level offline mapping: only carry an id whose fixture exists.
        path = fixtures_dir / f"news_{news_id}.html"
        if not path.is_file():
            print(f"  WARNING news {news_id}: no fixture -> skipped (honest)",
                  file=sys.stderr)
            continue
        ids.append(news_id)
    return tuple(ids) or _DEFAULT_NEWS_IDS


def _parse_explicit_ids(value: Optional[str]) -> tuple:
    """Parse an explicit ``--news-ids`` comma list into ints (REAL mode only).

    Unlike the offline ``_parse_news_ids``, REAL mode does NOT require each id to
    have an offline fixture — a live /en/news/{id} fetch does not need one — so a
    non-numeric token is skipped here too, but numeric ids are kept even if no
    fixture exists. Unparseable tokens are skipped honestly (no fabrication).
    """
    if not value:
        return ()
    ids = []
    for chunk in value.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            ids.append(int(chunk))
        except ValueError:
            print(f"  WARNING invalid --news-ids entry {chunk!r} ignored",
                  file=sys.stderr)
    return tuple(ids)


def _resolve_real_news_ids(args, fixtures_dir) -> tuple:
    """REAL-mode article selection: dynamic discovery, then explicit compat.

    Primary = the official /en/news index page (``fetch_news_index`` ->
    ``parse_news_index``): the adapter discovers whatever articles the site
    currently lists instead of depending on a hardcoded list as the only entry.

      * ``--news-ids`` explicitly given -> use exactly that list (no fixture
        gate in REAL mode).
      * otherwise -> discover from /en/news; if discovery returns nothing or
        the fetch fails, fall back to the historical default ids with a
        warning (kept only as an explicit compat fallback, never the sole
        discovery path).
    """
    if args.news_ids and args.news_ids.strip():
        explicit = _parse_explicit_ids(args.news_ids)
        if explicit:
            print(f"  using explicit --news-ids: {','.join(str(i) for i in explicit)}")
            return explicit
    try:
        index_html = wu_promotion.fetch_news_index()
        discovered = [nid for nid, _t, _u in wu_promotion.parse_news_index(index_html)]
    except Exception as exc:
        print(f"  WARNING /en/news index discovery failed ({exc}); using default",
              file=sys.stderr)
        return _DEFAULT_NEWS_IDS
    if not discovered:
        print("  WARNING /en/news index yielded no article ids; using default",
              file=sys.stderr)
        return _DEFAULT_NEWS_IDS
    shown = ",".join(str(i) for i in discovered[:25])
    print(f"  DISCOVERED news ids from /en/news ({len(discovered)}): "
          f"{shown}{'...' if len(discovered) > 25 else ''}")
    return tuple(discovered)


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="Wu Promotion single-source Runtime: "
                    "homepage Discovery -> per-tour build_events -> audit NDJSON "
                    "-> SQLite. Default = offline (injected fixtures, no network); "
                    "--real = live Wu homepage + news fetch")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call Wu live fetch_homepage/fetch_news; "
                             "default offline (no network)")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/"
                             "fixtures/wu_promotion)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD passed to build_events_from_article "
                             "(past-date gate); default date.today()")
    parser.add_argument("--news-ids", default=None,
                        help="comma-separated tour news ids to build "
                             "(default: the China-bearing article fixtures "
                             "1411,1424,1432,1436,1437)")
    parser.add_argument("--cities", default=None,
                        help="comma-separated stop cities to scan, e.g. "
                             "\"上海,广州,深圳\" (default multi-city set "
                             "上海,广州,深圳); also accepts \"gzsz\" for 广州,深圳")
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

    cities = _parse_cities(args.cities)

    mode = "REAL" if args.real else "OFFLINE"
    print(f"=== run_wu_promotion (全国, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir   : {fixtures_dir}")
    print(f"  audit-dir      : {audit_dir}")
    print(f"  out            : {out_db}")
    print(f"  today          : {today.isoformat()}")
    print(f"  cities         : {'+'.join(cities)}")

    if args.real:
        news_ids = _resolve_real_news_ids(args, fixtures_dir)
    else:
        # Offline: the fixtures that exist decide the effective news id set, so
        # the detail-level offline mapping is honoured (a missing fixture ->
        # that id simply contributes nothing).
        news_ids = _parse_news_ids(args.news_ids, fixtures_dir)
    print(f"  news-ids       : {','.join(str(i) for i in news_ids)}")

    # State any: create + fsync a fresh header BEFORE any crawl (audit_log.start
    # contract). A crash afterward leaves a replay-detectable incomplete.
    try:
        run_id, handle = audit_log.start(
            source=wu_promotion.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_wu_promotion@national",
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
            events, real_failures = _collect_events_real(today, cities, news_ids)
        else:
            seams = _OfflineFixtures(fixtures_dir, news_ids)
            events = _collect_events(seams, today, cities)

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
        print(f"REAL_MODE     : true  (# {len(real_failures)} tour-level "
              f"network/parse failures recorded)")
        for news_id, reason in real_failures:
            print(f"  REAL_FAIL     : news={news_id} reason={reason}")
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
