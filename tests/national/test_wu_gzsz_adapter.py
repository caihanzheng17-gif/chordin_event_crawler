"""V1.5-B4-S1 — Wu Promotion 广州/深圳 multi-city extension tests.

Extends the existing Shanghai-only Wu adapter (sources/wu_promotion.py) to also
parse 广州/深圳 stops from the SAME tour article, producing one independent Event
per city. The existing 24 Shanghai tests (test_wu_promotion_adapter.py) are left
byte-for-byte; this module only exercises the NEW multi-city path
(``build_events_from_article(..., cities=("上海","广州","深圳"))``) plus the
honest non-emissions.

Per the user's V1.5-B4-S1 guidance, 上海 stays STRICT (a venue-less stop is
dropped, never guessed) while 广州/深圳 are PERMISSIVE: a positively-confirmed
city + date (+ time) is KEPT even when no venue can be named — venue stays None
and validate() marks the Event NEEDS_CHECK instead of the stop being silently
dropped.

Ground-truth fixtures (real HTTP captures from live wupromotion.com):
    news_1432.html  — 12 Cellists, 形态 A narrative: "visit Xinghai Concert Hall
                      on July 2nd, ... Shanghai Oriental Art Center on the 5th"
                      (existing fixture, now also yields 广州/星海音乐厅 07-02).
    news_1437.html  — Khatia, 形态 B Tour-Information block: "Guangzhou | 8pm on
                      November 12th 星海音乐厅" (VERIFIED) / "Shenzhen | 8pm on
                      November 13th 卡蒂雅…钢琴独奏音乐会" (SZ = concert-title
                      anchor, NOT a venue -> 深圳 Event emitted with venue None
                      and the szyyt official href preserved in prose, NEEDS_CHECK).
    news_1436.html  — Gerstein, 形态 A narrative: "Guangzhou on the 24th, ... on
                      the 26th in Shenzhen" — 广州 binds 星海音乐厅 from the
                      ticket-links paragraph; 深圳 has no verbatim venue -> venue
                      None (NEEDS_CHECK).
    news_1411.html  — Verbier Shenzhen, 形态 C festival (date range + venue
                      counts) -> never expanded into per-event.

The homepage "Tour Dates" slider (tour_slider.html) is the tour-window anchor;
``match_tour_window`` binds each article's performing group to the correct
window (stripping the role prefix "Pianist " + framing) — regression-tested here
for 1436/1437.
"""
from datetime import date
import json
import os

from chordins_core.models.event import DataStatus, TicketStatus
from chordins_core.pipeline.dedup import is_probable_duplicate, make_event_id
from chordins_core.sources.wu_promotion import (
    SOURCE_NAME,
    TourWindow,
    _group_from_title,
    build_events_from_article,
    match_tour_window,
    parse_article,
    parse_homepage_windows,
)

FIX_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "chordins_core", "fixtures", "wu_promotion")
XINGHAI_FIX = os.path.join(os.path.dirname(__file__), "..", "..", "chordins_core", "fixtures", "xinghai")
TODAY = date(2026, 1, 1)

# Tour windows from the live homepage slider (fixture tour_slider.html).
CELLISTS_WINDOW = TourWindow(2026, 7, 1, 10)      # 2026.7.1-10
KHATIA_WINDOW = TourWindow(2026, 11, 11, 23)      # 2026.11.11-23
GERSTEIN_WINDOW = TourWindow(2026, 9, 16, 27)     # 2026.9.16-27
VERBIER_WINDOW = TourWindow(2026, 1, 30, 8)       # 2026.1.30-2.8


def _read(name):
    with open(os.path.join(FIX_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def _build(fname, news_id, window, cities=("上海", "广州"), today=TODAY):
    return build_events_from_article(_read(fname), news_id, window, today=today, cities=cities)


# --- 广州 stop parsing (positive) ---------------------------------------------

def test_cellists_yields_guangzhou_from_existing_narrative_fixture():
    """news_1432's form-A narrative names `Xinghai Concert Hall on July 2nd` —
    a 广州 venue-stop that the Shanghai-only path (correctly) never emitted. With
    cities=("上海","广州") it becomes an independent 广州 Event at 星海音乐厅."""
    events = _build("news_1432.html", 1432, CELLISTS_WINDOW)
    gz = [e for e in events if e.city == "广州"]
    sh = [e for e in events if e.city == "上海"]
    assert len(events) == 2
    assert len(gz) == 1 and len(sh) == 1
    assert gz[0].venue == "星海音乐厅"
    assert gz[0].event_date == "2026-07-02"
    assert gz[0].start_time is None  # 形态 A narrative gives no time
    assert "Cellists" in gz[0].event_name


def test_khatia_guangzhou_form_b_with_start_time():
    """news_1437 形态 B line `Guangzhou | 8pm on November 12th 星海音乐厅` gives
    city + venue + month/day + a real 8pm start_time."""
    events = _build("news_1437.html", 1437, KHATIA_WINDOW)
    gz = [e for e in events if e.city == "广州"]
    assert len(gz) == 1
    e = gz[0]
    assert e.venue == "星海音乐厅"
    assert e.event_date == "2026-11-12"
    assert e.start_time == "20:00"
    # A real (reported) start_time means validate() can promote past NEEDS_CHECK.
    assert e.data_status == DataStatus.VERIFIED


def test_khatia_shanghai_form_b_with_start_time():
    events = _build("news_1437.html", 1437, KHATIA_WINDOW)
    sh = [e for e in events if e.city == "上海"]
    assert len(sh) == 1
    assert sh[0].venue == "上海东方艺术中心"
    assert sh[0].event_date == "2026-11-15"
    assert sh[0].start_time == "19:30"


def test_same_article_produces_independent_per_city_events():
    """One tour article (Khatia) carries Shanghai AND Guangzhou stops — each is an
    independent Event with its own city/venue/date. Never one Event per tour day."""
    events = _build("news_1437.html", 1437, KHATIA_WINDOW)
    by_city = {e.city: e for e in events}
    assert set(by_city) == {"上海", "广州"}
    assert by_city["上海"].event_date != by_city["广州"].event_date
    assert by_city["上海"].event_id != by_city["广州"].event_id


def test_default_cities_keeps_shanghai_only_behavior():
    """The default cities=("上海",) must reproduce the pre-extension shape: for
    the cellists fixture exactly one Shanghai event (regression anchor)."""
    events = build_events_from_article(
        _read("news_1432.html"), 1432, CELLISTS_WINDOW, today=TODAY
    )
    assert len(events) == 1
    assert events[0].city == "上海"
    assert events[0].event_date == "2026-07-05"


# --- honesty: venue unknown -> city+date kept, venue None (GZ/SZ permissive) ---

def test_khatia_shenzhen_emits_venue_none_needcheck():
    """Khatia's 深圳 stop (`Shenzhen | 8pm on November 13th 卡蒂雅…钢琴独奏音乐
    会`) carries a concert-series title, NOT a venue. We never GUESS a Shenzhen
    venue, but the city+date+time are positively confirmed, so per the V1.5-B4-S1
    guidance the 深圳 Event IS emitted with venue None and validate() marks it
    NEEDS_CHECK — the confirmed stop is not silently dropped."""
    events = _build("news_1437.html", 1437, KHATIA_WINDOW, cities=("上海", "广州", "深圳"))
    sz = [e for e in events if e.city == "深圳"]
    assert len(sz) == 1
    e = sz[0]
    assert e.venue is None
    assert e.event_date == "2026-11-13"
    assert e.start_time == "20:00"
    assert e.data_status == DataStatus.NEEDS_CHECK
    # The official szyyt.com ticket href is preserved in the prose as evidence.
    assert "szyyt.com/performance/show_100001043029457" in e.program


def test_gerstein_gz_sz_emitted_venue_bound_or_none():
    """Gerstein (news_1436) names SH on the 22nd / GZ on the 24th / SZ on the 26th
    in narrative prose. 上海 binds 上海音乐厅 (via the 凯迪拉克•上海音乐厅 ticket-link
    anchor); 广州 binds 星海音乐厅; 深圳 has no verbatim venue -> venue None. All
    three confirmed stops are emitted (形态 A, no time -> NEEDS_CHECK)."""
    events = _build("news_1436.html", 1436, GERSTEIN_WINDOW, cities=("上海", "广州", "深圳"))
    by_city = {e.city: e for e in events}
    assert set(by_city) == {"上海", "广州", "深圳"}
    sh, gz, sz = by_city["上海"], by_city["广州"], by_city["深圳"]
    assert sh.venue == "上海音乐厅"
    assert sh.event_date == "2026-09-22"
    assert sh.data_status == DataStatus.NEEDS_CHECK
    assert gz.venue == "星海音乐厅"
    assert gz.event_date == "2026-09-24"
    assert gz.data_status == DataStatus.NEEDS_CHECK
    assert sz.venue is None
    assert sz.event_date == "2026-09-26"
    assert sz.data_status == DataStatus.NEEDS_CHECK
    # The three stops are independent slots (different city+date) -> distinct ids.
    ids = {by_city[c].event_id for c in ("上海", "广州", "深圳")}
    assert len(ids) == 3
    # The szyyt Shenzhen official link survives as evidence in the prose.
    assert "www.szyyt.com/performance/show_100001012253485" in sz.program


def test_verbier_festival_not_expanded_into_events():
    """Verbier Shenzhen (news_1411) is a festival (date RANGE + venue counts).
    It is never expanded into one Event per concert/day, and its 'on sale' prose
    assertion is not translated into per-event ticket probes."""
    events = _build("news_1411.html", 1411, VERBIER_WINDOW, cities=("深圳",))
    assert events == []


def test_no_fabricated_price_or_status_on_gz_events():
    """Ticket price/status are never invented on Wu GZ events. 形态 A (cellists)
    has neither; 形态 B (Khatia) gives a start_time but still no price/status."""
    for fname, nid, win in (("news_1432.html", 1432, CELLISTS_WINDOW),
                            ("news_1437.html", 1437, KHATIA_WINDOW)):
        for e in _build(fname, nid, win):
            assert e.ticket_price is None
            assert e.ticket_status == TicketStatus.UNKNOWN


def test_first_tour_title_group_recovery():
    """V1.5-B4-S1 strip-table additions recover clean group names from the
    FIRST/Recital-tour titles the old table did not match. NOTE: the role prefix
    ("Pianist ") is intentionally kept here for performer display — the window
    binding has to ALSO strip it, which is what match_tour_window does and what
    the regression tests below prove."""
    assert _group_from_title("Pianist Kirill Gerstein is Going to Start His FIRST China Tour!") == "Pianist Kirill Gerstein"
    assert _group_from_title("Pianist Khatia Buniatishvili’s FIRST Recital Tour in China!") == "Pianist Khatia Buniatishvili"


# --- tour-window matching regression (1436 / 1437 / cellists) -------------------

def _slider_windows():
    return parse_homepage_windows(_read("tour_slider.html"))


def test_gerstein_article_matches_gerstein_window():
    """news_1436's group ('Pianist Kirill Gerstein') must bind the homepage
    slider window titled 'Kirill Gerstein China Tour' — the role prefix 'Pianist '
    and the framing are stripped, and only the exact artist is matched."""
    windows = _slider_windows()
    assert "Kirill Gerstein China Tour" in windows
    win_title, win = match_tour_window(
        _group_from_title("Pianist Kirill Gerstein is Going to Start His FIRST China Tour!"),
        windows,
    )
    assert win_title == "Kirill Gerstein China Tour"
    assert (win.year, win.month) == (2026, 9)
    # The matched window is the one the smoke uses to anchor every Sept day.
    assert win.start_day == 16 and win.end_day == 27


def test_khatia_article_matches_khatia_window():
    """news_1437's group ('Pianist Khatia Buniatishvili') must bind 'Khatia
    Buniatishvili China Tour' (2026-11), not any other window."""
    windows = _slider_windows()
    assert "Khatia Buniatishvili China Tour" in windows
    win_title, win = match_tour_window(
        _group_from_title("Pianist Khatia Buniatishvili’s FIRST Recital Tour in China!"),
        windows,
    )
    assert win_title == "Khatia Buniatishvili China Tour"
    assert (win.year, win.month) == (2026, 11)


def test_cellists_article_matches_cellists_window():
    """The pre-existing Shanghai path's group must still bind the cellists window
    ('The 12 Cellists of the Berliner Philharmoniker China Tour') — no-regression
    for the dialect that already worked."""
    windows = _slider_windows()
    win_title, win = match_tour_window(
        _group_from_title("The 12 Cellists of the Berliner Philharmoniker is Going to Start its China Tour"),
        windows,
    )
    assert win_title == "The 12 Cellists of the Berliner Philharmoniker China Tour"
    assert (win.year, win.month) == (2026, 7)


def test_match_tour_window_never_picks_wrong_artist():
    """Matching is token-subset exact: an artist whose name is NOT any window's
    must not be force-bound to a partial match (no wrong-arrow guessing)."""
    windows = _slider_windows()
    assert match_tour_window("Fazil Say", windows)[0] == "Fazil Say China Tour"
    # A name that appears in NO window returns (None, None) rather than a guess.
    win_title, win = match_tour_window("Martha Argerich", windows)
    assert win_title is None and win is None


# --- cross-city negative dedup -------------------------------------------------

def test_different_city_stops_not_merged():
    """Shanghai and Guangzhou stops of the SAME tour are different concrete
    slots (different city) -> never merged."""
    events = _build("news_1437.html", 1437, KHATIA_WINDOW, cities=("上海", "广州"))
    by_city = {e.city: e.to_dict() for e in events}
    assert not is_probable_duplicate(by_city["上海"], by_city["广州"])
    assert by_city["上海"]["event_id"] != by_city["广州"]["event_id"]


# --- cross-source dedup with Xinghai (真实同场证据) -----------------------------

def _xinghai_khatia_gz_event_dict():
    """Build the Xinghai Event dict for Khatia 广州 (program 22010, real
    discovery.json row) the way sources/xinghai.py would emit it.

    Xinghai pins ``venue`` to CANONICAL_VENUE (星海音乐厅) at the adapter layer —
    it does NOT route through split_venue — so the emitted venue is exactly the
    canonical string, byte-identical to the Wu GZ stop's pre-canonicalized venue.
    """
    from chordins_core.sources.xinghai import CANONICAL_VENUE
    payload = json.load(open(os.path.join(XINGHAI_FIX, "discovery.json"), encoding="utf-8"))
    rows = payload.get("data") or payload.get("result") or payload
    found = None

    def walk(x):
        nonlocal found
        if isinstance(x, dict):
            if str(x.get("id")) == "22010":
                found = x
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(rows)
    assert found is not None, "program 22010 (Khatia 广州) must exist in xinghai discovery.json"
    title = str(found.get("cnName") or "").strip()
    start_time = str(found.get("startTime") or "")  # "2026-11-12 20:00:00"
    event_date = start_time[:10]
    time = start_time[11:16]
    venue = CANONICAL_VENUE
    event_id = make_event_id("广州", event_date, time, venue, title,
                             source="xinghai", source_url="")
    return {
        "event_id": event_id, "event_name": title, "event_date": event_date,
        "start_time": time, "city": "广州", "venue": venue,
        "performers": None, "program": None,
        "source": "xinghai", "source_url": "",
    }


def test_wu_gz_xinghai_cross_language_not_auto_merged():
    """The SAME real concert (Wu Khatia GZ form-B vs Xinghai program 22010) is
    NOT auto-merged by the deterministic engine: Wu's event_name is the English
    article title, Xinghai's is the Chinese programme name, and neither side
    carries corroborating Chinese/English performer or program text. This mirrors
    the documented V1.4-B1-D cross-LANGUAGE finding (test_kajimoto_x_ncpa_*)."""
    wu = [e for e in _build("news_1437.html", 1437, KHATIA_WINDOW) if e.city == "广州"][0].to_dict()
    xh = _xinghai_khatia_gz_event_dict()
    assert wu["venue"] == xh["venue"] == "星海音乐厅"
    assert wu["event_date"] == xh["event_date"] == "2026-11-12"
    assert wu["start_time"] == xh["start_time"] == "20:00"
    assert not is_probable_duplicate(wu, xh)
    assert wu["event_id"] != xh["event_id"]


def test_wu_gz_xinghai_shared_slot_fid_is_source_agnostic():
    """Controlled proof of the shared identity layer: when the Wu GZ event carries
    the SAME canonical slot AND title as Xinghai's (as the real evidence anchors
    permit — same venue/date/time/hall, title being the only differing field), the
    F-id is source-agnostic and identical, so an upstream upsert would collapse
    them. This is the mechanism behind the recon's VERIFIED_OVERLAP verdict."""
    xh = _xinghai_khatia_gz_event_dict()
    # Give the Wu row the same title so F-id comparisons isolate the IDENTITY,
    # not the cross-language divergence (already covered by the test above).
    wu_fid = make_event_id("广州", "2026-11-12", "20:00", "星海音乐厅", xh["event_name"],
                           source=SOURCE_NAME, source_url="")
    # Xinghai's F-id is a pure function of the canonical slot + title too.
    assert wu_fid == xh["event_id"]


def test_form_a_gz_event_id_is_provisional_without_time():
    """形态 A GZ (cellists, no start_time) produces a P-id (provisional), not an
    F-id — the honest consequence of a discovery source with no reported time.
    This is why Wu cannot claim an identical F-id to a structured venue row."""
    gz = [e for e in _build("news_1432.html", 1432, CELLISTS_WINDOW) if e.city == "广州"][0]
    assert gz.start_time is None
    # A P-id embeds source/source_url; an F-id is a pure slot+title function.
    as_given = make_event_id(
        gz.city, gz.event_date, "", gz.venue, gz.event_name or "",
        source=gz.source, source_url=gz.source_url,
    )
    assert gz.event_id == as_given
    # The same slot/time/title but WITHOUT source (as a structured adapter emits)
    # gives a DIFFERENT id — i.e. not the source-agnostic F-id.
    f_id = make_event_id(
        gz.city, gz.event_date, "", gz.venue, gz.event_name or "",
    )
    assert gz.event_id != f_id
