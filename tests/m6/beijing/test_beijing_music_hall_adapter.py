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
    extract_program,
    fetch_list,
    fetch_project_detail,
    map_sale_state,
    parse_list,
    price_string,
    project_rounds,
)
from chordins_core.models.event import TicketStatus

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "beijing_music_hall")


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


# --- programme evidence (Task C: 北京三源 program 证据补齐) ---------------------

def test_extract_program_isolates_qu_mu_block():
    # Real layout: 【重要提示】 + 【发票说明】 marketing/notice first, then
    # 【曲目介绍】 programme, then 【阵容介绍】 cast bios (bios mention 爵士).
    intro = (
        "<p>【重要提示】请提前到场</p>"
        "<p>【发票说明】请开具发票</p>"
        "<p>《某某音乐会》</p>"
        "<p>【曲目介绍】春节序曲 李焕之 曲；胡桃夹子组曲 柴可夫斯基 曲</p>"
        "<p>【阵容介绍】指挥李伯威，乐团曲目还包括爵士乐。</p>"
    )
    prog = extract_program(intro)
    assert "李焕之" in prog and "柴可夫斯基" in prog
    # cast bio (with 爵士) must be cut off so classical classification is not
    # polluted into MIXED.
    assert "爵士" not in prog
    assert "重要提示" not in prog


def test_extract_program_empty_when_no_programme():
    assert extract_program(None) == ""
    assert extract_program("") == ""
    assert extract_program("<p>仅活动介绍，无曲目</p>") == ""


def test_extract_program_handles_bare_qu_mu_cnso_heading():
    # CNSO-season pages write a plain "曲目" section header (no brackets), with
    # the "演出曲目及顺序以现场为准" footer AFTER the programme and 【阵容介绍】 after.
    intro = (
        "<p>【重要提示】请提前到场</p>"
        "<p>本场演出1.2米以下儿童谢绝入场</p>"
        "<p>曲目</p>"
        "<p>瓦格纳 前奏曲与“爱之死”</p>"
        "<p>柴可夫斯基《罗密欧与朱丽叶》幻想序曲</p>"
        "<p>*演出曲目及顺序以现场为准</p>"
        "<p>【阵容介绍】乐团拥有宽广的曲目视野</p>"
    )
    prog = extract_program(intro)
    assert "瓦格纳" in prog and "柴可夫斯基" in prog
    # footer + cast bios excluded; bare-word bios must not be taken as heading
    assert "演出曲目及顺序以现场为准" not in prog
    assert "阵容介绍" not in prog


def test_build_events_program_fetch_restores_classical():
    from chordins_core.pipeline import classify

    p = Project(
        project_id="240870038", title="《拉德斯基进行时》北京音乐厅新年音乐会",
        rounds_json='[{"eventId":"123","eventStartTime":"2026-12-31 19:30",'
                    '"eventSaleState":2,"priceList":[]}]',
    )
    payload = {"code": 200, "data": [{
        "projectId": p.project_id, "projectName": p.title, "projectRound": p.rounds_json,
    }]}

    def fake_fetch(project_id):
        assert project_id == "240870038"
        return "<p>【曲目介绍】金色年华圆舞曲 肖斯塔科维奇 曲；闲聊波尔卡 施特劳斯 曲</p>"

    events = build_events(payload, today=date(2026, 9, 1), program_fetch=fake_fetch)
    assert len(events) == 1
    assert events[0].event_name == p.title
    # programme evidence restored -> CLASSICAL even though title is generic.
    assert events[0].music_scope == "CLASSICAL"


def test_build_events_program_fetch_failure_falls_back_title_only():
    # A failed detail fetch must not crash nor fabricate: falls back to the
    # same title-only classification as program_fetch=None.
    p = Project(
        project_id="1", title="新年音乐会",
        rounds_json='[{"eventId":"1","eventStartTime":"2026-12-31 19:30",'
                    '"eventSaleState":2,"priceList":[]}]',
    )
    payload = {"code": 200, "data": [{
        "projectId": p.project_id, "projectName": p.title, "projectRound": p.rounds_json,
    }]}

    def broken_fetch(project_id):
        raise RuntimeError("network down")

    from chordins_core.pipeline import classify
    ev = build_events(payload, today=date(2026, 9, 1), program_fetch=broken_fetch)
    assert len(ev) == 1
    assert ev[0].music_scope == classify.classify(
        program_text="", performer_text="", title_text=p.title,
    )
    assert ev[0].event_id  # identity intact


def test_fetch_project_detail_best_effort_none_on_error(monkeypatch):
    import chordins_core.sources.beijing_music_hall as m

    def boom(path, params=None, timeout=20):
        raise m.BeijingMusicHallError("down")

    monkeypatch.setattr(m, "_get", boom)
    assert fetch_project_detail("123") is None


def test_fetch_project_detail_extracts_intro(monkeypatch):
    import chordins_core.sources.beijing_music_hall as m

    def fake_get(path, params=None, timeout=20):
        assert path == m.DETAIL_API_PATH
        assert params == {"projectId": "240870038"}
        return {"code": 200, "data": {"projectIntroduce": "<p>【曲目介绍】正文</p>"}}

    monkeypatch.setattr(m, "_get", fake_get)
    out = fetch_project_detail("240870038")
    assert out == "<p>【曲目介绍】正文</p>"
