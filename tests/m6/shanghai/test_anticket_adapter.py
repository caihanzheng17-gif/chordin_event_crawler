import json
import os

from chordins_core.models.event import DataStatus, TicketStatus
from chordins_core.sources.anticket import (
    AnticketError,
    DiscoveredProgram,
    discover,
    map_ticket_status,
    parse_detail,
    parse_program_metadata,
    parse_session_dates,
    parse_sessions,
    sessions_to_events,
    _price_range,
)


FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "anticket")


def _load(name):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as f:
        return json.load(f)


DISCOVERY = _load("anticket_discovery.json")
DETAIL = _load("anticket_detail.json")
DATES = _load("anticket_schedule_dates.json")
SCHEDULE = _load("anticket_schedule.json")


def test_discovery_parses_real_contract_fields():
    programs = discover(DISCOVERY)
    assert len(programs) == 2
    assert programs[0].program_id == "22557"
    assert programs[0].title.startswith("一个人的古典")
    assert programs[0].city == "上海市"


def test_discovery_empty_result_is_safe():
    assert discover({"code": "0000", "data": []}) == []


def test_detail_merges_program_key_and_metadata():
    program = parse_detail(DETAIL, discover(DISCOVERY)[0])
    metadata = parse_program_metadata(DETAIL)
    assert program.program_key == "2609131805jkyizsd4906e97c59a06f1"
    assert "巴赫" in metadata["program"]
    assert metadata["performers"] is None


def test_detail_business_error_is_not_silent():
    try:
        parse_detail(_load("anticket_error.json"), discover(DISCOVERY)[0])
    except AnticketError:
        pass
    else:
        raise AssertionError("business error was not raised")


def test_schedule_dates_parse_three_dates():
    assert parse_session_dates(DATES) == ["2026-09-16", "2026-09-17", "2026-09-18"]


def test_single_session_becomes_one_event():
    program = parse_detail(DETAIL, discover(DISCOVERY)[0])
    metadata = parse_program_metadata(DETAIL)
    events = sessions_to_events(program, parse_sessions({"code": "0000", "data": [SCHEDULE["data"][0]]}), metadata)
    assert len(events) == 1
    assert events[0].event_date == "2026-09-16"
    assert events[0].start_time == "19:30"


def test_three_dates_become_three_events():
    program = parse_detail(DETAIL, discover(DISCOVERY)[0])
    events = sessions_to_events(program, parse_sessions(SCHEDULE), parse_program_metadata(DETAIL))
    assert len(events) == 3
    assert [event.event_date for event in events] == [
        "2026-09-16", "2026-09-17", "2026-09-18"
    ]
    assert [event.start_time for event in events] == ["19:30", "19:15", "14:00"]


def test_session_date_can_be_supplied_from_request_context():
    program = parse_detail(DETAIL, discover(DISCOVERY)[0])
    event = sessions_to_events(
        program,
        [{"playTime": "14:00", "venueName": "大剧场", "allowBuy": True}],
        parse_program_metadata(DETAIL),
        session_date="2026-09-18",
    )[0]
    assert event.event_date == "2026-09-18"
    assert event.start_time == "14:00"


def test_price_min_max_formatting():
    assert _price_range(100, 380) == "¥100-380"
    assert _price_range(280, 280) == "¥280"


def test_ticket_status_on_sale():
    assert map_ticket_status(SCHEDULE["data"][0]) == TicketStatus.ON_SALE


def test_ticket_status_sold_out():
    assert map_ticket_status(SCHEDULE["data"][1]) == TicketStatus.SOLD_OUT


def test_ticket_status_unknown_does_not_guess():
    assert map_ticket_status({"allowBuy": False, "showStatus": "未知状态"}) == TicketStatus.UNKNOWN


def test_event_maps_venue_hall_and_city():
    program = parse_detail(DETAIL, discover(DISCOVERY)[0])
    event = sessions_to_events(program, [SCHEDULE["data"][0]], parse_program_metadata(DETAIL))[0]
    assert event.city == "上海市"
    assert event.venue == "上海大剧院"
    assert event.venue_hall == "大剧场"


def test_event_maps_price_and_music_metadata():
    program = parse_detail(DETAIL, discover(DISCOVERY)[0])
    event = sessions_to_events(program, [SCHEDULE["data"][0]], parse_program_metadata(DETAIL))[0]
    assert event.ticket_price == "¥100-380"
    assert "巴赫" in event.program
    assert event.performers is None


def test_missing_program_and_performer_are_preserved_as_missing():
    program = DiscoveredProgram(
        program_id="missing-metadata",
        title="普通演出",
        venue="上海大剧院",
        city="上海",
        min_price=80,
        max_price=80,
    )
    event = sessions_to_events(
        program,
        [{"date": "2026-09-19", "playTime": "19:30", "venueName": "中剧场"}],
    )[0]
    assert event.program is None
    assert event.performers is None
    assert event.data_status == DataStatus.NEEDS_CHECK


def test_api_error_fixture_raises_for_any_parser_entry():
    try:
        parse_session_dates(_load("anticket_error.json"))
    except AnticketError:
        pass
    else:
        raise AssertionError("business error was not raised")
