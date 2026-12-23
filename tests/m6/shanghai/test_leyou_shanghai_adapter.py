import json
import os
from datetime import date

from chordins_core.models.event import DataStatus, MusicScope
import chordins_core.sources.leyou_shanghai as leyou
from chordins_core.sources.leyou_shanghai import (
    DiscoveryPage,
    LeyouShanghaiError,
    discover_candidates,
    parse_date_timer,
    parse_discovery,
    records_to_candidates,
    records_to_events,
    source_url,
)


FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "leyou_shanghai")


def _load(name):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as handle:
        return json.load(handle)


def test_discovery_parses_confirmed_page_contract():
    page = parse_discovery(_load("leyou_page.json"))
    assert page.total == 3
    assert page.pages == 1
    assert len(page.records) == 3


def test_empty_discovery_is_safe():
    page = parse_discovery(_load("leyou_empty.json"))
    assert page.records == []
    assert page.total == 0


def test_missing_fields_do_not_get_guessed():
    page = parse_discovery({"code": 200, "data": {"records": [{}], "total": 1, "pages": 1}})
    assert records_to_candidates(page.records) == []


def test_pagination_metadata_is_preserved():
    page = parse_discovery({"code": 200, "data": {"records": [], "total": 201, "pages": 3}}, current=2, size=100)
    assert (page.current, page.size, page.pages, page.total) == (2, 100, 3, 201)


def test_multi_date_record_becomes_independent_candidates():
    records = parse_discovery(_load("leyou_page.json")).records
    candidates = records_to_candidates([records[1]])
    assert [candidate.raw_date_text for candidate in candidates] == ["2026-09-16", "2026-09-18"]
    assert len({candidate.candidate_id for candidate in candidates}) == 1


def test_date_parser_does_not_infer_year_from_dirty_text():
    assert parse_date_timer("6月12日 19:30-21:00") == []


def test_source_and_confirmed_source_url_are_preserved():
    record = parse_discovery(_load("leyou_page.json")).records[0]
    candidate = records_to_candidates([record])[0]
    assert candidate.source == "meet-in-shanghai"
    assert candidate.source_url == "https://www.meet-in-shanghai.net/cn/concert/piano-recital-286852"
    assert source_url(record) == candidate.source_url


def test_city_mapping_accepts_explicit_shanghai_only():
    records = parse_discovery(_load("leyou_page.json")).records
    events = records_to_events([records[0]], today=date(2026, 9, 15))
    assert events[0].city == "上海"

    outside = dict(records[0], address="北京市朝阳区", district="朝阳区")
    outside_event = records_to_events([outside], today=date(2026, 9, 15))[0]
    assert outside_event.city == ""
    assert outside_event.data_status == DataStatus.NEEDS_CHECK


def test_classification_can_consume_title_without_claiming_metadata():
    record = parse_discovery(_load("leyou_page.json")).records[0]
    event = records_to_events([record], today=date(2026, 9, 15))[0]
    assert event.music_scope == MusicScope.CLASSICAL
    assert event.program is None
    assert event.performers is None
    assert event.conductor is None
    assert event.soloists is None


def test_raw_candidate_keeps_discovery_timestamp_and_does_not_claim_program():
    record = parse_discovery(_load("leyou_page.json")).records[0]
    candidate = records_to_candidates([record])[0]
    assert candidate.discovered_at
    assert candidate.raw_program_text is None


def test_pagination_limit_stops_after_requested_candidate_count():
    records = parse_discovery(_load("leyou_page.json")).records
    calls = []

    def fake_fetch_page(**kwargs):
        calls.append(kwargs["current"])
        return DiscoveryPage(records=records, total=6, pages=2, current=kwargs["current"], size=100)

    original = leyou.fetch_page
    leyou.fetch_page = fake_fetch_page
    try:
        candidates = discover_candidates(limit=2)
    finally:
        leyou.fetch_page = original
    assert len(candidates) == 2
    assert calls == [1]


def test_unsupported_ticket_fields_remain_unknown():
    record = parse_discovery(_load("leyou_page.json")).records[0]
    event = records_to_events([record], today=date(2026, 9, 15))[0]
    assert event.ticket_price is None
    assert event.ticket_status == "UNKNOWN"


def test_malformed_response_raises():
    try:
        parse_discovery({"code": 200, "data": {"total": 1}})
    except LeyouShanghaiError:
        pass
    else:
        raise AssertionError("malformed response was accepted")


def test_business_error_raises():
    try:
        parse_discovery(_load("leyou_error.json"))
    except LeyouShanghaiError:
        pass
    else:
        raise AssertionError("business error was accepted")
