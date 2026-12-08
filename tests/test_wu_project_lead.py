"""DP — Wu Promotion national project-lead layer tests.

Verifies the separation between NATIONAL TOUR PROJECT leads and per-city
concrete Events:

  * ``discover_project_feed`` turns the homepage Tour slider + per-tour news
    articles into one project lead per national tour, with per-city maturity
    (ANNOUNCED vs STOP_CONFIRMED).
  * A project lead is NEVER a concrete Event (it is not produced by
    ``build_events_from_article`` and carries no ``event_id``).
  * The same tour = one project across the slider and the article stream (no
    duplicate keys).
  * Repeated runs upsert by stable key so early leads are never lost.
  * An article that matches no home window (e.g. the Shenzhen Verbier Festival
    2027 announcements) is recorded as an announced project WITHOUT an invented
    date window.

Ground truth from the real fixtures (matches the live wupromotion.com slider +
articles):
  * news_1436 Gerstein  -> confirmed 广州+深圳 (permissive; 上海 has no stop)
  * news_1437 Khatia    -> confirmed 上海+广州+深圳
  * news_1432 12 Cellists -> confirmed 上海+广州
  * news_1424 Budapest  -> confirmed 上海
  * news_1441/1448 Verbier Shenzhen 2027 -> announced, NO window
"""
import json
import os
import sqlite3
import tempfile

from chordins_core.sources import wu_project_lead as P
from chordins_core.sources import wu_promotion as W

FIX_DIR = os.path.join(os.path.dirname(__file__), "..", "chordins_core",
                       "fixtures", "wu_promotion")


def _load(name):
    with open(os.path.join(FIX_DIR, name), encoding="utf-8") as fh:
        return fh.read()


HOME = _load("tour_slider.html")
_NEWS = {str(nid): _load(f"news_{nid}.html") for nid in (1411, 1424, 1432, 1436, 1437, 1441, 1447, 1448)}


def _by_group(leads, group_part):
    return [l for l in leads if group_part in l.group]


def test_project_leads_are_not_events():
    """A project lead is never a concrete Event: it carries no event_id and is
    the output of the project feed, not of build_events_from_article."""
    leads = P.discover_project_feed(HOME, {})
    assert leads, "slider alone must surface projects"
    for lead in leads:
        assert not hasattr(lead, "event_id")
        assert lead.key.startswith("wu:")
        # city maturity is always a known stage, never a fabricated event.
        for stage in lead.city_maturity.values():
            assert stage in (P.STAGE_ANNOUNCED, P.STAGE_STOP_CONFIRMED)


def test_slider_separates_announced_from_confirmed():
    """Gerstein (news_1436) names SH on the 22nd / GZ on the 24th / SZ on the 26th;
    each city's stop is confirmed (上海 via the 凯迪拉克•上海音乐厅 alias), so all
    three are STOP_CONFIRMED on the project."""
    leads = P.discover_project_feed(HOME, {"1436": _NEWS["1436"]})
    ger = _by_group(leads, "Kirill Gerstein")
    assert len(ger) == 1, "one project per tour even when article carries multiple cities"
    mat = ger[0].city_maturity
    assert mat["广州"] == P.STAGE_STOP_CONFIRMED
    assert mat["深圳"] == P.STAGE_STOP_CONFIRMED
    assert mat["上海"] == P.STAGE_STOP_CONFIRMED


def test_per_city_maturity_is_independent():
    leads = P.discover_project_feed(HOME, {"1437": _NEWS["1437"]})
    kha = _by_group(leads, "Khatia Buniatishvili")
    assert len(kha) == 1
    assert kha[0].city_maturity["上海"] == P.STAGE_STOP_CONFIRMED
    assert kha[0].city_maturity["广州"] == P.STAGE_STOP_CONFIRMED
    assert kha[0].city_maturity["深圳"] == P.STAGE_STOP_CONFIRMED


def test_same_tour_is_one_project_across_slider_and_article():
    """Matching a news article to its homepage window must NOT spawn a second
    project key for the same tour."""
    leads = P.discover_project_feed(HOME, ALL_NEWS())
    keys = [l.key for l in leads]
    assert len(keys) == len(set(keys)), "no duplicate project keys"
    # Budapest appears once and carries its confirmed 上海 stop.
    bud = _by_group(leads, "Budapest Festival Orchestra")
    assert len(bud) == 1
    assert bud[0].city_maturity["上海"] == P.STAGE_STOP_CONFIRMED


def test_cellists_confirm_shanghai_and_guangzhou():
    leads = P.discover_project_feed(HOME, {"1432": _NEWS["1432"]})
    cel = _by_group(leads, "12 Cellists")
    assert len(cel) == 1
    assert cel[0].city_maturity["上海"] == P.STAGE_STOP_CONFIRMED
    assert cel[0].city_maturity["广州"] == P.STAGE_STOP_CONFIRMED
    assert cel[0].city_maturity["深圳"] == P.STAGE_ANNOUNCED


def test_no_window_announcement_is_recorded_without_invented_window():
    """/en/news Verbeier Shenzhen 2027 announcement has no home window; it is
    recorded as an announced project but its date window stays None (honest)."""
    leads = P.discover_project_feed(HOME, {"1441": _NEWS["1441"]})
    vb = [l for l in leads if "Verbier" in l.group]
    assert len(vb) == 1
    assert vb[0].window_start is None and vb[0].window_end is None
    assert all(s == P.STAGE_ANNOUNCED for s in vb[0].city_maturity.values())


def test_cross_month_window_end_is_not_invented():
    """Budapest window (2026.3.27 - 4.4) is cross-month: the adapter's day-only
    end (4) has no month info, so the project-lead layer keeps window_end=None
    rather than emitting a wrong/backwards 2026-03-04 date (honest no-guess)."""
    leads = P.discover_project_feed(HOME, {"1424": _NEWS["1424"]})
    bud = _by_group(leads, "Budapest Festival Orchestra")
    assert len(bud) == 1
    assert bud[0].window_start == "2026-03-27"
    assert bud[0].window_end is None
    assert bud[0].city_maturity["上海"] == P.STAGE_STOP_CONFIRMED


def test_confirmed_stops_for_article_no_events_built():
    """confirmed_stops_for_article returns only the positive stops and does NOT
    construct Events (it has no way to — it never calls build_events). Gerstein
    now confirms 上海 too (凯迪拉克•上海音乐厅 alias binds 上海音乐厅)."""
    art = W.parse_article(_NEWS["1436"], "1436")
    group = W._group_from_title(art.title) or ""
    _wt, window = W.match_tour_window(group, W.parse_homepage_windows(HOME))
    stops = P.confirmed_stops_for_article(_NEWS["1436"], "1436", window)
    assert stops == {"上海": P.STAGE_STOP_CONFIRMED,
                     "广州": P.STAGE_STOP_CONFIRMED,
                     "深圳": P.STAGE_STOP_CONFIRMED}


def test_dup_group_uses_window_group_not_longer_title(monkeypatch):
    """Even when an article title is wordier than the window, the project is
    keyed by the WINDOW group, so one tour stays one project."""
    # Fortify: match must return a window whose title group differs from the
    # long news title — Gerstein news_1436 vs window title proves it.
    leads = P.discover_project_feed(HOME, {"1436": _NEWS["1436"]})
    ger = _by_group(leads, "Kirill Gerstein")
    assert len(ger) == 1
    # the key is built from the window group, not the wordy article title
    assert "FIRST China Tour" not in ger[0].key


def test_store_upsert_keeps_first_seen_and_does_not_lose_leads():
    """Repeated runs upsert by stable key: first_seen is preserved and count is
    stable; an early lead is never lost (long-lived project tracking)."""
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "leads.db")
        store = P.ProjectTrackerStore(db)
        try:
            leads = P.discover_project_feed(HOME, _NEWS)
            # First run seeds first_seen from the observed_at.
            for i, lead in enumerate(leads):
                store.upsert(lead, f"2026-12-08T00:00:{i:02d}")
            n1 = store.count()
            row1 = store._conn.execute(
                "SELECT first_seen,last_seen FROM project_leads WHERE key=?",
                (leads[0].key,)).fetchone()

            # Run again later: first_seen is preserved, last_seen advances.
            for lead in P.discover_project_feed(HOME, _NEWS):
                store.upsert(lead, "2026-12-20T00:00:00")
            n2 = store.count()
            row2 = store._conn.execute(
                "SELECT first_seen,last_seen FROM project_leads WHERE key=?",
                (leads[0].key,)).fetchone()

            assert n1 == n2 == len(leads) and n2 > 0
            assert row1[0] == row2[0] and row1[0].startswith("2026-12-08")
            assert row2[1] == "2026-12-20T00:00:00"
            assert row2[1] != row2[0]
        finally:
            store.close()


def test_own_schema_does_not_touch_core():
    """The project store adds ONLY its own table; it never creates the core
    observation/run_meta tables (namespace separation from the Event path)."""
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "leads.db")
        store = P.ProjectTrackerStore(db)
        try:
            tables = {r[0] for r in store._conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            assert tables == {"project_leads"}
        finally:
            store.close()


def ALL_NEWS():
    return dict(_NEWS)
