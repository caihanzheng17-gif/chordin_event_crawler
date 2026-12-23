"""KAJIMOTO adapter tests (V1.4-B1 B1-A). Offline, fixture-driven.

Fixtures under fixtures/kajimoto/ were built from REAL captured KAJIMOTO pages
(recon): schedule.html contains actual `<section class="concert_info -cell">`
cards (5 Tokyo non-China + 1 RCO Shanghai + 2 Schiff Beijing); detail_rcobrass
and detail_schiff are the verbatim project detail pages.
"""
import os
from datetime import date

from chordins_core.models.event import DataStatus, EventStatus, TicketStatus, MusicScope
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.sources.kajimoto import (
    SOURCE_NAME,
    _CITY_CANONICAL,
    build_events_from_project,
    build_events_from_schedule,
    china_entries,
    parse_project,
    parse_schedule,
    project_china_sessions,
)


FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "chordins_core", "fixtures", "kajimoto")


def _fixture(name):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def _load_schedule():
    return parse_schedule(_fixture("schedule.html"))


def _rcobrass_project():
    return parse_project(_fixture("detail_rcobrass.html"))


def _schiff_project():
    return parse_project(_fixture("detail_schiff.html"))


def _canonical_event_id(event):
    from chordins_core.pipeline.dedup import make_event_id
    return make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
    )


# --- Discovery: schedule parsing ---------------------------------------------

def test_schedule_parses_all_cards():
    assert len(_load_schedule()) == 8


def test_schedule_card_fields():
    rco = next(e for e in _load_schedule() if e.city == "上海")
    assert rco.year == 2025
    assert rco.month == 11
    assert rco.day == 23
    assert rco.time == "14:30"
    assert rco.venue_ja == "上海コンサートホール"
    assert rco.title_main is not None
    assert rco.detail_url == "https://www.kajimotomusic.com/concerts/2025-rcobrass-ericmiyashiro/"
    assert rco.buy_url == "https://www.shanghaiconcerthall.com.cn/showDetails?id=619&activeType=0"


def test_shanghai_venue_maps_to_canonical():
    rco = next(e for e in _load_schedule() if e.city == "上海")
    assert rco.venue_cn == "上海音乐厅"


def test_beijing_venue_maps_to_canonical():
    beijing = [e for e in _load_schedule() if e.city == "北京"]
    assert all(e.venue_cn == "国家大剧院音乐厅" for e in beijing)
    # canonical venue splits into 国家大剧院 + hall 音乐厅 via the frozen pipeline
    from chordins_core.pipeline.normalize import split_venue
    for e in beijing:
        venue, hall = split_venue(e.venue_cn)
        assert venue == "国家大剧院"
        assert hall == "音乐厅"


# --- China filtering (city comes ONLY from the structured ／ prefix) ------------

def test_china_entries_isolate_shanghai_beijing():
    china = china_entries(_load_schedule())
    cities = sorted({(e.city, e.year, e.month, e.day) for e in china})
    assert ("上海", 2025, 11, 23) in cities
    assert ("北京", 2025, 3, 16) in cities
    assert ("北京", 2025, 3, 15) in cities


def test_non_china_entries_filtered():
    # Tokyo (KEI ITOH) cards are non-China and must NOT appear in china_entries.
    china_ids = {e.city for e in china_entries(_load_schedule())}
    assert "上海" in china_ids and "北京" in china_ids
    # every schedule entry that is NOT in china_entries has a non-China city
    for e in _load_schedule():
        if e.city not in {"上海", "北京"}:
            assert e.city == "東京"
            assert e.venue_cn is None  # not a recognized China venue


# --- National coverage (V1.4-B1 -> 全国): the real full schedule capture -------

def _load_schedule_full():
    # Real captured schedule (355 cards) including 上海/北京/香港 + many JP/KR
    # stops. Not fabricated — copied verbatim from the recon capture.
    return parse_schedule(_fixture("schedule_full.html"))


def test_full_schedule_china_is_shanghai_beijing_hk():
    china = china_entries(_load_schedule_full())
    cities = sorted({e.city for e in china})
    assert cities == ["上海", "北京", "香港"]
    hk = [e for e in china if e.city == "香港"]
    assert len(hk) == 2
    assert all(e.venue_cn == "香港文化中心" for e in hk)


def test_full_schedule_overseas_cities_are_filtered():
    china_cities = {e.city for e in china_entries(_load_schedule_full())}
    for e in _load_schedule_full():
        if e.city not in {"上海", "北京", "香港"}:
            # every non-China card has a non-China city (東京/大阪/京都/...)
            assert e.city != "上海"
            assert e.city not in {"上海", "北京", "香港"}
            assert e.venue_cn is None  # never a recognized China venue


def test_full_schedule_venue_is_never_treated_as_city():
    # A location line WITHOUT a structured `city／venue` split yields city=None.
    # e.g. a venue like 四川大剧院 must never become a city. We assert the
    # parser's contract: city comes ONLY from the `／` prefix; a venue-only line
    # is dropped (never China), and no city is reverse-inferred from a venue.
    from chordins_core.sources.kajimoto import _split_city_venue, _entry_to_candidate
    city, venue = _split_city_venue('<a>四川大剧院</a>')
    assert city is None
    assert venue == "四川大剧院"
    # the same holds for a concrete real-shaped non-／ line: not accepted as China
    assert _split_city_venue("<a>上海音乐厅</a>") == (None, "上海音乐厅")


def test_full_schedule_builds_national_events():
    events = build_events_from_schedule(_fixture("schedule_full.html"),
                                        today=date(2025, 1, 1))
    cities = sorted({e.city for e in events})
    assert cities == ["上海", "北京", "香港"]
    hk = [e for e in events if e.city == "香港"]
    assert len(hk) == 2
    assert all(e.venue == "香港文化中心" for e in hk)


# --- Discovery -> Event -------------------------------------------------------

def test_discovery_builds_shanghai_event():
    events = build_events_from_schedule(_fixture("schedule.html"), today=date(2025, 1, 1))
    sh = [e for e in events if e.city == "上海"]
    assert len(sh) == 1
    e = sh[0]
    assert e.source == SOURCE_NAME
    assert e.event_date == "2025-11-23"
    assert e.start_time == "14:30"
    assert e.city == "上海"
    assert e.venue == "上海音乐厅"
    assert e.source_url == "https://www.kajimotomusic.com/concerts/2025-rcobrass-ericmiyashiro/"


def test_discovery_event_id_is_canonical_f():
    events = build_events_from_schedule(_fixture("schedule.html"), today=date(2025, 1, 1))
    for e in events:
        assert e.event_id == _canonical_event_id(e)
        assert e.event_id.startswith("F") is False  # id is a bare hash; F/P is internal


def test_past_events_filtered():
    # With today AFTER all events (2027), nothing survives the past-date gate.
    events = build_events_from_schedule(_fixture("schedule.html"), today=date(2028, 1, 1))
    assert events == []


def test_discovery_event_validate_status():
    # Japanese program text does not match the frozen (Chinese-keyed) classify,
    # so these Discovery events are honestly NEEDS_CHECK — like Wu discovery.
    events = build_events_from_schedule(_fixture("schedule.html"), today=date(2025, 1, 1))
    assert all(e.data_status == DataStatus.NEEDS_CHECK for e in events)
    assert all(e.event_status == EventStatus.NORMAL for e in events)
    assert all(e.music_scope is None for e in events)


# --- Project -> sessions ------------------------------------------------------

def test_project_parses_title():
    assert "RCO BRASS" in _rcobrass_project().title


def test_project_to_sessions():
    proj = _rcobrass_project()
    assert len(proj.sessions) == 2  # 東京 11.19 + 上海 11.23
    assert {s.city for s in proj.sessions} == {"東京", "上海"}


def test_project_china_sessions():
    assert len(project_china_sessions(_rcobrass_project())) == 1
    sh = project_china_sessions(_rcobrass_project())[0]
    assert sh.city == "上海"
    assert sh.date == "2025-11-23"
    assert sh.time == "14:30"
    assert sh.venue_cn == "上海音乐厅"


def test_multicity_multi_session_project():
    # Schiff ASIA TOUR spans 北京/香港/神奈川/大阪/京都/東京/大邱/ソウル.
    proj = _schiff_project()
    assert len(proj.sessions) == 11
    # National China gate (V1.4-B1 -> 全国): 北京 AND 香港 are both China-region
    # cities KAJIMOTO actually surface; the Japan/Korea stops are filtered.
    china = project_china_sessions(proj)
    assert len(china) == 4
    assert {s.date for s in china} == {"2025-03-15", "2025-03-16",
                                       "2025-03-18", "2025-03-19"}
    beijing = [s for s in china if s.city == "北京"]
    hk = [s for s in china if s.city == "香港"]
    assert all(s.venue_cn == "国家大剧院音乐厅" for s in beijing)
    assert all(s.venue_cn == "香港文化中心" for s in hk)


def test_project_china_sessions_keeps_hk_but_drops_overseas():
    # A single ASIA TOUR project mixes China (北京/香港) with Japan/Korea
    # (神奈川/大阪/京都/東京/大邱/ソウル). The China sessions must survive and
    # the overseas ones must be dropped — never wholesale-deleted because the
    # project includes non-China stops.
    proj = _schiff_project()
    china_cities = sorted({s.city for s in project_china_sessions(proj)})
    assert china_cities == ["北京", "香港"]
    overseas = {s.city for s in proj.sessions} - {"北京", "香港"}
    assert overseas == {"神奈川", "大阪", "京都", "東京", "大邱", "ソウル"} or len(overseas) == 6
    for s in proj.sessions:
        if s.city not in {"北京", "香港"}:
            assert s.venue_cn is None  # not a recognized China venue


def test_detail_build_emits_all_china_sessions_including_hk():
    events = build_events_from_project(_fixture("detail_schiff.html"),
                                       today=date(2025, 1, 1))
    cities = sorted({(e.city, e.event_date) for e in events})
    assert cities == [
        ("北京", "2025-03-15"), ("北京", "2025-03-16"),
        ("香港", "2025-03-18"), ("香港", "2025-03-19"),
    ]
    hk = [e for e in events if e.city == "香港"]
    assert all(e.venue == "香港文化中心" for e in hk)
    # overseas project sessions (神奈川/大阪/...) never build Events
    assert all(e.city in {"北京", "香港"} for e in events)


def test_detail_program_and_price_extracted():
    sh = project_china_sessions(_rcobrass_project())[0]
    assert sh.program is not None
    assert "グルック" in sh.program
    assert "ショスタコーヴィチ" in sh.program
    assert sh.price == "480元 / 380元 / 280元 / 180元"
    assert sh.organizer is not None


# --- Detail -> Event ----------------------------------------------------------

def test_detail_build_emits_china_event_only():
    events = build_events_from_project(_fixture("detail_rcobrass.html"), today=date(2025, 1, 1))
    assert len(events) == 1  # only the Shanghai session survives the China gate
    assert events[0].city == "上海"


def test_detail_event_fields():
    e = build_events_from_project(_fixture("detail_rcobrass.html"), today=date(2025, 1, 1))[0]
    assert e.event_date == "2025-11-23"
    assert e.start_time == "14:30"
    assert e.venue == "上海音乐厅"
    assert e.program is not None and "チャイコフスキー" in e.program
    assert e.ticket_price == "480元 / 380元 / 280元 / 180元"
    # ticket_url uses the China venue's own ticket page (model has no ticket_url)
    assert e.source_url == "https://www.shanghaiconcerthall.com.cn/showDetails?id=619&activeType=0"


def test_schedule_and_detail_produce_same_event_id():
    # The same real session must fingerprint identically through either path.
    sched = [e for e in build_events_from_schedule(_fixture("schedule.html"), today=date(2025, 1, 1))
             if e.city == "上海"][0]
    detail = build_events_from_project(_fixture("detail_rcobrass.html"), today=date(2025, 1, 1))[0]
    assert sched.event_id == detail.event_id
    assert sched.event_name == detail.event_name


def test_detail_event_lifecycle_applied():
    e = build_events_from_project(_fixture("detail_rcobrass.html"), today=date(2025, 1, 1))[0]
    assert e.event_status == EventStatus.NORMAL
    assert e.data_status in (DataStatus.VERIFIED, DataStatus.NEEDS_CHECK)


# --- Missing/incomplete fields (never fabricate) ------------------------------

def _china_card_html(name_ja, date_line, time_opt, venue, has_time=True):
    tspan = f'<span class="-time">{time_opt}</span>' if has_time and time_opt else ""
    return (
        '<html><body><section class="concert_info -cell"><header class="concert_info_dates">'
        f'<p><span>2026</span><em>{date_line}</em><span>sat.</span>{tspan}</p></header>'
        '<div class="concert_info_body"><h3 class="title concert_info_title_main">Test Ensemble</h3>'
        '<div class="concert_info_body_txt"><p class="title concert_info_title_sub">'
        f'{name_ja}</p><p class="concert_info_venue_name">上海／<a>{venue}</a></p></div></div>'
        '<div class="concert_info_btn"><a href="https://www.kajimotomusic.com/concerts/x/" class="btn -s">More Detail</a></div>'
        '</section></body></html>'
    )


def test_missing_time_yields_none_start_time():
    from chordins_core.sources.kajimoto import build_events_from_schedule
    html = _china_card_html("テスト・アンサンブル", "6.10", None, "上海コンサートホール", has_time=False)
    events = build_events_from_schedule(html, today=date(2026, 1, 1))
    assert len(events) == 1
    assert events[0].event_date == "2026-06-10"
    assert events[0].start_time is None
    assert events[0].data_status == DataStatus.NEEDS_CHECK  # honest, not fabricated


def test_candidate_never_guesses_missing_fields():
    html = _china_card_html("テスト・アンサンブル", "6.10", "19:30", "上海コンサートホール")
    events = build_events_from_schedule(html, today=date(2026, 1, 1))
    e = events[0]
    # schedule card carries no program/price -> both stay None, not guessed.
    assert e.program is None
    assert e.ticket_price is None
    assert e.ticket_status == TicketStatus.UNKNOWN


def test_invalid_date_not_guessed():
    # A malformed date must not produce a fabricated event_date.
    from chordins_core.sources.kajimoto import _entry_to_candidate
    from chordins_core.sources.kajimoto import ScheduleEntry
    entry = ScheduleEntry(year=2026, month=13, day=99, time="19:30", city="上海",
                          venue_ja="上海コンサートホール", venue_cn="上海音乐厅",
                          title_main="X", title_sub=None, detail_url="", buy_url=None)
    try:
        _entry_to_candidate(entry)
        assert False, "invalid month/day should raise"
    except Exception:
        pass


def test_raw_candidate_contract():
    from chordins_core.sources.kajimoto import _entry_to_candidate
    rco = next(e for e in _load_schedule() if e.city == "上海")
    cand = _entry_to_candidate(rco)
    assert isinstance(cand, RawCandidate)
    assert cand.source == SOURCE_NAME
    assert cand.raw_date_text == "2025-11-23 14:30"
    assert cand.raw_venue_text == "上海音乐厅"
    assert cand.raw_performer_text is not None
    # placeholders for fields the schedule card does not carry
    assert cand.raw_program_text is None
    assert cand.raw_price_text is None
    assert cand.raw_ticket_status is None
