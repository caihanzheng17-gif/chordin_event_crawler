import copy
import json
import os
from datetime import date

from chordins_core.models.event import DataStatus, EventStatus, TicketStatus
from chordins_core.sources.sso import (
    build_events,
    discover,
    map_ticket_status,
    parse_cast_list,
    parse_price_list,
    parse_program_info,
    parse_schedule,
    parse_detail,
)


FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "sso")


def _load(name):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as handle:
        return json.load(handle)


def _assert_canonical_event_id(event):
    """M2 regression helper: event_id must equal the shared canonical
    make_event_id hash for this concrete session, NOT the raw SSO program_id."""
    from chordins_core.pipeline.dedup import make_event_id
    expected = make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
    )
    assert event.event_id == expected
    assert event.event_id != "21756"  # no longer the raw SSO program_id


def test_discovery_extracts_ids_and_filters_past_programs():
    programs = discover(_load("discovery.json"), today=date(2026, 9, 13))
    assert [program.program_id for program in programs] == ["21756", "21830"]
    assert programs[0].venue == "捷豹上海交响音乐厅"


def test_detail_maps_core_fields():
    detail = parse_detail(_load("detail_21756.json"))
    assert detail.program_id == "21756"
    assert detail.title.startswith("交响音乐会")
    assert detail.start_time == "2026-09-18 19:30"
    assert detail.venue == "捷豹上海交响音乐厅"
    assert detail.venue_hall == "主厅"


def test_cast_html_separates_roles():
    cast = parse_cast_list(_load("detail_21756.json")["data"]["castList"])
    assert cast["conductor"] == "余隆"
    assert cast["soloists"] == "宁峰"
    assert cast["performers"] == "上海交响乐团"


def test_program_html_is_readable():
    program = parse_program_info(_load("detail_21756.json")["data"]["programInfo"])
    assert "贝多芬" in program
    assert "柴可夫斯基" in program
    assert "<" not in program


def test_price_list_becomes_stable_range():
    assert parse_price_list(_load("price_21756.json")) == "¥80–580"


def test_schedule_maps_sold_out_status():
    schedule = parse_schedule(_load("schedule_21756.json"))
    assert len(schedule.sessions) == 1
    assert map_ticket_status(schedule.sessions[0]) == TicketStatus.SOLD_OUT


def test_complete_detail_price_schedule_builds_event():
    events = build_events(
        _load("detail_21756.json"),
        _load("price_21756.json"),
        _load("schedule_21756.json"),
    )
    event = events[0]
    _assert_canonical_event_id(event)  # M2: canonical hash, not program_id
    assert event.event_date == "2026-09-18"
    assert event.start_time == "19:30"
    assert event.city == "上海"
    assert event.venue == "捷豹上海交响音乐厅"
    assert event.venue_hall == "主厅"
    assert event.ticket_price == "¥80–580"
    assert event.ticket_status == TicketStatus.SOLD_OUT
    assert event.conductor == "余隆"
    assert event.soloists == "宁峰"
    assert event.performers == "上海交响乐团"
    assert event.data_status == DataStatus.VERIFIED


def test_detail_time_survives_missing_schedule():
    # schedule_payload=None collapses to ScheduleResult([], temporary_error=True),
    # the same no-schedule state 1125 produces. Under M6-B that state no longer
    # forces NEEDS_CHECK: price is present and fields are complete, so validate()
    # keeps the event VERIFIED with a honestly-UNKNOWN ticket status.
    event = build_events(_load("detail_21756.json"), _load("price_21756.json"), None)[0]
    assert event.event_date == "2026-09-18"
    assert event.start_time == "19:30"
    assert event.ticket_status == TicketStatus.UNKNOWN
    assert event.data_status == DataStatus.VERIFIED


def test_schedule_1125_retains_verified_and_unknown_ticket():
    """M6-B: schedule 1125 is a recoverable temporary error. It no longer forces
    data_status down to NEEDS_CHECK: fields are complete and scope is valid, so
    validate() keeps the event VERIFIED. ticket_status stays honestly UNKNOWN
    (never invented as ON_SALE)."""
    schedule = parse_schedule(_load("schedule_1125.json"))
    assert schedule.temporary_error is True
    event = build_events(
        _load("detail_21756.json"),
        _load("price_21756.json"),
        _load("schedule_1125.json"),
    )[0]
    _assert_canonical_event_id(event)  # M2: canonical hash, not program_id
    assert event.ticket_status == TicketStatus.UNKNOWN
    assert event.data_status == DataStatus.VERIFIED


def test_schedule_1125_classical_event_reaches_recommendation_chain():
    """M6-B: on the same 1125 build path, a CLASSICAL event (Beethoven/
    Tchaikovsky fixture) is VERIFIED and enters the existing recommendation
    chain via pipeline.recommend.is_recommendable."""
    from chordins_core.pipeline import recommend
    event = build_events(
        _load("detail_21756.json"),
        _load("price_21756.json"),
        _load("schedule_1125.json"),
    )[0]
    assert event.music_scope == "CLASSICAL"
    assert event.data_status == DataStatus.VERIFIED
    assert recommend.is_recommendable(event) is True


def test_missing_html_is_not_fatal():
    events = build_events(_load("detail_missing_html.json"), None, None)
    assert len(events) == 1
    assert events[0].performers is None
    assert events[0].program is None


def test_price_failure_does_not_drop_event():
    event = build_events(_load("detail_21756.json"), None, _load("schedule_21756.json"))[0]
    _assert_canonical_event_id(event)  # M2: canonical hash, not program_id
    assert event.ticket_price is None
    assert event.data_status == DataStatus.NEEDS_CHECK


def test_empty_cast_and_program_are_safe():
    detail = _load("detail_missing_html.json")
    event = build_events(detail, _load("price_21756.json"), _load("schedule_21756.json"))[0]
    assert event.conductor is None
    assert event.soloists is None
    assert event.program is None


# --- HR-3 lifecycle: discovery-title cancel marker ---------------------------

def test_cancel_marked_title_is_not_recommendable():
    """A "取消" marker in the program title must NOT stay VERIFIED+recommendable.
    The lifecycle hook downgrades data_status to NEEDS_CHECK without flipping
    event_status to CANCELLED (matches Le You)."""
    detail = copy.deepcopy(_load("detail_21756.json"))
    detail["data"]["cnName"] = "取消 未来大师音乐会"
    detail["data"]["fullCnName"] = "取消 未来大师音乐会"
    event = build_events(detail, _load("price_21756.json"), _load("schedule_21756.json"))[0]
    assert event.event_name.startswith("取消")
    # Same payload without the cancel marker would otherwise be VERIFIED.
    assert event.data_status == DataStatus.NEEDS_CHECK
    assert event.event_status == EventStatus.NORMAL


def test_postponed_marker_in_title_flags_needs_check():
    detail = copy.deepcopy(_load("detail_21756.json"))
    detail["data"]["cnName"] = "已延期 大师独奏音乐会"
    detail["data"]["fullCnName"] = "已延期 大师独奏音乐会"
    event = build_events(detail, _load("price_21756.json"), _load("schedule_21756.json"))[0]
    assert event.data_status == DataStatus.NEEDS_CHECK
    assert event.event_status == EventStatus.NORMAL
