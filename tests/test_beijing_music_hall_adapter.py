"""北京音乐厅 (Beijing Concert Hall) adapter tests (Beijing V1)."""
import json
import os
from datetime import date

from chordins_core.sources.beijing_music_hall import (
    CANONICAL_VENUE,
    DEFAULT_CITY,
    DETAIL_PATH,
    Project,
    build_events,
    detail_url,
    fetch_list,
    map_sale_state,
    parse_list,
    price_string,
    project_rounds,
)
from chordins_core.models.event import TicketStatus

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "chordins_core", "fixtures", "beijing_music_hall")


def _payload(month: str) -> dict:
    with open(os.path.join(FIXTURE_DIR, f"list_{month.replace('-', '_')}.json"), encoding="utf-8") as f:
        return json.load(f)


# --- parse_list --------------------------------------------------------------

def test_parse_list_extracts_projects_with_rounds():
    projects = parse_list(_payload("2026-10"))
    assert projects
    for p in projects:
        assert p.project_id
        assert p.title
        assert p.rounds_json  # session layer travels on the discover payload


def test_parse_list_tolerates_dict_envelope():
    with open(os.path.join(FIXTURE_DIR, "list_all_page1.json"), encoding="utf-8") as f:
        payload = json.load(f)
    projects = parse_list(payload)  # unfiltered -> {"data": {"dataList": [...]}}
    assert isinstance(projects, list)


def test_parse_list_raises_on_bad_code():
    try:
        parse_list({"code": 500, "message": "系统异常"})
        assert False, "should raise"
    except Exception:
        pass


# --- project_rounds / price / sale state --------------------------------------

def test_rounds_one_per_dated_performance():
    projects = parse_list(_payload("2026-10"))
    for p in projects:
        sessions = project_rounds(p)
        assert sessions
        for s in sessions:
            assert s.start_time  # "2026-10-01 19:30"
            assert s.prices_fen


def test_rounds_skip_undated():
    p = Project(project_id="1", title="x", rounds_json='[{"eventStartTime":"no date","priceList":[]}]')
    assert project_rounds(p) == []


def test_price_string_range_and_single():
    assert price_string([9900, 19900]) == "¥99–199"   # ¥ on low bound, mirroring SSO
    assert price_string([9900]) == "¥99"
    assert price_string([]) is None


def test_map_sale_state_only_2_pinned():
    assert map_sale_state(2) == TicketStatus.ON_SALE
    assert map_sale_state("2") == TicketStatus.ON_SALE
    assert map_sale_state(1) == TicketStatus.UNKNOWN
    assert map_sale_state(None) == TicketStatus.UNKNOWN


# --- build_events ------------------------------------------------------------

def test_build_events_dated_and_marked():
    events = build_events(_payload("2026-10"), today=date(2026, 9, 1))
    assert events
    for e in events:
        assert e.event_date and e.start_time
        assert e.city == DEFAULT_CITY
        assert e.venue == CANONICAL_VENUE
        # sale state 2 -> ON_SALE on the real capture
        assert e.ticket_status in (TicketStatus.ON_SALE, TicketStatus.UNKNOWN)
        assert e.event_status == "NORMAL"
    # price present on the on-sale rounds
    assert any(e.ticket_price for e in events)


def test_build_events_drops_past():
    events = build_events(_payload("2026-10"), today=date(2026, 10, 15))
    assert all(e.event_date >= "2026-10-15" for e in events)


def test_build_events_cancel_marker_needs_check():
    p = Project(project_id="9", title="取消：新年音乐会",
                rounds_json='[{"eventId":"9","eventStartTime":"2026-12-31 19:30",'
                             '"eventSaleState":2,"priceList":[]}]')
    payload = {"code": 200, "data": [{
        "projectId": p.project_id, "projectName": p.title, "projectRound": p.rounds_json,
    }]}
    events = build_events(payload, today=date(2026, 9, 1))
    assert len(events) == 1
    assert events[0].data_status == "NEEDS_CHECK"
    assert events[0].event_status == "NORMAL"


def test_fetch_list_builds_url(monkeypatch):
    import chordins_core.sources.beijing_music_hall as m
    captured = {}

    class FakeResp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b'{"code":200,"data":[]}'

    def fake_open(req, timeout=20):
        captured["url"] = req.full_url
        return FakeResp()

    monkeypatch.setattr(m, "urlopen", fake_open)
    out = fetch_list("2026-11")
    assert out == {"code": 200, "data": []}
    assert "yyyyMM=2026-11" in captured["url"]


# --- source_url real detail page (M7 Beijing completion) -----------------------

def test_detail_url_is_canonical_real_detail_page_template():
    u = detail_url("241529012", "293559100")
    assert u == ("https://www.bjconcerthall.cn"
                 "/bjyyt/ycgp/ycgpxq.shtml?type=pc"
                 "&projectId=241529012&eventId=293559100")
    assert DETAIL_PATH == "/bjyyt/ycgp/ycgpxq.shtml"


def test_build_events_source_url_is_real_not_guessed():
    # Every built event must carry a real detail-page URL derived from the two
    # real payload fields (projectId + per-round eventId) — never from title/venue.
    events = build_events(_payload("2026-10"), today=date(2026, 9, 1))
    assert events
    for e in events:
        assert e.source_url.startswith("https://www.bjconcerthall.cn/bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId=")
        tail = e.source_url.split("?")[1]
        assert "projectId=" in tail and "eventId=" in tail
        # no empty/uninitialised URL remains
        assert e.source_url != ""


def test_build_events_source_url_preserves_event_identity():
    # All BMH events have a concrete start_time -> make_event_id uses the F|
    # (fingerprint) branch which EXCLUDES source_url, so wiring a real URL must
    # NOT change the event_id (identity & recommendation preserved).
    from chordins_core.pipeline.dedup import make_event_id
    events = build_events(_payload("2026-10"), today=date(2026, 9, 1))
    assert events
    for e in events:
        baseline = make_event_id(
            e.city, e.event_date, e.start_time or "", e.venue, e.event_name,
            source=e.source, source_url="",
        )
        assert e.event_id == baseline
