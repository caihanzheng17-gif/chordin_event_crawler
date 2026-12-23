"""Le You Detail bridge — the opt-in SSR enrichment layer.

These tests cover the pure parsing (``parse_detail`` / ``detail_time_map``) and
the enrichment wiring (``_enrich_candidate`` / ``records_to_events`` with an
``enrich_detail`` callable) against real captured SSR pages. The bridge is
opt-in: with ``enrich_detail=None`` the Discovery-only behavior is unchanged
(covered in test_leyou_shanghai_adapter.py).
"""
import json
import os
from datetime import date

import chordins_core.sources.leyou_shanghai as leyou
from chordins_core.models.event import DataStatus
from chordins_core.sources.leyou_shanghai import (
    DetailInfo,
    detail_time_map,
    parse_detail,
    records_to_events,
)


FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "leyou_shanghai")
DETAIL_DIR = os.path.join(FIXTURE_DIR, "detail")
DISCOVERY_FIXTURE = os.path.join(FIXTURE_DIR, "page_1.json")


def _detail_html(name):
    with open(os.path.join(DETAIL_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def _record(index=0):
    with open(DISCOVERY_FIXTURE, encoding="utf-8") as handle:
        return json.load(handle)["data"]["records"][index]


# --- detail_time_map --------------------------------------------------------

def test_time_map_single_concrete_session():
    assert detail_time_map("2026-09-27-2026-09-27\t19:45") == {"2026-09-27": "19:45"}


def test_time_map_multi_session_comma_separated():
    raw = "2026-09-22-2026-09-22 19:30,2026-09-23-2026-09-23 19:30"
    assert detail_time_map(raw) == {"2026-09-22": "19:30", "2026-09-23": "19:30"}


def test_time_map_true_open_range_never_guesses_a_day():
    # 2026-09-22 .. 2026-09-24 is a range: no single day -> no time assigned
    assert detail_time_map("2026-09-22-2026-09-24 19:30") == {}


def test_time_map_empty_and_garbage():
    assert detail_time_map(None) == {}
    assert detail_time_map("") == {}
    assert detail_time_map("待定") == {}


def test_time_map_handles_dash_variants():
    assert detail_time_map("2026-09-27 ~ 2026-09-27 19:30") == {"2026-09-27": "19:30"}


# --- parse_detail -----------------------------------------------------------

def test_parse_detail_recovers_time_price_and_channel():
    info = parse_detail(_detail_html("participated-in-the-25th-china-shanghai-international-arts-f.html"))
    assert info is not None
    assert info.time_map == {"2026-11-05": "19:30"}
    assert info.price == "180/280/380/480/580"
    assert info.channel == "保利"


def test_parse_detail_multi_session_page():
    info = parse_detail(_detail_html("featured-in-the-25th-china-shanghai-international-arts-festi.html"))
    assert info is not None
    assert info.time_map == {"2026-09-22": "19:30", "2026-09-23": "19:30"}
    assert info.price == "280/480/680/980/1280/1480/1680"


def test_parse_detail_no_channel_block_is_graceful():
    info = parse_detail(_detail_html("strings-play-west-and-east-by-alexander-podachev-×-knock-pen.html"))
    assert info is not None
    assert info.time_map == {"2026-11-05": "19:30"}
    assert info.price == "80/180/280/380"
    assert info.channel is None


def test_parse_detail_volchok_cancel_record():
    info = parse_detail(_detail_html("cancel-future-masters-dream-moments-—-anastasia-volchok-pian.html"))
    assert info is not None
    assert info.time_map == {"2026-09-27": "19:45"}
    assert info.price == "80/120/180/300"


def test_parse_detail_unrecognized_content_returns_none():
    assert parse_detail(None) is None
    assert parse_detail("") is None
    # no .con_bott label blocks -> not a detail page
    assert parse_detail("<html><body><p>redirecting...</p></body></html>") is None


# --- enrichment wiring (pure, no network) -----------------------------------

def _fake_enrich(detail: DetailInfo):
    return lambda record: detail


def test_enrichment_attaches_time_and_price_to_event():
    record = _record(1)  # clean record: dateTimer 2026-11-05~2026-11-05, no cancel marker
    detail = DetailInfo(time_map={"2026-11-05": "19:30"}, price="180/280/380/480/580")
    events = records_to_events([record], today=date(2026, 1, 1), enrich_detail=_fake_enrich(detail))
    assert len(events) == 1
    event = events[0]
    assert event.event_date == "2026-11-05"
    assert event.start_time == "19:30"
    assert event.ticket_price == "180/280/380/480/580"
    # time + date + venue + title = a legitimately VERIFIED record now
    assert event.data_status == DataStatus.VERIFIED


def test_enrichment_keeps_cancel_marker_record_in_needs_check():
    # The Volchok record's Discovery title carries 取消 -> HR-3 lifecycle keeps
    # it NEEDS_CHECK (manual review) even though the detail bridge recovered
    # time + price. VERIFIED must never be reached through a cancel-marker title.
    record = _record(0)  # 取消 未来大师... 2026-09-27
    detail = DetailInfo(time_map={"2026-09-27": "19:45"}, price="80/120/180/300")
    events = records_to_events([record], today=date(2026, 1, 1), enrich_detail=_fake_enrich(detail))
    assert len(events) == 1
    assert events[0].event_date == "2026-09-27"
    assert events[0].start_time == "19:45"
    assert events[0].data_status == DataStatus.NEEDS_CHECK


def test_enrichment_does_not_change_undated_candidate():
    # a record with no dateTimer stays undated -> no time, still NEEDS_CHECK
    record = dict(_record(0), dateTimer=None)
    detail = DetailInfo(time_map={"2026-09-27": "19:45"}, price="80/120/180/300")
    events = records_to_events([record], today=date(2026, 1, 1), enrich_detail=_fake_enrich(detail))
    assert len(events) == 1
    assert events[0].start_time is None
    assert events[0].ticket_price == "80/120/180/300"  # price still fine


def test_enrichment_never_guesses_time_for_unmatched_date():
    record = dict(_record(0), dateTimer="2026-09-27~2026-09-27")
    detail = DetailInfo(time_map={}, price="80/120/180/300")
    events = records_to_events([record], today=date(2026, 1, 1), enrich_detail=_fake_enrich(detail))
    assert events[0].start_time is None  # no matching time -> no fabrication


def test_default_no_enrichment_keeps_discovery_only():
    # With enrich_detail=None the pre-existing contract holds: no price/time.
    record = _record(0)
    events = records_to_events([record], today=date(2026, 1, 1))
    assert events[0].ticket_price is None
    assert events[0].start_time is None


def test_enrichment_exception_falls_back_to_discovery():
    def boom(record):
        raise RuntimeError("network down")

    record = _record(0)
    events = records_to_events([record], today=date(2026, 1, 1), enrich_detail=boom)
    assert len(events) == 1  # does not raise; bridge failure is absorbed
    assert events[0].start_time is None


def test_channel_is_never_written_to_event_schema():
    record = _record(1)
    detail = DetailInfo(time_map={}, price="X", channel="保利")
    events = records_to_events([record], today=date(2026, 1, 1), enrich_detail=_fake_enrich(detail))
    # Event has no channel field; nothing to assert beyond it not erroring and
    # the price being applied when present.
    assert events[0].ticket_price == "X"


def test_end_to_end_real_fixture_bridge():
    """Wire the real captured detail HTML into records_to_events via get_detail."""
    record = _record(1)  # clean record: dateTimer 2026-11-05~2026-11-05
    html = _detail_html("participated-in-the-25th-china-shanghai-international-arts-f.html")
    events = records_to_events(
        [record],
        today=date(2026, 1, 1),
        enrich_detail=lambda r: leyou.parse_detail(html),
    )
    assert len(events) == 1
    assert events[0].event_date == "2026-11-05"
    assert events[0].start_time == "19:30"
    assert events[0].ticket_price == "180/280/380/480/580"
    assert events[0].data_status == DataStatus.VERIFIED
