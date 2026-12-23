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

FIX_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "chordins_core",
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
    # 12 Cellists carries only a stray NCPA ticket LINK, no Beijing stop line:
    # 北京 must stay ANNOUNCED (a NCPA link alone never confirms Beijing).
    assert cel[0].city_maturity["北京"] == P.STAGE_ANNOUNCED


def test_budapest_confirm_beijing_narrative():
    """Budapest (news_1424) narrative "visit National Centre for the Performing
    Arts in Beijing on the 28th/29th" -> 北京 STOP_CONFIRMED (形态 A)."""
    leads = P.discover_project_feed(HOME, {"1424": _NEWS["1424"]})
    bud = _by_group(leads, "Budapest Festival Orchestra")
    assert len(bud) == 1
    assert bud[0].city_maturity["北京"] == P.STAGE_STOP_CONFIRMED
    assert bud[0].city_maturity["上海"] == P.STAGE_STOP_CONFIRMED


def test_khatia_confirm_beijing_form_b():
    """Khatia (news_1437) Form-B "Beijing | 7:30pm on November 18th" with the
    inner-pipe 国家大剧院 anchor -> 北京 STOP_CONFIRMED."""
    leads = P.discover_project_feed(HOME, {"1437": _NEWS["1437"]})
    kha = _by_group(leads, "Khatia Buniatishvili")
    assert len(kha) == 1
    assert kha[0].city_maturity["北京"] == P.STAGE_STOP_CONFIRMED
    assert kha[0].city_maturity["上海"] == P.STAGE_STOP_CONFIRMED
    assert kha[0].city_maturity["广州"] == P.STAGE_STOP_CONFIRMED
    assert kha[0].city_maturity["深圳"] == P.STAGE_STOP_CONFIRMED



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
    """The project store adds ONLY its own tables (project_leads +
    project_changes + project_observations); it never creates the core
    observation/run_meta tables (namespace separation from the Event path)."""
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "leads.db")
        store = P.ProjectTrackerStore(db)
        try:
            tables = {r[0] for r in store._conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            allowed = {"project_leads", "project_changes", "project_observations"}
            # sqlite_sequence is SQLite's AUTOINCREMENT-internal table, not ours.
            tables.discard("sqlite_sequence")
            assert tables == allowed, tables
        finally:
            store.close()


# -- Real isolation bound: a project lead (ANNOUNCED or STOP_CONFIRMED) can
# -- never enter the formal Event/M4 recommendation chain, because the
# -- project DB has NONE of the tables/columns the recommend pipeline reads.
# -- This is a schema/data-flow proof, not merely "object has no event_id".

# Tables the frozen Event/M4 chain (pipeline.sqlite_store) reads/writes.
_CORE_CHAIN_TABLES = ("crawl_runs", "observations", "events")
# Recommendation-relevant columns the events/observations tables expose.
_RECOMMEND_COLUMNS = (
    "is_recommendable", "event_id", "event_json", "ticket_status",
    "data_status", "music_scope",
)


def test_project_lead_db_has_no_recommend_chain_tables():
    """A project-lead DB (with both STOP_CONFIRMED and ANNOUNCED city states)
    contains ONLY the project-own tables — none of the crawl_runs /
    observations / events tables the M4 recommend pipeline depends on."""
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "leads.db")
        store = P.ProjectTrackerStore(db)
        try:
            # 12 Cellists fixture yields 上海+广州 STOP_CONFIRMED and 深圳 ANNOUNCED
            # on ONE project -> a single lead covers both states in the store.
            leads = P.discover_project_feed(HOME, {"1432": _NEWS["1432"]})
            cel = _by_group(leads, "12 Cellists")
            assert len(cel) == 1
            assert cel[0].city_maturity["上海"] == P.STAGE_STOP_CONFIRMED
            assert cel[0].city_maturity["广州"] == P.STAGE_STOP_CONFIRMED
            assert cel[0].city_maturity["深圳"] == P.STAGE_ANNOUNCED
            for lead in leads:
                store.upsert(lead, "2026-12-08T00:00:00")

            actual = {r[0] for r in store._conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            for t in _CORE_CHAIN_TABLES:
                assert t not in actual, t
        finally:
            store.close()


def test_project_lead_table_has_no_recommend_columns():
    """The project_leads table has no recommendation-relevant column, so
    no row it carries could ever be projected into the M4 display layer."""
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "leads.db")
        store = P.ProjectTrackerStore(db)
        try:
            for lead in P.discover_project_feed(HOME, {"1432": _NEWS["1432"]}):
                store.upsert(lead, "2026-12-08T00:00:00")
            cols = {r[1] for r in store._conn.execute(
                "PRAGMA table_info(project_leads)")}
            for c in _RECOMMEND_COLUMNS:
                assert c not in cols, c
        finally:
            store.close()


def test_recommend_chain_queries_fail_on_project_lead_db():
    """Data-flow proof: every SELECT the frozen recommend pipeline issues against
    its DB (observations / events / crawl_runs) raises on a project-lead DB, so
    the recommendation layer physically cannot consume project leads."""
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "leads.db")
        store = P.ProjectTrackerStore(db)
        try:
            for lead in P.discover_project_feed(HOME, {"1432": _NEWS["1432"]}):
                store.upsert(lead, "2026-12-08T00:00:00")
            for table in _CORE_CHAIN_TABLES:
                try:
                    store._conn.execute(f"SELECT * FROM {table}")
                except sqlite3.OperationalError as exc:
                    assert "no such table" in str(exc), (table, exc)
                else:
                    raise AssertionError(
                        f"recommend-chain table {table} unexpectedly readable "
                        "from a project-lead DB")
        finally:
            store.close()


def test_gerstein_keeps_tianjin_and_xian_stop_evidence():
    """Gerstein news_1436 names 'Tianjin on the 18th' and 'Xi'an on the 20th'
    with named venues (天津大剧院, snpac 西安音乐厅). Both must be preserved on the
    project lead as non-primary stop evidence — the五城 tour is not truncated."""
    leads = P.discover_project_feed(HOME, {"1436": _NEWS["1436"]})
    ger = _by_group(leads, "Kirill Gerstein")
    assert len(ger) == 1
    mat = ger[0].city_maturity
    assert mat["天津"] == P.STAGE_STOP_CONFIRMED
    assert mat["西安"] == P.STAGE_STOP_CONFIRMED
    assert mat["上海"] == P.STAGE_STOP_CONFIRMED
    assert mat["广州"] == P.STAGE_STOP_CONFIRMED
    assert mat["深圳"] == P.STAGE_STOP_CONFIRMED


def test_khatia_keeps_xian_and_nanjing_stop_evidence():
    """Khatia news_1437 Form-B names 'Xi'an | ... November 20nd' and
    'Nanjing | ... November 22nd' with named venues (西安音乐厅, jsartcentre /
    江苏大剧院). Both preserved as non-primary stop evidence."""
    leads = P.discover_project_feed(HOME, {"1437": _NEWS["1437"]})
    kha = _by_group(leads, "Khatia Buniatishvili")
    assert len(kha) == 1
    mat = kha[0].city_maturity
    assert mat["西安"] == P.STAGE_STOP_CONFIRMED
    assert mat["南京"] == P.STAGE_STOP_CONFIRMED
    assert mat["北京"] == P.STAGE_STOP_CONFIRMED
    assert mat["上海"] == P.STAGE_STOP_CONFIRMED


def test_vogler_city_list_does_not_fabricate_stops():
    """Vogler news_1447 lists cities ("visiting Shanghai, Nanjing, Wuhan, ...")
    with only a date RANGE (Dec 3rd-14th), no per-day stop. No non-primary stop is
    invented — city list + date range is never turned into concrete stops."""
    art = W.parse_article(_NEWS["1447"], "1447")
    group = W._group_from_title(art.title) or ""
    _wt, window = W.match_tour_window(group, W.parse_homepage_windows(HOME))
    extra = P._extra_city_stops_for_article(_NEWS["1447"], "1447", window)
    assert extra == {}
    leads = P.discover_project_feed(HOME, {"1447": _NEWS["1447"]})
    vog = _by_group(leads, "Vogler")
    assert all(s == P.STAGE_ANNOUNCED for s in vog[0].city_maturity.values())


def test_non_primary_city_stops_never_enter_event_chain():
    """The non-primary stops (天津/西安/news_1436, 南京/news_1437) are preserved at
    the project-lead layer but MUST NOT appear as Events: the Event chain
    (build_events_from_article with the four maturity cities) yields none of them."""
    from datetime import date as _date
    leads = P.discover_project_feed(HOME, {"1436": _NEWS["1436"], "1437": _NEWS["1437"]})
    non_primary = {c for l in leads for c in l.city_maturity
                   if c in ("天津", "西安", "南京")}
    assert non_primary == {"天津", "西安", "南京"}

    today = _date(2026, 1, 1)
    for nid in (1436, 1437):
        art = W.parse_article(_NEWS[str(nid)], str(nid))
        group = W._group_from_title(art.title) or ""
        _wt, window = W.match_tour_window(group, W.parse_homepage_windows(HOME))
        events = W.build_events_from_article(
            _NEWS[str(nid)], nid, window, today=today,
            cities=("上海", "广州", "深圳", "北京"))
        event_cities = {e.city for e in events}
        assert not (event_cities & {"天津", "西安", "南京"}), (
            f"non-primary stop leaked into Event chain: {event_cities}")


def ALL_NEWS():
    return dict(_NEWS)


# -- Venue evidence binding boundary (档位 A final acceptance).
# A non-primary stop's venue must come from the stop's OWN context, not from an
# unrelated paragraph elsewhere in the article body. A city/date anchor in one
# paragraph must not be confirmed by a venue that only appears later in a
# different, unrelated paragraph.

class _Win:
    """A minimal TourWindow-alike for 2026-12 (matches _EXTRA_STOP window)."""
    year = 2026
    month = 12
    start_day = 10
    end_day = 20


def test_stop_scope_stops_at_unrelated_paragraph():
    """A Tianjin stop whose own line names no venue must NOT be confirmed by a
    天津大剧院 that only appears in a later, unrelated paragraph."""
    html = """<html><body>
<p>Kirill Gerstein will perform in Tianjin on the 18th.</p>
<p>He enjoyed his previous visit and looks forward to more shows.</p>
<p>For tickets please visit 天津大剧院 box office.</p>
</body></html>"""
    extra = P._extra_city_stops_for_article(html, "9999", _Win())
    # The stop line alone carries no venue; the 天津大剧院 mention is on the far
    # side of an unrelated paragraph, so no 天津 stop may be confirmed.
    assert "天津" not in extra


def test_stop_scope_confirms_venue_in_same_line():
    """A venue anchor in the SAME stop line still confirms the stop (1437-style
    Form-B, where 'Xi'an | ... Xi'an Concert Hall snpac...' carry the venue)."""
    html = """<html><body>
<p>Xi’an | 7:45pm on December 13th Xi’an Concert Hall snpac.com/sxtheatre/index.html#/ticket/detail/6016</p>
</body></html>"""
    extra = P._extra_city_stops_for_article(html, "9999", _Win())
    assert extra.get("西安") == P.STAGE_STOP_CONFIRMED


def test_stop_scope_confirms_venue_on_immediately_following_ticket_line():
    """A venue on the ticket line immediately after the itinerary paragraph is
    still in the stop's own context (1436-style: 天津 stop then 天津大剧院 link)."""
    html = """<html><body>
<p>Gerstein will start his recital tour in Tianjin on the 18th. Here’s the links to the tickets:</p>
<p>诗篇与幻想——基里尔•格斯坦钢琴独奏音乐会-天津大剧院 [https://tjpolytheatre.polyt.cn/]</p>
</body></html>"""
    extra = P._extra_city_stops_for_article(html, "9999", _Win())
    assert extra.get("天津") == P.STAGE_STOP_CONFIRMED

