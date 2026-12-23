"""深圳交响乐团 (sso.org.cn) SZSO adapter tests.

Fixture-driven, no network. The fixtures under fixtures/szso/ are real HTTP
responses captured live from http://www.sso.org.cn on 2026-09-22:

  list305.html                 pid=305 archive page 1 (47 rows incl. metadata)
  list_p2.html                 pid=305 archive page 2
  detail_rakhlin.html          拉赫林的疯狂一日 (multi-session 11:00/16:00/20:30,
                                 programme split per session) — 2027-01-09
  detail_xinshijie_memory.html 新世界的“记忆” — 2026-10-16 (时间：/地点： table)
  detail_turandot.html         《图兰朵》——首演100周年纪念音乐会 — 2026-09-17
  detail_bruckner.html         布鲁克纳的苍穹 — 2026-09-04
  detail_guangming_shengyin.html  光明之声·四海同辉 — 2026-09-23 (光明文化艺术中心)
  detail_silu_xinzhang.html    丝路新章 — 2026-09-11 (龙岗国际艺术中心, ticket card)
  detail_xinxing_xiezouqu.html 新星·协奏曲之夜 — 2026-09-15 (节目单 header)
  detail_chive_tango.html      炽夜探戈 — 2026-09-06 (深圳音乐厅五楼小剧场; pop/Tango)
  detail_continue_love.html    继续宠爱·二十三年 — 2026-10-27 (万象天地剧场;
                                 张国荣纪念专场, non-classical; year from prose)
  detail_hammerlin_ravel.html  林大叶×哈默林｜拉威尔两首钢琴协奏曲与柏辽兹幻想曲 —
                                 2025/9/26 slash date, PAST; headerless Ravel/Berlioz
                                 program (no 曲目 header) that must be preserved
  detail_shanhaiwan.html       交响乐《山海湾》深圳万象天地剧场 — the show title itself
                                 contains the venue; real venue is the 地址 card; yearless
                                 date 3月10日 (no confirmable year -> NEEDS_CHECK)
  detail_tangxie_donjuan.html  纪念莫扎特诞辰270周年…歌剧《唐璜》 — only "深圳音乐厅
                                 购票小程序" buy-button page; 购票小程序 must NOT become hall
  detail_shanhai_heming.html   山海和鸣 (ART Dating 乐荟, 深圳美术馆) — spaced date
                                 2026年10月1日 (future) + 活动地点 label -> 深圳美术馆一层大堂
  detail_xixiang_huitang.html  西乡会堂·新春雅韵·山海和鸣 — spaced "地 点：" label;
                                 2026-02-02 PAST; venue 深圳西乡会堂

The cross-source dedup test at the bottom mirrors the methodology of
tests/test_dedup_cross_source_v14.py: it feeds Event dicts through the FROZEN
is_probable_duplicate engine. The Rakhlin positive uses the REAL SZYHT fixture
(show_100001026229427) end-to-end; the 新世界 positive mirrors the SZYHT-side
event at the shared concrete slot (no SZYHT 新世界 fixture exists).
"""
import os
from datetime import date

import pytest

from chordins_core.models.event import DataStatus, MusicScope, TicketStatus
from chordins_core.pipeline.dedup import is_probable_duplicate
from chordins_core.sources import szso

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "szso")
SZYHT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "szyyt")
REFERENCE_DATE = date(2026, 9, 22)   # fixture capture / "today" for filtering


def _read(dir_, name):
    with open(os.path.join(dir_, name), encoding="utf-8") as handle:
        return handle.read()


def _detail(name):
    return szso.parse_detail(_read(FIXTURE_DIR, name))


def _events(name, today=REFERENCE_DATE):
    return szso.build_events_from_detail(_read(FIXTURE_DIR, name), today=today)


def _events_from_html(html, today=REFERENCE_DATE):
    return szso.build_events_from_detail(html, today=today)


# --- Discovery ----------------------------------------------------------------

def test_discovery_status_is_partial():
    assert szso.DISCOVERY_STATUS is not None
    assert "PARTIAL" in szso.DISCOVERY_STATUS


def test_list_page_extracts_concert_rows():
    rows = szso.parse_list_page(_read(FIXTURE_DIR, "list305.html"))
    assert rows
    # Real concert rows are present.
    titles = {r.title for r in rows}
    assert any("拉赫林" in t or "新星" in t for t in titles)
    # Every row carries a well-formed detail URL.
    for r in rows:
        assert r.id
        assert "/infodetail.action?id=" in r.source_url


def test_list_page_flags_metadata_rows():
    rows = szso.parse_list_page(_read(FIXTURE_DIR, "list305.html"))
    meta = [r for r in rows if r.is_metadata]
    nonmeta = [r for r in rows if not r.is_metadata]
    # 购票指南 and the 2026-2027音乐季 season-overview are metadata.
    assert any("购票指南" in r.title for r in meta)
    assert any("2026-2027音乐季" in r.title for r in meta)
    # Real concerts are not metadata.
    assert any("新星" in r.title for r in nonmeta)


def test_discover_skips_metadata_offline():
    fetch = {f"{szso.BASE_URL}{szso.LIST_PATH.format(page=1)}": _read(FIXTURE_DIR, "list305.html"),
             f"{szso.BASE_URL}{szso.LIST_PATH.format(page=2)}": _read(FIXTURE_DIR, "list_p2.html")}
    items = szso.discover(fetch=lambda url: fetch[url], max_pages=2)
    assert items
    assert not any("购票指南" in i.title for i in items)


# --- Detail template parsing ---------------------------------------------------

class TestVenueIdentity:
    def test_canonical_venue_is_pinned(self):
        c = _detail("detail_rakhlin.html")
        assert c.venue_text == "深圳音乐厅"
        assert szso._split_venue_text(c.venue_text) == ("深圳音乐厅", None)

    def test_venue_with_hall_keeps_hall(self):
        c = _detail("detail_xinshijie_memory.html")
        assert szso._split_venue_text(c.venue_text) == ("深圳音乐厅", "二楼演奏大厅")

    def test_small_hall_kept(self):
        c = _detail("detail_chive_tango.html")
        assert szso._split_venue_text(c.venue_text) == ("深圳音乐厅", "五楼小剧场")

    def test_english_transliteration_is_trimmed(self):
        c = _detail("detail_turandot.html")
        assert c.venue_text == "深圳音乐厅"   # "Shenzhen Concert Hall" dropped

    def test_non_canonical_venue_preserved(self):
        assert szso._split_venue_text(_detail("detail_guangming_shengyin.html").venue_text) \
            == ("光明文化艺术中心·大剧场", None)
        assert szso._split_venue_text(_detail("detail_silu_xinzhang.html").venue_text) \
            == ("龙岗国际艺术中心·歌剧厅", None)
        assert szso._split_venue_text(_detail("detail_continue_love.html").venue_text) \
            == ("深圳万象天地剧场", None)

    def test_venue_space_artifact_collapsed(self):
        c = _detail("detail_xinxing_xiezouqu.html")
        assert c.venue_text == "深圳万象天地剧场"


class TestCast:
    def test_conductor_and_soloist(self):
        c = _detail("detail_xinshijie_memory.html")
        assert c.conductor == "彼得·费拉内茨"
        assert c.soloists == "克劳迪娅·杨"

    def test_conductor_space_separated(self):
        c = _detail("detail_turandot.html")
        assert c.conductor == "约翰内斯·怀德纳"

    def test_guangming_cast(self):
        c = _detail("detail_guangming_shengyin.html")
        assert c.conductor == "金野"
        assert c.soloists == "黎雨荷"


class TestDateResolution:
    def test_dotted_date(self):
        c = _detail("detail_rakhlin.html")
        assert c.date == "2027-01-09"

    def test_chinese_date(self):
        c = _detail("detail_xinshijie_memory.html")
        assert c.date == "2026-10-16"

    def test_year_from_prose(self):
        # 演出时间 card says 10月27日 with no year; prose confirms 2026年10月27日.
        c = _detail("detail_continue_love.html")
        assert c.date == "2026-10-27"

    def test_year_never_guessed(self):
        # A year-less date with no confirmable year resolves to None (NEEDS_CHECK,
        # never an invented slot).
        html = ('<div class="labt"><h2>X</h2></div><div class="box"><p>演出时间</p>'
                '<p>9月15日（周二）20:00</p></div><div class="page_foot"></div>')
        c = szso.parse_detail(html)
        assert c.date is None
        assert c.times == ["20:00"]


class TestProgramme:
    def test_program_preserved_never_none(self):
        for name in ("rakhlin", "xinshijie_memory", "turandot", "bruckner",
                     "guangming_shengyin", "silu_xinzhang", "xinxing_xiezouqu",
                     "chive_tango", "continue_love"):
            c = _detail(f"detail_{name}.html")
            assert c.program, f"{name} must carry a programme (never None)"
            assert not c.program.startswith("丝路新章") or name != "silu_xinzhang"

    def test_rakhlin_splits_program_per_session(self):
        c = _detail("detail_rakhlin.html")
        assert c.times == ["11:00", "16:00", "20:30"]
        by_time = {s.start_time: s.program for s in c.sessions}
        assert "巴赫" in by_time["11:00"]          # session I: Bach…Beethoven
        assert "普罗科菲耶夫" in by_time["16:00"]   # session II: Prokofiev…Brahms
        assert "贝尔格" in by_time["20:30"]         # session III: Berg…Shostakovich
        # The three sessions do NOT share a single programme.
        assert by_time["11:00"] != by_time["16:00"] != by_time["20:30"]


class TestPriceTicket:
    def test_price_extracted_not_dates(self):
        assert _detail("detail_continue_love.html").ticket_price == "120/180/280"
        assert _detail("detail_chive_tango.html").ticket_price == "118元/88元"
        assert _detail("detail_silu_xinzhang.html").ticket_price == "980/780/580/480/380/180/50"
        # Date-only pages carry no price.
        assert _detail("detail_bruckner.html").ticket_price is None

    def test_ticket_defaults_unknown_even_with_onsale_hints(self):
        # 丝路新章 carries "正式开票！" / "扫码购票" hints; 继续宠爱 a QR — neither is
        # a stated status, so ticket_status must stay UNKNOWN.
        assert _detail("detail_silu_xinzhang.html").ticket_status == TicketStatus.UNKNOWN
        assert _detail("detail_continue_love.html").ticket_status == TicketStatus.UNKNOWN
        assert _detail("detail_rakhlin.html").ticket_status == TicketStatus.UNKNOWN


# --- Multi-session build ------------------------------------------------------

class TestMultiSessionBuild:
    def test_rakhlin_splits_into_three_events(self):
        events = _events("detail_rakhlin.html")
        assert len(events) == 3
        times = sorted(e.start_time for e in events)
        assert times == ["11:00", "16:00", "20:30"]
        for e in events:
            assert e.event_date == "2027-01-09"
            assert e.venue == "深圳音乐厅"
            assert e.music_scope == MusicScope.CLASSICAL
            assert e.program is not None      # individual session programme kept
        # Each session gets a distinct fingerprint (F-ids, distinct time).
        ids = {e.event_id for e in events}
        assert len(ids) == 3


class TestVenueDistributionInEvents:
    def test_venue_pinned_on_events(self):
        for name, venue in (("detail_rakhlin", "深圳音乐厅"),
                            ("detail_xinshijie_memory", "深圳音乐厅"),
                            ("detail_guangming_shengyin", "光明文化艺术中心·大剧场"),
                            ("detail_continue_love", "深圳万象天地剧场")):
            events = _events(f"{name}.html")
            assert events, name
            for e in events:
                assert e.venue == venue
                assert e.city == "深圳"

    def test_hall_on_event(self):
        e = _events("detail_xinshijie_memory.html")[0]
        assert e.venue == "深圳音乐厅"
        assert e.venue_hall == "二楼演奏大厅"


class TestPastFiltering:
    def test_past_concerts_filtered_out(self):
        today = REFERENCE_DATE
        assert szso.build_events_from_detail(
            _read(FIXTURE_DIR, "detail_bruckner.html"), today=today) == []   # 2026-09-04
        assert szso.build_events_from_detail(
            _read(FIXTURE_DIR, "detail_chive_tango.html"), today=today) == []  # 2026-09-06

    def test_upcoming_kept(self):
        assert _events("detail_rakhlin.html")
        assert _events("detail_xinshijie_memory.html")
        assert _events("detail_continue_love.html")


class TestClassificationHonesty:
    def test_rakhlin_classical(self):
        for e in _events("detail_rakhlin.html"):
            assert e.music_scope == MusicScope.CLASSICAL

    def test_zhangguo_rong_memorial_not_forced_classical(self):
        # continue_love reworks pop (surreal) classics; the adapter must not
        # overclaim CLASSICAL by tagging every SZSO page so.
        e = _events("detail_continue_love.html")[0]
        assert e.music_scope != MusicScope.CLASSICAL

    def test_event_identity_is_concrete_fid(self):
        e = _events("detail_rakhlin.html")[0]
        # date, venue, time, city, name all concrete -> a stable F-id.
        from chordins_core.pipeline.dedup import make_event_id
        expected = make_event_id(e.city or "", e.event_date or "", e.start_time or "",
                                 e.venue or "", e.event_name or "",
                                 source=e.source, source_url=e.source_url or "")
        assert e.event_id == expected
        assert e.data_status == DataStatus.VERIFIED


# --- Cross-source dedup (FROZEN engine; same method as test_dedup_cross_source) --

def _mirror_szyht(city, event_date, start_time, venue, name, performers, program=""):
    """Mirror what the SZYHT adapter emits for a concert, as a dict for the
    frozen is_probable_duplicate — the same approach as the existing cross-source
    test file (no SZYHT fixture exists for 新世界)."""
    from chordins_core.models.raw_candidate import RawCandidate
    from chordins_core.pipeline.build_event import build_event
    cand = RawCandidate(
        source="szyyt", source_url="https://www.szyyt.com/performance/show_test.html",
        raw_title=name, raw_date_text=f"{event_date} {start_time}",
        raw_venue_text=venue, raw_performer_text=performers,
        raw_program_text=program, raw_price_text="", raw_ticket_status="",
        raw_page_content="",
    )
    result = build_event(cand, city=city, year_hint=int(event_date[:4])).to_dict()
    # SZYHT pins the canonical venue at its Adapter layer (深圳音乐厅 never passes
    # through split_venue) — mirror that here.
    result["venue"] = "深圳音乐厅"
    result["venue_hall"] = None if venue == "深圳音乐厅" else (
        venue[len("深圳音乐厅"):] if venue.startswith("深圳音乐厅") else None)
    return result


def test_rakhlin_session_maps_to_szyht_fixture():
    """SZSO 拉赫林的疯狂一日 11:00 merges with the REAL SZYHT 拉赫林的疯狂一日I
    (11:00 @ 深圳音乐厅) — the recon-verified positive, end to end."""
    from chordins_core.sources import szyyt
    szy = szyyt.build_event(szyyt.parse_detail(
        _read(SZYHT_DIR, "show_100001026229427.html"),
        "https://www.szyyt.com/performance/show_100001026229427.html"))
    session_i = [e for e in _events("detail_rakhlin.html") if e.start_time == "11:00"][0]
    assert (session_i.event_date, session_i.start_time, session_i.venue) \
        == (szy.event_date, szy.start_time, szy.venue)
    assert is_probable_duplicate(session_i.to_dict(), szy.to_dict())


def test_rakhlin_other_sessions_do_not_cross_merge():
    """16:00 and 20:30 are distinct session slots — neither merges with SZYHT I."""
    from chordins_core.sources import szyyt
    szy = szyyt.build_event(szyyt.parse_detail(
        _read(SZYHT_DIR, "show_100001026229427.html"),
        "https://www.szyyt.com/performance/show_100001026229427.html"))
    for e in _events("detail_rakhlin.html"):
        if e.start_time != "11:00":
            assert not is_probable_duplicate(e.to_dict(), szy.to_dict())


def test_xinshijie_szso_x_szyht_positive():
    """SZSO 新世界的“记忆” (2026-10-16 20:00, 深圳音乐厅) merges with a SZYHT-side
    row at the same concrete slot — the spec's positive.

    Both sides are the 深圳交响乐团's own concert, so performers corroborate via
    the shared resident ensemble. The slightly-fuzzy title (新世界的“记忆” vs
    新世界的记忆, sim ~0.86 ≥ 0.8) then merges once city/date/time/venue line up.
    """
    szso_ev = _events("detail_xinshijie_memory.html")[0]
    szy_mirror = _mirror_szyht(
        "深圳", "2026-10-16", "20:00", "深圳音乐厅",
        "新世界的记忆", "深圳交响乐团", program="",
    )
    assert szso_ev.venue == "深圳音乐厅"
    assert is_probable_duplicate(szso_ev.to_dict(), szy_mirror)


def test_xinshijie_full_cast_performers_conflict_is_documented_limitation():
    """A SZYHT-side page that emits the FULL cast line as `performers` (as SZYHT
    does — e.g. "深圳交响乐团；指挥：彼得·费拉内茨；钢琴：克劳迪娅·杨") reads as a
    performers CONFLICT against SZSO's ensemble-only field (sim < 0.4) in the
    FROZEN engine. This is a known limitation, not a test bug — we assert and
    document the ACTUAL behavior rather than manufacture a merge."""
    szso_ev = _events("detail_xinshijie_memory.html")[0]
    szy_full_cast = _mirror_szyht(
        "深圳", "2026-10-16", "20:00", "深圳音乐厅",
        "新世界的记忆", "深圳交响乐团；指挥：彼得·费拉内茨；钢琴：克劳迪娅·杨",
        program="",
    )
    # Same slot + strong fuzzy title, but the performers strings diverge enough
    # for the frozen engine to treat them as a conflict -> not merged. Honest.
    assert is_probable_duplicate(szso_ev.to_dict(), szy_full_cast) is False


def test_negative_different_shows_wrong_slot():
    """SZSO 新世界 (2026-10-16 20:00) does not merge with SZSO Rakhlin — genuinely
    different shows/slots."""
    xinshijie = _events("detail_xinshijie_memory.html")[0]
    rakhlin_11 = [e for e in _events("detail_rakhlin.html") if e.start_time == "11:00"][0]
    assert not is_probable_duplicate(xinshijie.to_dict(), rakhlin_11.to_dict())


def test_negative_venue_mismatch():
    """SZSO 新世界 (深圳音乐厅) does not merge with 光明之声 (光明文化艺术中心) — different
    venue, different slot."""
    xinshijie = _events("detail_xinshijie_memory.html")[0]
    guangming = _events("detail_guangming_shengyin.html")[0]
    assert xinshijie.venue != guangming.venue
    assert not is_probable_duplicate(xinshijie.to_dict(), guangming.to_dict())


# --- V1.4-B3-S2 Follow-up: date / venue / program parser regression (P0/P1) ---

class TestFollowUpDateParsing:
    """Parser must read spaced Chinese, slash, and ISO dates; past events must be
    past-filtered (not leak into upcoming); future events stay upcoming; unchanged
    original formats do not regress."""

    def test_slash_date_parsed(self):
        # 2025/9/26 (Hämmerlin) — slash date the old regex could not read.
        c = _detail("detail_hammerlin_ravel.html")
        assert c.date == "2025-09-26"

    def test_spaced_chinese_date_parsed(self):
        # 2026年10月1日 (山海和鸣) with a space inside / around — still one date.
        c = _detail("detail_shanhai_heming.html")
        assert c.date == "2026-10-01"

    def test_spaced_label_date_parsed(self):
        # 2026年2月2日 (西乡会堂, spaced 地 点： label) — correct date.
        c = _detail("detail_xixiang_huitang.html")
        assert c.date == "2026-02-02"

    def test_iso_dash_date_supported(self):
        html = ('<div class="labt"><h2>X</h2></div><div class="box"><p>演出时间</p>'
                '<p>2026-10-16 20:00</p></div><div class="page_foot"></div>')
        assert szso.parse_detail(html).date == "2026-10-16"

    def test_spaced_nian_yue_ri_unit_support(self):
        html = ('<div class="labt"><h2>X</h2></div><div class="box"><p>演出时间</p>'
                '<p>2024 年 11 月 15 日 20:00</p></div><div class="page_foot"></div>')
        c = szso.parse_detail(html)
        assert c.date == "2024-11-15"

    def test_season_range_not_a_date(self):
        # "2024-2025音乐季" must never be read as a concert date (no false year).
        assert szso.resolve_date(["2024-2025音乐季"], "") == (None, [])
        assert szso.resolve_date(["2026-2027音乐季"], "") == (None, [])

    def test_past_event_not_upcoming(self):
        # Hämmerlin (2025-09-26) and 西乡会堂 (2026-02-02) are both before today.
        assert _events("detail_hammerlin_ravel.html") == []
        assert _events("detail_xixiang_huitang.html") == []

    def test_future_event_stays_upcoming(self):
        # 山海和鸣 (2026-10-01) is after today -> one upcoming event, honest date.
        evs = _events("detail_shanhai_heming.html")
        assert len(evs) == 1
        assert evs[0].event_date == "2026-10-01"
        assert evs[0].data_status == DataStatus.VERIFIED

    def test_undatable_event_routes_to_needs_check_not_future(self):
        # A year-less date whose weekday matches NO year in the window (no unique
        # past decision possible) stays NEEDS_CHECK with event_date=None — never
        # dropped, never assigned a fake 'upcoming' slot.
        html = ('<div class="labt"><h2>X</h2></div><div class="box"><p>演出时间</p>'
                '<p>9月15日（周六）20:00</p></div><div class="page_foot"></div>')
        # 9月15日（周六=5）matches no year in [2024, 2028] (all are 6/0/1/2/4) ->
        # evidence insufficient -> KEPT as NEEDS_CHECK, not dropped.
        c = szso.parse_detail(html, today=REFERENCE_DATE)
        assert c.date is None
        assert c.is_known_past is False
        evs = _events_from_html(html)
        assert evs
        assert all(e.event_date is None for e in evs)
        assert all(e.data_status == DataStatus.NEEDS_CHECK for e in evs)

    def test_yearless_weekday_uniquely_past_is_dropped(self):
        # 山海湾's 3月10日（二） uniquely matches the already-past year 2026
        # (2026-03-10 is a Tuesday, before REFERENCE_DATE=2026-09-22) -> the
        # known-past historical show is dropped (leak prevention), not leaked as
        # a date=None NEEDS_CHECK row.
        c = _detail("detail_shanhaiwan.html")
        assert c.date is None            # we never guess/assign the year
        assert c.is_known_past is True   # weekday uniquely -> past year
        assert _events("detail_shanhaiwan.html") == []

    def test_yearless_not_uniquely_determined_kept_needs_check(self):
        # A weekday that does NOT uniquely resolve (here: valid date 9月15日 with
        # a weekday that matches no year in the window, i.e. evidence insufficient)
        # -> the event is KEPT as NEEDS_CHECK, never guessed / never dropped.
        html = ('<div class="labt"><h2>X</h2></div><div class="box"><p>演出时间</p>'
                '<p>9月15日（周四）20:00</p></div><div class="page_foot"></div>')
        # 9月15日（周四=3): in [2024,2028] weekdays are 6/0/1/2/4 — never 3 -> no
        # unique past decision -> kept.
        c = szso.parse_detail(html, today=REFERENCE_DATE)
        assert c.date is None
        assert c.is_known_past is False
        evs = _events_from_html(html)
        assert len(evs) == 1
        assert all(e.event_date is None for e in evs)
        assert all(e.data_status == DataStatus.NEEDS_CHECK for e in evs)

    def test_yearless_weekday_invalid_date_kept_needs_check(self):
        # An invalid calendar date (2月30日) yields no candidate year -> cannot
        # decide -> kept as NEEDS_CHECK, not dropped.
        html = ('<div class="labt"><h2>X</h2></div><div class="box"><p>演出时间</p>'
                '<p>2月30日（一）20:00</p></div><div class="page_foot"></div>')
        c = szso.parse_detail(html, today=REFERENCE_DATE)
        assert c.date is None
        assert c.is_known_past is False

    def test_yearless_weekday_future_kept_not_dropped(self):
        # Seen from an earlier "today", a weekday-uniquely matching year is still
        # FUTURE -> kept (not dropped); event_date stays None.
        html = ('<div class="labt"><h2>X</h2></div><div class="box"><p>演出时间</p>'
                '<p>3月10日（二）20:00</p></div><div class="page_foot"></div>')
        # If today were 2026-01-01, 2026-03-10 would still be future -> keep.
        c = szso.parse_detail(html, today=date(2026, 1, 1))
        assert c.date is None
        assert c.is_known_past is False
        assert len(_events_from_html(html, today=date(2026, 1, 1))) == 1

    def test_yearless_kept_event_preserves_parsed_start_time(self):
        # 建议 B: when the full date is unresolvable (kept NEEDS_CHECK), a real
        # parsed start_time (20:00) must be preserved on the event, not dropped
        # because event_date is None. event_date stays None — no year guessed.
        html = ('<div class="labt"><h2>X</h2></div><div class="box"><p>演出时间</p>'
                '<p>9月15日（周六）20:00</p></div><div class="page_foot"></div>')
        c = szso.parse_detail(html, today=REFERENCE_DATE)
        assert c.date is None
        assert c.times == ["20:00"]
        evs = _events_from_html(html)
        assert len(evs) == 1
        assert evs[0].event_date is None
        assert evs[0].start_time == "20:00"   # time preserved despite date=None


class TestFollowUpVenueParsing:
    def test_title_holding_venue_no_longer_garbage(self):
        # 山海湾: the show title itself contains the venue; the real venue is the
        # 地址 card. It must not become a garbage string with 作者/浏览 meta.
        c = _detail("detail_shanhaiwan.html")
        assert c.venue_text == "深圳万象天地剧场"
        assert "作者" not in c.venue_text

    def test_garbage_venue_becomes_full_venue(self):
        # Venue parsing is independent of the 建议 A past-drop: assert the parsed
        # concert (not the built events, since 山海湾 is a known-past show that is
        # now dropped) still resolves the real venue from the 地址 card.
        c = _detail("detail_shanhaiwan.html")
        venue, hall = szso._split_venue_text(c.venue_text)
        assert venue == "深圳万象天地剧场"

    def test_buy_program_not_a_hall(self):
        # 唐璜: only "深圳音乐厅购票小程序" buy-button page. 购票小程序 must never
        # become the hall.
        c = _detail("detail_tangxie_donjuan.html")
        assert c.venue_text == "深圳音乐厅"
        venue, hall = szso._split_venue_text(c.venue_text)
        assert venue == "深圳音乐厅"
        assert hall is None
        assert "购票" not in (hall or "")

    def test_spaced_label_venue(self):
        # 西乡会堂: "地 点：深圳西乡会堂" — spaced label, no 地点： prefix leak.
        c = _detail("detail_xixiang_huitang.html")
        assert c.venue_text == "深圳西乡会堂"

    def test_huding_museum_venue(self):
        # 山海和鸣: 活动地点 -> 深圳美术馆 (preserved, non-canonical).
        c = _detail("detail_shanhai_heming.html")
        assert c.venue_text == "深圳美术馆一层大堂"
        assert szso._split_venue_text(c.venue_text) == ("深圳美术馆一层大堂", None)


class TestFollowUpProgramParsing:
    def test_headerless_work_lines_preserved(self):
        # Hämmerlin has no 曲目/演出曲目 header yet carries real Ravel/Berlioz
        # works written as "作曲者 : 作品名". These must be preserved, not None.
        c = _detail("detail_hammerlin_ravel.html")
        assert c.program
        assert "拉威尔" in c.program
        assert "G 大调" in c.program and "D 大调" in c.program  # both Ravel concertos
        assert "柏辽兹" in c.program
        assert "幻想交响曲" in c.program

    def test_work_lines_not_swallowed_by_cast(self):
        # 指挥：林大叶 / 钢琴：哈默林 are cast, not programme work-lines.
        p = _detail("detail_hammerlin_ravel.html").program
        assert "指挥" not in (p or "").split("\n")[0]
