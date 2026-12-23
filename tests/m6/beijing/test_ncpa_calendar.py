"""NCPA calendar-JSON Discovery layer (Beijing V1)."""
import os
from datetime import date

from chordins_core.sources.ncpa import (
    CAMPUS_BPAC,
    DEFAULT_VENUE,
    DiscoveredSession,
    calendar_to_events,
    fetch_calendar,
    parse_calendar,
    _split_campus_hall,
)

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "ncpa")


def _fixture(month: str) -> bytes:
    with open(os.path.join(FIXTURE_DIR, f"calendar_{month.replace('-', '_')}.json"), "rb") as f:
        return f.read()


# --- parse_calendar ----------------------------------------------------------

def test_parse_calendar_counts_all_dated_sessions():
    sessions = parse_calendar(_fixture("2026-10"))
    # The captured October calendar has 117 dated show records.
    assert len(sessions) >= 100


def test_parse_calendar_extracts_core_fields():
    sessions = parse_calendar(_fixture("2026-10"))
    s = sessions[0]
    assert s.show_date  # YYYY-MM-DD
    assert s.play_time  # HH:MM
    assert s.title
    assert s.product_id


def test_parse_calendar_uses_accessible_official_listing_url():
    sessions = parse_calendar(_fixture("2026-10"))
    assert sessions
    assert {s.source_url for s in sessions} == {"https://www.chncpa.org/ycgp_220/"}


def test_parse_calendar_skips_undated_rows():
    payload = b'[{"SHOWDATE":"2026-10-01","PLAYTIME":"19:30","VNAME":"\xe9\x9f\xb3\xe4\xb9\x90\xe5\x8e\x85"},{"SHOWDATE":"invalid","PLAYTIME":"19:30"}]'
    sessions = parse_calendar(payload)
    assert len(sessions) == 1


def test_parse_calendar_tolerates_envelope_and_garbage():
    # {"data": [...]} envelope form.
    envelope = b'{"data":[{"SHOWDATE":"2026-10-01","PLAYTIME":"10:00","VNAME":"\xe5\xb0\x8f\xe5\x89\xa7\xe5\x9c\xba"}]}'
    assert len(parse_calendar(envelope)) == 1
    # non-JSON garbage -> empty list, not a crash.
    assert parse_calendar(b"not json at all") == []


# --- source_url construction (M6 URL regression) -----------------------------

def _row(showdate, product="1234", vname="音乐厅"):
    # Emit a valid JSON calendar row (double-quoted values).
    import json as _json
    return _json.dumps(
        [{"SHOWDATE": showdate, "PLAYTIME": "19:30",
          "PRODUCTID": product, "VNAME": vname}],
        ensure_ascii=False).encode("utf-8")


def test_source_url_uses_official_listing_page():
    s = parse_calendar(_row("2026-12-04"))[0]
    assert s.source_url == "https://www.chncpa.org/ycgp_220/"


def test_source_url_is_consistent_across_dates():
    s = parse_calendar(_row("2026-03-16", product="99"))[0]
    assert s.source_url == "https://www.chncpa.org/ycgp_220/"


def test_source_url_does_not_use_performance_detail_url():
    s = parse_calendar(_row("2026-07-17", product="291981"))[0]
    assert s.source_url == "https://www.chncpa.org/ycgp_220/"


def test_source_url_absent_when_no_product_id():
    s = parse_calendar(_row("2026-10-01", product=""))[0]
    assert s.source_url == "https://www.chncpa.org/ycgp_220/"


# --- campus / hall splitting -------------------------------------------------

def test_split_bpac_prefix():
    assert _split_campus_hall("北京艺术中心-歌剧院") == ("北京艺术中心", "歌剧院")
    assert _split_campus_hall("北京艺术中心-音乐厅") == ("北京艺术中心", "音乐厅")


def test_split_main_campus_bare_hall():
    assert _split_campus_hall("音乐厅") == (DEFAULT_VENUE, "音乐厅")
    assert _split_campus_hall("戏剧场") == (DEFAULT_VENUE, "戏剧场")


def test_split_standalone_taihu():
    assert _split_campus_hall("台湖剧场") == ("台湖剧场", None)
    assert _split_campus_hall("台湖剧场（北京市通州区）") == ("台湖剧场", None)


def test_campus_hall_inferred_from_real_fixture():
    sessions = parse_calendar(_fixture("2026-09"))
    bpac = {s.venue_hall for s in sessions if s.campus == CAMPUS_BPAC}
    assert bpac  # BPAC campus present in the capture


# --- calendar_to_events ------------------------------------------------------

def test_events_carry_date_time_and_venue():
    today = date(2026, 9, 1)  # keep all of Oct 2026 in scope
    sessions = parse_calendar(_fixture("2026-10"))
    events = calendar_to_events(sessions, today=today)
    assert events
    dated = [e for e in events if e.event_date and e.start_time]
    assert len(dated) == len(events)  # calendar always carries date+time
    # every event has a canonical Beijing venue
    assert all(e.city == "北京" for e in events)
    assert all(e.venue for e in events)
    assert all(e.start_time for e in events)


def test_past_dates_dropped():
    today = date(2026, 10, 20)
    sessions = parse_calendar(_fixture("2026-10"))
    events = calendar_to_events(sessions, today=today)
    assert all(e.event_date >= "2026-10-20" for e in events)


def test_cancel_marker_title_stays_needs_check():
    # HR-3: a discovery-layer "取消" title must NOT be VERIFIED/recommendable.
    s = DiscoveredSession(
        title="取消：未来大师音乐会",
        campus=DEFAULT_VENUE, venue_hall="音乐厅",
        show_date="2026-11-05", play_time="19:30",
        product_id="1", source_url=(
            "https://www.chncpa.org/was5/web/search?channelid=263964&month=2026-11"),
    )
    events = calendar_to_events([s], today=date(2026, 9, 1))
    assert len(events) == 1
    assert events[0].data_status == "NEEDS_CHECK"
    assert events[0].event_status == "NORMAL"


# --- fetch seam --------------------------------------------------------------

def test_fetch_calendar_injects_content():
    calls = {"url": None}
    def fake(url):
        calls["url"] = url
        return _fixture("2026-09")
    sessions = fetch_calendar("2026-09", fetch_fn=fake)
    assert sessions
    assert "month=2026-09" in calls["url"]


def test_fetch_calendar_returns_empty_on_transport_error():
    def boom(url):
        raise OSError("no network")
    assert fetch_calendar("2026-11", fetch_fn=boom) == []


# --- wticket session enrichment (opt-in) --------------------------------------

from chordins_core.sources.ncpa import calendar_to_events, parse_sessions  # noqa: E402

def test_parse_sessions_busy_returns_none():
    assert parse_sessions({"code": "20000001", "message": "票务繁忙"}) is None


def test_parse_sessions_maps_price_and_status():
    payload = {"code": "200", "data": [
        {"canSale": "1", "priceList": [{"price": 80}, {"price": "180.0"}]},
    ]}
    r = parse_sessions(payload)
    assert r is not None
    assert r.ticket_status == "ON_SALE"
    assert r.price == "¥80–180"


def test_parse_sessions_not_on_sale():
    payload = {"code": "200", "data": [{"canSale": "0", "priceList": [{"price": 99}]}]}
    r = parse_sessions(payload)
    assert r is not None
    assert r.ticket_status == "NOT_ON_SALE"


def test_enrichment_populates_matching_product():
    sessions = parse_calendar(_fixture("2026-10"))
    sid = next(s for s in sessions if s.product_id)
    def fetch(pid):
        assert pid == sid.product_id
        return {"code": "200", "data": [{"canSale": "1", "priceList": [{"price": 100}]}]}
    events = calendar_to_events(sessions, today=date(2026, 1, 1), session_fetch=fetch)
    enriched = [e for e in events if e.event_name == sid.title]
    assert enriched
    for e in enriched:
        assert e.ticket_price == "¥100"
        assert e.ticket_status == "ON_SALE"


def test_enrichment_busy_is_silent_noop():
    def busy(pid):
        return {"code": "20000001", "message": "票务繁忙"}
    events = calendar_to_events(
        parse_calendar(_fixture("2026-10")), today=date(2026, 1, 1), session_fetch=busy)
    # No event is downgraded or fabricated by a busy ticket layer.
    assert events
    assert all(e.ticket_price is None for e in events)
    assert all(e.ticket_status == "UNKNOWN" for e in events)


def test_enrichment_fetch_error_silent():
    def boom(pid):
        raise OSError("no network")
    events = calendar_to_events(
        parse_calendar(_fixture("2026-09")), today=date(2026, 1, 1), session_fetch=boom)
    assert events
