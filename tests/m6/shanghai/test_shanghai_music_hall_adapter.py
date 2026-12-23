"""Adapter tests for 凯迪拉克·上海音乐厅 official API.

All parsing tests run against real captured API responses in
fixtures/music_hall/ (no network in the default pytest run):
    detail_688.json — one on-sale session, rich detail prose
    detail_689.json — the known 2026-10-03 event (国庆演出)
    detail_multi.json — synthetic two-session project
    detail_enoent.json — a 50000 "系统异常" response (no parseable project)
"""
import json
import os
from datetime import date

from chordins_core.models.event import DataStatus, MusicScope, TicketStatus
from chordins_core.sources.shanghai_music_hall import (
    SOURCE_NAME,
    CANONICAL_VENUE,
    ID_WALK_EMPTY_LIMIT,
    _epoch_to_cn_dt,
    build_events,
    detail_payload_to_candidates,
    id_walk,
    map_ticket_status,
    parse_project,
    parse_sessions,
)
from chordins_core.pipeline.dedup import make_event_id

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "music_hall")


def _load(name):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as handle:
        return json.load(handle)


def test_normal_concert_parses():
    events = build_events(_load("detail_688.json"))
    assert len(events) == 1
    event = events[0]
    assert event.event_name == "【大师公益系列】阿姆斯特丹美泉宫室内乐团音乐会——巴赫与莫扎特跨越时代的对话"
    assert event.source == SOURCE_NAME
    assert event.source_url == "https://www.shanghaiconcerthall.com.cn/showDetails?id=688"


def test_date_and_time_parsing_from_epoch():
    event = build_events(_load("detail_689.json"))[0]
    assert event.event_date == "2026-10-03"
    assert event.start_time == "19:30"


def test_known_2026_10_03_event():
    event = build_events(_load("detail_689.json"))[0]
    assert event.event_date == "2026-10-03"
    assert event.start_time == "19:30"
    assert event.event_name == "本杰明·格罗夫纳钢琴独奏音乐会"


def test_venue_and_hall_mapping():
    event = build_events(_load("detail_689.json"))[0]
    # venue is the normalized canonical (Batch 2A `上海音乐厅`); the API's
    # venueName is the HALL
    assert CANONICAL_VENUE == "上海音乐厅"
    assert event.venue == "上海音乐厅"
    assert event.venue_hall == "大厅"
    # hall is never glued into the venue
    assert "大厅" not in event.venue


def test_event_id_uses_normalized_venue_for_cross_source_identity():
    event = build_events(_load("detail_689.json"))[0]
    # The fingerprint must be built on the NORMALIZED venue so this event keeps
    # the same identity as any other source's event at 上海音乐厅 for the same
    # date/time/name (Batch 2B "F" canonical identity is source-agnostic).
    expected = make_event_id(
        "上海", "2026-10-03", "19:30", "上海音乐厅", event.event_name or "",
    )
    assert event.venue == "上海音乐厅"
    assert event.event_id == expected
    # The same normalizing source (e.g. SSO normalizing to the same venue) must
    # produce the identical id — the music-hall 上海音乐厅 string is the frozen
    # canonical, not a brand prefix like 凯迪拉克·.
    assert event.event_id != make_event_id(
        "上海", "2026-10-03", "19:30", "凯迪拉克·上海音乐厅", event.event_name or "",
    )


def test_city_is_shanghai():
    event = build_events(_load("detail_689.json"))[0]
    assert event.city == "上海"


def test_price_parsing_from_event_prices():
    event = build_events(_load("detail_689.json"))[0]
    assert event.ticket_price == "¥80-480"


def test_price_single_value():
    # a session whose prices collapse to one distinct value
    payload = _load("detail_multi.json")
    payload["data"]["eventDTOS"][0]["eventPrices"] = [{"price": 80.0}]
    event = build_events(payload)[0]
    assert event.ticket_price == "¥80"


def test_ticket_status_on_sale():
    event = build_events(_load("detail_689.json"))[0]
    assert event.ticket_status == TicketStatus.ON_SALE


def test_ticket_status_unknown_for_unknown_sale_state():
    payload = _load("detail_689.json")
    payload["data"]["eventDTOS"][0]["eventSaleState"] = 7  # never observed
    event = build_events(payload)[0]
    assert event.ticket_status == TicketStatus.UNKNOWN


def test_ticket_status_not_on_sale_from_can_sales_zero():
    payload = _load("detail_689.json")
    payload["data"]["project"]["canSales"] = 0
    payload["data"]["eventDTOS"][0]["eventSaleState"] = None
    event = build_events(payload)[0]
    assert event.ticket_status == TicketStatus.NOT_ON_SALE


def test_map_ticket_status_helpers():
    from chordins_core.sources.shanghai_music_hall import Session, DiscoveredProject
    proj = DiscoveredProject(project_id="1", title="t", can_sales=1)
    assert map_ticket_status(Session(1, sale_state=2), proj) == TicketStatus.ON_SALE
    assert map_ticket_status(Session(1, sale_state=9), proj) == TicketStatus.UNKNOWN
    assert map_ticket_status(None, DiscoveredProject("1", "t", can_sales=0)) == TicketStatus.NOT_ON_SALE
    assert map_ticket_status(None, DiscoveredProject("1", "t", can_sales=1)) == TicketStatus.UNKNOWN


def test_source_and_source_url():
    event = build_events(_load("detail_689.json"))[0]
    assert event.source == SOURCE_NAME
    assert event.source_url == "https://www.shanghaiconcerthall.com.cn/showDetails?id=689"


def test_music_metadata_defaults_to_none_not_guessed():
    event = build_events(_load("detail_689.json"))[0]
    assert event.performers is None
    assert event.conductor is None
    assert event.soloists is None
    # the organic prose is surfaced as program, not guessed into cast fields
    assert event.program and "格罗夫纳" in event.program


def test_verified_status():
    event = build_events(_load("detail_689.json"))[0]
    assert event.data_status == DataStatus.VERIFIED


def test_event_id_is_canonical_fingerprint_not_source_id():
    event = build_events(_load("detail_689.json"))[0]
    expected = make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
        source=event.source or "", source_url=event.source_url or "",
    )
    assert event.event_id == expected
    assert event.event_id not in {"689", "1"}


def test_missing_fields_do_not_crash():
    payload = _load("detail_689.json")
    payload["data"]["project"]["projectName"] = ""
    payload["data"]["project"]["venueName"] = None
    payload["data"]["project"]["projectMinPrice"] = None
    payload["data"]["project"]["projectMaxPrice"] = None
    payload["data"]["eventDTOS"][0]["eventPrices"] = None
    events = build_events(payload)
    assert len(events) == 1
    event = events[0]
    assert event.ticket_price is None
    assert event.venue_hall is None
    assert event.data_status in (DataStatus.VERIFIED, DataStatus.NEEDS_CHECK)


def test_api_missing_project_returns_no_events():
    assert build_events(_load("detail_enoent.json")) == []
    assert detail_payload_to_candidates(_load("detail_enoent.json")) == []


def test_empty_and_malformed_event_dtos_tolerated():
    payload = _load("detail_689.json")
    payload["data"]["eventDTOS"] = []
    assert build_events(payload) == []
    payload["data"]["eventDTOS"] = [{"startTime": None}, "garbage", 123]
    assert build_events(payload) == []


def test_multiple_sessions_yield_one_event_each():
    events = build_events(_load("detail_multi.json"))
    assert len(events) == 2
    assert events[0].event_date == "2026-10-03"
    assert events[1].event_date == "2026-10-05"
    assert events[0].event_id != events[1].event_id
    assert events[0].event_name == events[1].event_name


def test_parse_sessions_skips_invalid_rows():
    payload = _load("detail_689.json")
    payload["data"]["eventDTOS"] = [
        {"startTime": "2026-10-03T19:30", "eventId": "1"},  # not epoch-ms -> skipped
        {"startTime": 1789731000000, "eventId": "2"},        # valid
        {},
    ]
    sessions = parse_sessions(payload)
    assert len(sessions) == 1


def test_discovery_candidates_match_build_events(monkeypatch):
    # detail_payload_to_candidates has no injectable today seam (production
    # past-filter), so pin the wall-clock reference for this structural test
    # instead: the 2026-10-03 fixture event must be treated as future.
    from datetime import date as _real_date

    class _RefDate(_real_date):
        @classmethod
        def today(cls):
            return _real_date(2026, 9, 1)

    monkeypatch.setattr("datetime.date", _RefDate)
    payload = _load("detail_689.json")
    candidates = detail_payload_to_candidates(payload)
    assert len(candidates) == 1
    cand = candidates[0]
    assert cand.source == SOURCE_NAME
    assert cand.raw_title == "本杰明·格罗夫纳钢琴独奏音乐会"
    assert cand.raw_date_text == "2026-10-03 19:30"
    assert cand.raw_venue_text == CANONICAL_VENUE


def test_parse_project_and_prices():
    proj = parse_project(_load("detail_689.json"))
    assert proj is not None
    assert proj.venue_hall == "大厅"
    assert proj.min_price == 80.0
    assert proj.max_price == 480.0
    assert parse_project(_load("detail_enoent.json")) is None


# --- M1: Asia/Shanghai epoch conversion (host-tz independent) ---------------

def test_epoch_conversion_is_asia_shanghai_explicit():
    # Real 689 startTime: 2026-10-03 19:30 in Asia/Shanghai. The wall-clock must
    # survive regardless of the machine's local timezone (the adapter converts
    # against a fixed Asia/Shanghai tz, never the host's).
    assert _epoch_to_cn_dt(1791027000000) == ("2026-10-03", "19:30")
    # 688 startTime: 2026-09-18 19:30
    assert _epoch_to_cn_dt(1789731000000) == ("2026-09-18", "19:30")


def test_epoch_invalid_values_return_none():
    assert _epoch_to_cn_dt(None) is None
    assert _epoch_to_cn_dt("not-a-number") is None
    assert _epoch_to_cn_dt("2026-10-03T19:30") is None


# --- B3: id-walk discovery (dynamic tail + consecutive-empty stop) ----------

def _fake_fetch(payload_by_id):
    import urllib.request

    def fetch(pid):
        payload = payload_by_id.get(int(pid))
        if payload is None:
            # simulate a 50000 / transient fetch error (empty result)
            return {"code": 50000, "msg": "系统异常"}
        return payload
    return fetch


def test_id_walk_finds_current_valid_ids_and_stops_at_empty_tail():
    # ids 686..694 are on-sale (each one future session); 695+ are dead.
    valid = _load("detail_689.json")
    by_id = {pid: valid for pid in range(686, 695)}
    # Reference date before the 2026-10-03 fixture event; the sink event is
    # treated as future regardless of wall-clock date drift.
    events = id_walk(start=685, fetch=_fake_fetch(by_id), empty_limit=3, today=date(2026, 9, 1))
    # A lead-in empty (685) is tolerated, every valid id 686..694 is picked up,
    # and the walk stops after the 695/696/697 dead tail (empty_limit=3) — it
    # does not scan thousands of dead ids beyond the live range.
    assert len(events) == 9  # one Event per valid id 686..694


def test_id_walk_middle_hole_does_not_stop_early():
    # A single empty id (a hole) between valid ids must not terminate the walk:
    # the valid id that follows resets the consecutive-empty counter.
    valid = _load("detail_689.json")
    by_id = {685: valid, 686: None, 687: valid}
    events = id_walk(start=685, fetch=_fake_fetch(by_id), empty_limit=2, today=date(2026, 9, 1))
    # 685 valid(0) -> 686 empty(1) -> 687 valid(reset): both valid ids survive
    assert len(events) == 2
    assert all(e.event_date == "2026-10-03" for e in events)


def test_id_walk_tolerates_scattered_future_ids_with_no_session_gaps():
    # Real data: future events sit at 669, 682, 683, 686-694 with gaps between.
    # A resolving id that has a project but NO on-sale session (e.g. 670-681)
    # must NOT count toward the consecutive-empty stop — otherwise the walk
    # would stop before reaching a later scattered future id.
    valid = _load("detail_689.json")
    no_session = {"code": 20000, "msg": "ok",
                  "data": {"project": {"id": "1", "projectName": "已结束项目",
                                       "venueName": "大厅"},
                           "eventDTOS": [], "orderAllLimit": None}}

    def fetch(pid):
        if pid in (1, 500):
            return valid                      # future event
        if pid in range(2, 500):
            return no_session                 # resolves, no session (gap)
        return {"code": 50000, "msg": "系统异常"}

    events = id_walk(start=1, fetch=fetch, empty_limit=10, today=date(2026, 9, 1))
    # The 498-id no-session gap between id 1 and id 500 must not stop the walk;
    # only genuine 50000 "no data" ids past the last real id stop it.
    assert len(events) == 2
    assert {e.event_date for e in events} == {"2026-10-03"}


def test_id_walk_stops_after_consecutive_empty_threshold():
    valid = _load("detail_689.json")
    by_id = {700: valid}  # only one valid id; the rest are dead
    events = id_walk(start=700, fetch=_fake_fetch(by_id), empty_limit=3, today=date(2026, 9, 1))
    assert len(events) == 1
    # total fetches must be bounded: 1 valid + empty_limit dead probes
    # (verified implicitly: the loop would not hang/scan thousands; just the
    # 3-dead tail after id 700).


def test_id_walk_has_no_fixed_upper_bound_and_resets_on_valid_id():
    # There is no hard-coded `end` ceiling (no 5000 cap): a valid id ABOVE an
    # old 5000 boundary is discovered as long as it sits within the walking
    # region (a couple of holes, not thousands of dead ids — that's the
    # empty-tail stop). A valid id resets the consecutive-empty counter.
    valid = _load("detail_689.json")
    by_id = {5098: None, 5099: None, 5100: valid}
    fetched = []

    def fetch(pid):
        fetched.append(int(pid))
        return by_id.get(int(pid)) or {"code": 50000, "msg": "系统异常"}

    events = id_walk(start=5098, fetch=fetch, empty_limit=3, today=date(2026, 9, 1))
    assert len(events) == 1
    assert events[0].event_date == "2026-10-03"
    # the walker probed past 5000 to reach the valid id 5100, then stopped
    # shortly after (bounded — it did not scan thousands of dead ids)
    assert 5098 in fetched and 5099 in fetched and 5100 in fetched
    assert max(fetched) > 5000
    assert max(fetched) <= 5103


def test_id_walk_returns_empty_when_all_dead():
    by_id = {1: None, 2: None, 3: None}
    assert id_walk(start=1, fetch=_fake_fetch(by_id), empty_limit=3) == []
    assert id_walk(start=1, fetch=_fake_fetch({}), empty_limit=2) == []


def test_p1_2_detail_689_classical_despite_xunyan_prose():
    """P1.2 regression (fixture-level): detail_689 (本杰明·格罗夫纳钢琴独奏
    音乐会) carries the word 巡演 in its organic detail prose, but 巡演 is a
    tour/marketing token, not a music-type signal (removed from
    NON_CLASSICAL_WORDS). The event is a clear classical piano recital and must
    classify CLASSICAL, not MIXED."""
    event = build_events(_load("detail_689.json"))[0]
    assert event.music_scope == MusicScope.CLASSICAL
