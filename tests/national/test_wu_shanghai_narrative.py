"""DP — Wu Promotion 上海停靠 narrative 解析修复 tests.

Fixes the Gerstein real-case gap: the live article names "Shanghai on the 22nd"
alongside Guangzhou/Shenzhen, but 上海 was never extracted because (a) it has no
English venue in the stop sentence and (b) the Chinese ticket-link anchor
"凯迪拉克•上海音乐厅" was not in the venue aliases, while (c) 上海 is excluded
from the permissive narrative path.

The fix is SMALL and does NOT relax Shanghai's confirm gate:
  * adds the real Chinese brand-name alias "凯迪拉克•上海音乐厅"/"凯迪拉克·上海
    音乐厅" -> 上海音乐厅 into the venue tables;
  * admits 上海 into the narrative "City on the Nth" path, but REQUIRES a
    bound Shanghai venue there (a bare "Shanghai on the Nth" with no venue is
    still dropped — strict preserved).

Covered here:
  1. real news_1436 -> 上海 event at 上海音乐厅 2026-09-22 (Chinese alias bound).
  2. English "Shanghai on the Nth" expression is matched.
  3. venue-less Shanghai narrative stop is NOT confirmed (strict kept).
  4. Guangzhou / Shenzhen behavior on the same real article does NOT regress.
  5. 2nd interpunct form ("凯迪拉克·上海音乐厅" U+00B7) also binds.
"""
from datetime import date
import os

from chordins_core.sources.wu_promotion import (
    DiscoveryArticle,
    TourWindow,
    _group_from_title,
    build_events_from_article,
    extract_stop_events,
    match_tour_window,
    parse_article,
    parse_homepage_windows,
)
from chordins_core.models.event import DataStatus

FIX_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "chordins_core",
                       "fixtures", "wu_promotion")
TODAY = date(2026, 1, 1)
GERSTEIN_WINDOW = TourWindow(2026, 9, 16, 27)   # 2026.9.16-27


def _read(name):
    with open(os.path.join(FIX_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def _build_gerstein(cities=("上海", "广州", "深圳")):
    return build_events_from_article(
        _read("news_1436.html"), 1436, GERSTEIN_WINDOW, today=TODAY, cities=cities)


def test_shanghai_chinese_alias_binds_real_gerstein_article():
    """news_1436 names "Shanghai on the 22nd" and links "凯迪拉克•上海音乐厅";
    the fix binds that Chinese venue alias so 上海 is confirmed at 上海音乐厅
    2026-09-22."""
    events = _build_gerstein()
    sh = [e for e in events if e.city == "上海"]
    assert len(sh) == 1
    assert sh[0].venue == "上海音乐厅"
    assert sh[0].event_date == "2026-09-22"
    # start_time absent (narrative) -> NEEDS_CHECK (Discovery source expectation).
    assert sh[0].data_status == DataStatus.NEEDS_CHECK


def test_all_three_cities_extracted_from_real_article():
    """The same real article now yields all three 上海/广州/深圳 stops, each an
    independent event with distinct city/date/event_id."""
    events = _build_gerstein()
    by_city = {e.city: e for e in events}
    assert set(by_city) == {"上海", "广州", "深圳"}
    assert by_city["上海"].event_date == "2026-09-22"
    assert by_city["广州"].event_date == "2026-09-24"
    assert by_city["深圳"].event_date == "2026-09-26"
    ids = {by_city[c].event_id for c in ("上海", "广州", "深圳")}
    assert len(ids) == 3  # no identity collision


def test_english_city_on_nth_matches():
    """Extraction-level: the English "Shanghai on the 22nd" narrative is matched
    and (with the bound venue) yields a Shanghai stop."""
    art = parse_article(_read("news_1436.html"), "1436")
    cands = extract_stop_events(art, GERSTEIN_WINDOW, cities=("上海", "广州", "深圳"))
    sh = [c for c in cands if getattr(c, "_wu_city", None) == "上海"]
    assert len(sh) == 1
    assert sh[0].raw_venue_text == "上海音乐厅"
    assert sh[0].raw_date_text == "2026-09-22"


def test_second_interpunct_form_also_binds():
    """The standard Chinese interpunct "凯迪拉克·上海音乐厅" (U+00B7) binds the
    same venue as the U+2022 "•" form observed on the live article."""
    art = DiscoveryArticle(
        news_id="x", title="Pianist X China Tour",
        prose="Tour in Shanghai on the 5th.\n"
              "凯迪拉克·上海音乐厅 [http://example.com/]",
        source_url="http://wupromotion.com/en/news/x",
    )
    # Use the multi-city cities (the narrative path is only reached there, not
    # in the legacy single-Shanghai strict branch).
    cands = extract_stop_events(art, TourWindow(2026, 5, 1, 10), cities=("上海", "广州"))
    assert len(cands) == 1
    assert cands[0].raw_venue_text == "上海音乐厅"


def test_venue_less_shanghai_narrative_stop_is_NOT_confirmed():
    """Strict gate preserved: "Shanghai on the Nth" WITHOUT a bound Shanghai
    venue must NOT be confirmed (no permissive fallback for 上海) — even though
    the same construct for 广州/深圳 WOULD be kept venue-less."""
    art = DiscoveryArticle(
        news_id="x", title="Trio China Tour",
        prose="Trio performs in Shanghai on the 5th and Guangzhou on the 6th.",
        source_url="http://wupromotion.com/en/news/x",
    )
    win = TourWindow(2026, 5, 1, 10)
    cands = extract_stop_events(art, win, cities=("上海", "广州", "深圳"))
    cities = {getattr(c, "_wu_city", None) for c in cands}
    assert "上海" not in cities          # venue-less Shanghai dropped (strict)
    assert "广州" in cities              # GZ permissive retained (no regression)


def test_guangzhou_and_shenzhen_do_not_regress():
    """On the real article, 广州 keeps its bound 星海音乐厅 and 深圳 stays
    venue-less-but-kept (NEEDS_CHECK) exactly as before the fix."""
    events = _build_gerstein()
    gz = [e for e in events if e.city == "广州"][0]
    sz = [e for e in events if e.city == "深圳"][0]
    assert gz.venue == "星海音乐厅"
    assert gz.event_date == "2026-09-24"
    assert sz.venue is None
    assert sz.event_date == "2026-09-26"
    assert sz.data_status == DataStatus.NEEDS_CHECK


def _read_news(nid):
    return open(os.path.join(FIX_DIR, f"news_{nid}.html"), encoding="utf-8").read()


def _khatia_window():
    home = open(os.path.join(FIX_DIR, "tour_slider.html"), encoding="utf-8").read()
    windows = parse_homepage_windows(home)
    art = parse_article(_read_news(1437), "1437")
    group = _group_from_title(art.title) or ""
    _, window = match_tour_window(group, windows)
    return window


def test_khatia_beijing_form_b_event_with_national_theatre():
    """news_1437 Form-B "Beijing | 7:30pm on November 18th" whose 国家大剧院
    anchor contains an inner pipe ("...订票|音乐厅...国家大剧院") is confirmed:
    北京 Event at 国家大剧院 2026-11-18, time-bound -> VERIFIED."""
    events = build_events_from_article(
        _read_news(1437), 1437, _khatia_window(),
        today=TODAY, cities=("上海", "广州", "深圳", "北京"))
    bj = [e for e in events if e.city == "北京"]
    assert len(bj) == 1
    assert bj[0].venue == "国家大剧院"
    assert bj[0].event_date == "2026-11-18"
    assert bj[0].data_status == DataStatus.VERIFIED  # form-B carries the time


def test_khatia_beijing_does_not_emit_xian_nanjing():
    """The same article names Xi'an and Nanjing stops with official links; neither
    is folded into 北京 (no cross-city mis-mapping)."""
    events = build_events_from_article(
        _read_news(1437), 1437, _khatia_window(),
        today=TODAY, cities=("上海", "广州", "深圳", "北京"))
    cities = {e.city for e in events}
    assert cities == {"上海", "广州", "深圳", "北京"}


def test_budapest_beijing_event_narrative():
    """news_1424 narrative "visit National Centre for the Performing Arts in
    Beijing on the 28th" -> 北京 Event at 国家大剧院 2026-03-28 (形态 A, date-only
    -> NEEDS_CHECK)."""
    home = open(os.path.join(FIX_DIR, "tour_slider.html"), encoding="utf-8").read()
    windows = parse_homepage_windows(home)
    art = parse_article(_read_news(1424), "1424")
    group = _group_from_title(art.title) or ""
    _, window = match_tour_window(group, windows)
    events = build_events_from_article(
        _read_news(1424), 1424, window,
        today=TODAY, cities=("上海", "广州", "深圳", "北京"))
    bj = [e for e in events if e.city == "北京"]
    assert len(bj) == 1
    assert bj[0].venue == "国家大剧院"
    assert bj[0].event_date == "2026-03-28"
    assert bj[0].data_status == DataStatus.NEEDS_CHECK  # narrative, no time


def test_ncpa_link_alone_does_not_confirm_beijing():
    """12 Cellists (news_1432) carries only a stray NCPA ticket LINK and no
    Beijing stop line; building with 北京 requested must NOT emit a Beijing
    Event (a stray link is never confirmation)."""
    home = open(os.path.join(FIX_DIR, "tour_slider.html"), encoding="utf-8").read()
    windows = parse_homepage_windows(home)
    art = parse_article(_read_news(1432), "1432")
    group = _group_from_title(art.title) or ""
    _, window = match_tour_window(group, windows)
    events = build_events_from_article(
        _read_news(1432), 1432, window,
        today=TODAY, cities=("上海", "广州", "深圳", "北京"))
    assert not any(e.city == "北京" for e in events)
    # the NCPA href survives as evidence in the prose of an emitted event
    assert any("wticket.chncpa.org" in (e.program or "") for e in events)


def test_narrative_beijing_not_bound_by_unrelated_ncpa_paragraph():
    """A Beijing narrative stop ("the tour in Beijing on the 5th") whose paragraph
    has NO venue, while 国家大剧院 appears only in an UNRELATED paragraph, must
    NOT be confirmed — the venue lookup is scoped to the stop's own paragraph so
    an unrelated NCPA mention can never bind 北京."""
    art = DiscoveryArticle(
        news_id="x", title="Orchestra China Tour",
        prose="The orchestra will perform in Beijing on the 5th.\n"
              "The National Centre for the Performing Arts in Beijing is a "
              "landmark venue operated by the Chinese Ministry of Culture.",
        source_url="http://wupromotion.com/en/news/x",
    )
    win = TourWindow(2026, 5, 1, 10)
    cands = extract_stop_events(art, win, cities=("上海", "广州", "深圳", "北京"))
    cities = {getattr(c, "_wu_city", None) for c in cands}
    assert "北京" not in cities  # venue-less Beijing stop dropped (strict)


def test_form_b_beijing_not_bound_by_unrelated_ncpa_paragraph():
    """A Beijing Form-B stop line with no venue in its own row, while 国家大剧院
    appears only in a LATER unrelated row, must NOT be confirmed. The venue
    lookup is scoped to the stop row itself, so the unrelated NCPA mention can
    never bind 北京. (Rows are separated by <br /> as on the live block.)"""
    art = DiscoveryArticle(
        news_id="x", title="Recital China Tour",
        prose="Beijing | 8pm on November 10th<br />"
              "The National Centre for the Performing Arts in Beijing hosts many "
              "annual festivals.",
        source_url="http://wupromotion.com/en/news/x",
    )
    win = TourWindow(2026, 11, 1, 15)
    cands = extract_stop_events(art, win, cities=("上海", "广州", "深圳", "北京"))
    cities = {getattr(c, "_wu_city", None) for c in cands}
    assert "北京" not in cities  # venue-less Beijing stop row dropped (strict)


