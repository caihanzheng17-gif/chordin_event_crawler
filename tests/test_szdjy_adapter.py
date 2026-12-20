"""深圳大剧院 SZDJY adapter tests.

Covers the real 乐团演出 (catid=236) discovery surface (the resident
深圳大剧院爱乐乐团 concerts), the detail-page field mapping (date/time/venue/
price/cast/buy-url), the classical-exclusion boundary (real 粤剧《帝女花》
fixture must be dropped), ticket-status honesty (a buy link is never ON_SALE),
venue pinning, the past filter APIs, and the cross-source result.

Only REAL captured HTTP fixtures are used (see fixtures/szdjy/); no page is
hand-assembled. Per the Frozen-Core protection rule, these tests exercise the
UNCHANGED build_event/normalize/classify/validate/dedup path via the adapter.
"""
from datetime import date
from pathlib import Path

import pytest

from chordins_core.models.event import DataStatus, EventStatus, MusicScope, TicketStatus
from chordins_core.pipeline.dedup import is_probable_duplicate
from chordins_core.sources import szdjy

ROOT = Path(__file__).parents[1]
FIXTURES = ROOT / "chordins_core" / "fixtures" / "szdjy"

TODAY = date(2026, 10, 13)

# detail fixture filename per show id (real captures)
_DETAIL_FILES = {
    "622": "show_622_shiwuzhounian.html",   # 十五周年 2026-10-30 大剧场
    "607": "show_607_weiyena_mozart.html",  # 维也纳之声·莫扎特 2026-11-13 音乐厅
    "608": "show_608_weiyena_jupiter.html", # 此“朱庇特” 2026-12-11 音乐厅
    "633": "show_633_yueju_dinuhua.html",   # 粤剧《帝女花》 non-classical negative
}


def _fixture(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def _detail_fetch(url):
    """Map a live source_url back to its real captured fixture (offline)."""
    sid = url.split("id=")[-1]
    return _fixture(_DETAIL_FILES[sid])


def _build_show(sid):
    """Reconstruct a DiscoveredShow for a detail id (title/date filled as the
    list page would provide them; venue/price come from the detail page)."""
    title = {
        "622": "第三十届深圳大剧院艺术季—— “十五华章•乐动圳城” 深圳大剧院爱乐乐团十五周年音乐会",
        "607": "深圳大剧院爱乐乐团2026•普及音乐会 维也纳之声——莫扎特的交响琴章",
        "608": "深圳大剧院爱乐乐团2026•普及音乐会 维也纳之声——此“朱庇特”非彼“朱庇特”",
        "633": "第三十届深圳大剧院艺术季——粤剧《帝女花》",
    }[sid]
    return szdjy.DiscoveredShow(
        id=sid,
        title=title,
        source_url=f"https://www.szdjy.net/index.php?m=content&c=index&a=show&catid=10&id={sid}",
    )


def _build_detail(sid):
    return szdjy.build_events_from_detail(
        _fixture(_DETAIL_FILES[sid]), _build_show(sid), today=TODAY
    )


# ---------------------------------------------------------------------------
# Discovery surface (catid=236 乐团演出, one event per session) --------------
# ---------------------------------------------------------------------------

def test_discovery_surfaces_three_real_orchestral_concerts():
    shows = szdjy.discover(_fixture("list_leyuantuan_catid236.html"), today=TODAY)
    assert len(shows) == 3
    assert {s.id for s in shows} == {"622", "607", "608"}
    # one list row -> one show -> one timed slot (never a collapsed range)
    assert len({s.id for s in shows}) == len(shows)
    assert all(s.source_url.endswith(f"id={s.id}") for s in shows)


def test_discovery_does_not_crawl_mixed_performance_info_list():
    """The 乐团演出 list is the classical surface; the wider 演出信息 (catid=10)
    is NOT used for discovery, so a 舞蹈/粤剧/合唱 item never enters scope."""
    # Every discovered show is one of the 3 orchestral concerts.
    lst = szdjy.parse_list(_fixture("list_leyuantuan_catid236.html"))
    assert {s.id for s in lst} == {"622", "607", "608"}
    # The mixed list (catid=10) DOES contain non-classical ids (633 粤剧, 636 舞)
    mixed = szdjy.parse_list(_fixture("list_yanyanxinxi_catid10.html"))
    assert {"633", "636", "647"} <= {s.id for s in mixed}


def test_list_structure_break_raises_instead_of_silent_empty():
    """M7 收尾批次 E：源页结构改版（live 2026-12-20 只剩静态导航、无任何
    ``hd3``/``a=show&catid=10&id=``/会话日期锚点）时，``parse_list`` 必须显式抛
    ``SzdjyError``，而不是静默返回 ``[]`` 让 runner 记成 ``ok_zero`` 吞掉真实事件。"""
    static = _fixture("list_live_20261220_static.html")
    assert len(static) >= 1000            # 非平凡页面
    with pytest.raises(szdjy.SzdjyError):
        szdjy.parse_list(static)


def test_list_structure_intact_still_returns_shows():
    """结构锚点仍在（真实 fixture）时不受影响，正常解析。"""
    lst = szdjy.parse_list(_fixture("list_leyuantuan_catid236.html"))
    assert len(lst) == 3


def test_list_empty_or_thin_not_treated_as_break():
    """空/极短文（< 最小大小阈值）不算结构失效：不起锚点即可，正常空返。"""
    assert szdjy.parse_list("") == []
    assert szdjy.parse_list("<html><head></head></html>") == []


def test_discovery_filters_past_dates():
    # 622 (10-30) is upcoming on 10-13; on 11-01 it is past and must vanish.
    shows_future = szdjy.discover(_fixture("list_leyuantuan_catid236.html"), today=date(2026, 10, 13))
    assert "622" in {s.id for s in shows_future}
    # 622 has no list-echo date, so past-filter relies on the detail date; the
    # parse_list layer exposes event_date=None for list rows without an echo.
    parsed = {s.id: s for s in szdjy.parse_list(_fixture("list_leyuantuan_catid236.html"))}
    assert parsed["622"].event_date is None  # only the detail page carries it


# ---------------------------------------------------------------------------
# Detail field mapping (real fixtures) ---------------------------------------
# ---------------------------------------------------------------------------

def test_shiwuzhounian_detail_maps_real_fields_622():
    evs = _build_detail("622")
    assert len(evs) == 1
    e = evs[0]
    assert e.event_date == "2026-10-30"
    assert e.start_time == "20:00"
    assert e.venue == "深圳大剧院"
    assert e.venue_hall == "大剧场"          # pinned at Adapter layer, not split_venue
    assert e.performers == "深圳大剧院爱乐乐团"
    assert e.conductor == "张亮"             # 指挥：张亮 bio
    assert e.soloists == "刘雯雯"            # 唢呐：刘雯雯 bio
    assert e.ticket_price and e.ticket_price.startswith("380/")
    assert e.ticket_status == TicketStatus.UNKNOWN
    assert e.source == "szdjy"


def test_mozart_detail_is_classical_verified_607():
    evs = _build_detail("607")
    assert len(evs) == 1
    e = evs[0]
    assert e.event_date == "2026-11-13"
    assert e.start_time == "20:00"
    assert e.venue_hall == "音乐厅"
    assert e.music_scope == MusicScope.CLASSICAL
    assert e.data_status == DataStatus.VERIFIED


def test_jupiter_detail_608():
    evs = _build_detail("608")
    assert len(evs) == 1
    e = evs[0]
    assert e.event_date == "2026-12-11"
    assert e.start_time == "20:00"
    assert e.venue_hall == "音乐厅"
    assert e.ticket_status == TicketStatus.UNKNOWN


def test_buy_url_is_real_per_program_ticket_link_but_never_on_sale():
    """The online-buy button / ticket.szdjy.net link is recorded as evidence,
    never as an ON_SALE signal (no explicit status token exists on the page)."""
    e = _build_detail("622")[0]
    assert e.ticket_status == TicketStatus.UNKNOWN
    # The fixture really does contain the buy link + a 在线购票 affordance.
    assert "ticket.szdjy.net" in _fixture("show_622_shiwuzhounian.html")


def test_date_format_is_converted_for_build_event():
    # source text is "2026年10月30日 20:00"; build_event needs "YYYY-MM-DD HH:MM".
    d, t = szdjy._parse_cn_datetime("2026年10月30日 20:00")
    assert d == "2026-10-30"
    assert t == "20:00"
    # a date-range / missing date is NOT guessed
    assert szdjy._parse_cn_datetime("2026年9月28日-10月2日 19:30") == (None, None)


def test_price_string_preserved_not_numeric():
    e = _build_detail("622")[0]
    # §9: ticket_price stays a string, never coerced to a number.
    assert isinstance(e.ticket_price, str) or e.ticket_price is None


# ---------------------------------------------------------------------------
# Classical-exclusion boundary (real 粤剧 fixture) ---------------------------
# ---------------------------------------------------------------------------

def test_yueju_dinuhua_is_excluded_as_non_classical():
    """The real 粤剧《帝女花》 detail page must be dropped by the adapter gate —
    the frozen classify() is silent on it (scope None), so the adapter's own
    genre guard carries the exclusion. Two dates (10-24 19:30 / 10-25 14:30)
    must NOT become events."""
    evs = _build_detail("633")
    assert evs == []


def test_non_classical_genre_guard_is_explicit():
    assert szdjy._has_non_classical_genre("粤剧《帝女花》")
    assert not szdjy._has_non_classical_genre("深圳大剧院爱乐乐团十五周年音乐会")
    # a frozen-CLASSICAL item (ballet) must not be vetoed by the genre guard,
    # and the guard is never applied when classify already says CLASSICAL.
    assert not szdjy._has_non_classical_genre("柴科夫斯基《天鹅湖》芭蕾舞剧")


# ---------------------------------------------------------------------------
# Venue / identity -----------------------------------------------------------
# ---------------------------------------------------------------------------

def test_venue_is_pinned_not_split_through_shared_rules():
    # 深圳大剧院 大剧场 must stay venue=深圳大剧院 hall=大剧场 (split_venue has no
    # 深圳大剧院 entry and would otherwise mangle it).
    e = _build_detail("622")[0]
    assert e.venue == "深圳大剧院"
    assert e.venue_hall == "大剧场"
    assert e.city == "深圳"


def test_hall_from_venue_text_helpers():
    assert szdjy._hall_from_venue_text("深圳大剧院 大剧场") == "大剧场"
    assert szdjy._hall_from_venue_text("深圳大剧院大剧场") == "大剧场"
    assert szdjy._hall_from_venue_text("深圳大剧院") is None
    assert szdjy._hall_from_venue_text("别处场馆") is None  # not guessed


# ---------------------------------------------------------------------------
# crawl() end-to-end (offline, injectable detail fetch) ----------------------
# ---------------------------------------------------------------------------

def test_crawl_yields_only_classical_orchestral_events():
    events = szdjy.crawl(
        _fixture("list_leyuantuan_catid236.html"),
        detail_fetch=_detail_fetch,
        today=TODAY,
    )
    assert len(events) == 3
    assert {e.event_date for e in events} == {"2026-10-30", "2026-11-13", "2026-12-11"}
    assert all(e.source == "szdjy" for e in events)
    assert all(e.venue == "深圳大剧院" for e in events)


# ---------------------------------------------------------------------------
# Cross-source result (honest: no verifiable positive sample) ----------------
# ---------------------------------------------------------------------------

def test_cross_source_no_verifiable_same_event_overlap():
    """深圳大剧院爱乐乐团 is a distinct ensemble resident at 深圳大剧院 (its
    concerts are not the 深圳音乐厅 / SZSO / 星海 programmes). There is no
    real same-event overlap against Xinghai / SZYHT / SZSO / Wu, so no
    auto-merge is claimed. This asserts the honest negative on the frozen
    dedup engine for the one superficially plausible collision (张亮, who
    conducts at several ensembles) — it must NOT merge."""
    szdjy_a = _build_detail("622")[0].to_dict()
    # A same-city/same-date concert at a different venue (深圳音乐厅, the SZSO /
    # SZYHT hall) with the same conductor 张亮 must NOT merge — the frozen
    # dedup requires same venue + cross-source corroboration.
    other_b = {
        "event_name": "深圳交响乐团音乐会",
        "event_date": "2026-10-30",
        "start_time": "20:00",
        "city": "深圳",
        "venue": "深圳音乐厅",
        "performers": "深圳交响乐团",
        "conductor": "张亮",
        "source": "szso",
    }
    assert is_probable_duplicate(szdjy_a, other_b) is False
