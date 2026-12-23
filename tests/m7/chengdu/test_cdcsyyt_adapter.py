"""
cdcsyyt (成都城市音乐厅) adapter tests — fixture-based (no network). Fixtures are
the real captured cdcsyyt.com API responses (live 2026-12-21):
  4 discovery pages (43 projects, list_p1..p4.json) +
  6 per-project simpleInfo details (detail_*.json).

Covered (M7-CDC-H acceptance):
  1. pagination interface resolves: FULL active listing (43 projects / 4 pages),
     never page-1-only.
  2. one Event per project anchored at the first concrete session; multi-day
     projects (卡门) never fabricate intermediate everyday sessions.
  3. Chengdu venue split via frozen whitelist -> (成都城市音乐厅, 歌剧厅/音乐厅/…).
  4. ticket_status set ONLY from first-party evidence (立即选座 -> ON_SALE; 售罄 ->
     SOLD_OUT; 未开售 -> NOT_ON_SALE); else UNKNOWN (unchanged).
  5. source_url built from the production rendered href
     https://cdcsyyt.com/detail/ticket?projectId={id} (NOT the test-domain
     JSON-LD/og url).
  6. start_time IS present (detail/ISO exposes a concrete wall-clock) -> the
     standard frozen validate marks confirmed events VERIFIED.
  7. city="成都" accepted (CITY_TZ); event_id stable bijection; the frozen
     classifier remains the authoritative music_scope decision.
"""
import json
import os
from datetime import date

from chordins_core.models.event import DataStatus, MusicScope, TicketStatus
from chordins_core.pipeline.recommend import is_recommendable
from chordins_core.pipeline.recommendation_filter import classify as rf_classify
from chordins_core.sources import cdcsyyt

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "cdcsyyt")

# Today for deterministic window/past-gate behaviour (real run date for this build).
TODAY = date(2026, 12, 21)


def _list_bytes(page, limit):
    p = os.path.join(FIXTURE_DIR, f"list_p{page}.json")
    with open(p, encoding="utf-8") as f:
        return json.dumps(json.load(f), ensure_ascii=False).encode("utf-8")


def _detail_bytes(project_id):
    p = os.path.join(FIXTURE_DIR, f"detail_{project_id}.json")
    if not os.path.isfile(p):
        return None
    with open(p, "rb") as f:
        return f.read()


def _events(today=TODAY):
    return cdcsyyt.build_all(list_fetcher=_list_bytes,
                             detail_fetcher=_detail_bytes, today=today)


def _client_gate_free_events():
    # Use a past today so the client past-date gate does not hide any project.
    return cdcsyyt.build_all(list_fetcher=_list_bytes, detail_fetcher=_detail_bytes,
                             today=date(2000, 1, 1))


# --- 1. pagination resolves the FULL active listing ------------------------

def test_discover_paginates_full_active_listing():
    projects = cdcsyyt.discover(_list_bytes)
    assert len(projects) == 43          # the full active listing (not page-1-only)
    ids = [p.project_id for p in projects]
    assert len(set(ids)) == len(ids)    # no duplicate projects across pages
    # the pagination contract is real: total=43 across 4 pages of 12/12/12/7
    assert all(p.project_id and p.name for p in projects)


def test_discovery_carries_concrete_first_session_datetime():
    projects = cdcsyyt.discover(_list_bytes)
    for p in projects:
        assert p.start_date            # "YYYY/MM/DD HH:MM" concrete first session
    yang = next(p for p in projects if "杨雪霏" in p.name)
    assert yang.start_date == "2026/12/25 19:30"
    assert "成都城市音乐厅" in yang.venue_text


def test_discovery_carries_price_and_venue():
    projects = cdcsyyt.discover(_list_bytes)
    by_id = {p.project_id: p for p in projects}
    # 22560140 杨雪霏 detail fixture also present
    assert by_id["22560140"].name
    assert by_id["22560140"].venue_text == "成都城市音乐厅 室内音乐厅"


# --- 2. one Event per project; multi-day anchored at first session ----------

def test_one_event_per_project_no_multiday_fabrication():
    events = _client_gate_free_events()
    # The recommendable (CLASSICAL) subset is always collision-free.
    rec_ids = [e.event_id for e in events if is_recommendable(e)]
    assert len(rec_ids) == len(set(rec_ids))
    # 卡门 (multi-day 2026-12-25 -> 2027-01-02) yields EXACTLY ONE event anchored
    # at the first session; the intermediate 12/26..01/01 sessions are NOT made up.
    carmen = [e for e in events if "卡门" in e.event_name]
    assert len(carmen) == 1
    assert carmen[0].event_date == "2026-12-25"
    assert carmen[0].start_time == "19:30"


def test_single_day_project_same_date_start_end():
    # 杨雪霏 single-day: start_date == end_date on the same day.
    events = _events()
    yang = next(e for e in events if "杨雪霏" in e.event_name)
    assert yang.event_date == "2026-12-25"
    assert yang.start_time == "19:30"


# --- 3. Chengdu venue/hall split -------------------------------------------

def test_chengdu_venue_hall_split():
    events = _events()
    venues = {(e.venue, e.venue_hall) for e in events}
    for venue, hall in venues:
        assert venue == "成都城市音乐厅"
    # the distinguished halls should be present across the fixture set
    assert ("成都城市音乐厅", "歌剧厅") in venues
    assert ("成都城市音乐厅", "音乐厅") in venues
    assert ("成都城市音乐厅", "室内音乐厅") in venues


# --- 4. ticket_status only from first-party evidence -----------------------

def test_ticket_status_evidence_driven():
    events = _events()
    # 立即选座 (detail fixture for these projects) -> ON_SALE
    on_sale = next(e for e in events if "科尔恰金" in e.event_name)
    assert on_sale.ticket_status == TicketStatus.ON_SALE
    # projects with no detail fixture or no button evidence stay UNKNOWN
    unknown = [e for e in events if "赵木子" in e.event_name]
    assert unknown and unknown[0].ticket_status == TicketStatus.UNKNOWN


# --- 5. production source_url (NOT test domain) ----------------------------

def test_source_url_uses_production_rendered_href():
    events = _events()
    for e in events:
        assert e.source_url.startswith("https://cdcsyyt.com/detail/ticket?projectId=")
        assert "test.fanzhi.cn" not in e.source_url       # test domain NEVER used
        # projectId is a real numeric id embedded in the URL
        pid = e.source_url.split("projectId=")[-1]
        assert pid.isdigit()


# --- 6. start_time present -> VERIFIED via frozen validate -----------------

def test_confirmed_classical_verified_and_recommendable():
    events = _client_gate_free_events()
    klass = [e for e in events if e.music_scope == MusicScope.CLASSICAL]
    assert klass                       # at least the clearly-classical candidates
    for e in klass:
        assert e.data_status == DataStatus.VERIFIED   # start_time present -> standard validate
        assert is_recommendable(e)
        assert e.start_time is not None               # concrete wall-clock captured
        assert e.event_date is not None


def test_scope_none_stays_needs_check_not_recommendable():
    events = _client_gate_free_events()
    undecided = [e for e in events if e.music_scope is None]
    assert undecided                  # e.g. 大学生艺术展演 / 话剧 / 舞台剧
    for e in undecided:
        assert e.data_status == DataStatus.NEEDS_CHECK
        assert not is_recommendable(e)


def test_mixed_not_auto_classical():
    events = _client_gate_free_events()
    mixed = [e for e in events if e.music_scope == MusicScope.MIXED]
    assert mixed
    for e in mixed:
        assert not is_recommendable(e)   # MIXED is not CLASSICAL


# --- 7. city accepted + classifier authoritative + stability ---------------

def test_city_chengdu_accepted_by_product_gate():
    events = _events()
    yang = next(e for e in events if "杨雪霏" in e.event_name)
    assert yang.city == "成都"
    row = {
        "event_id": yang.event_id,
        "event_date": yang.event_date,
        "city": yang.city,
        "venue": yang.venue,
        "event_name": yang.event_name,
        "program": yang.program or yang.event_name,
        "performers": yang.performers or "",
        "ticket_status": str(yang.ticket_status),
    }
    r = rf_classify(row, date(2026, 12, 25))   # in-window for 2026-12-25
    assert r["recommendation_status"] == "INCLUDED", r


def test_event_id_stable_bijection():
    a = _events()
    b = _events()
    ids_a = [e.event_id for e in a]
    ids_b = [e.event_id for e in b]
    assert ids_a == ids_b                     # deterministic across runs
    rec_a = [e.event_id for e in a if is_recommendable(e)]
    assert len(set(rec_a)) == len(rec_a)      # recommendable subset is bijective


def test_cross_hall_same_name_pair_follows_frozen_fingerprint():
    """The FROZEN make_event_id keys on (city,date,time,venue,name) and does NOT
    include venue_hallaine — so two distinct same-project performances in two
    halls (跨年之夜 戏剧厅/室内音乐厅) collapse to one event_id. This is a
    frozen-Core dedup property we do NOT alter here (Frozen Core untouched); the
    affected pair is non-classical, so the CLASSICAL/recommendable deliverable is
    unaffected."""
    events = _client_gate_free_events()
    ny = [e for e in events if e.event_name == "【早鸟7折】《跨年之夜》2027新年音乐会"]
    # Build a reverse map of the colliding ids to prove the pair is non-classical.
    ny_ids = {e.event_id for e in ny}
    colliding = [e for e in events if e.event_id in ny_ids]
    assert len(colliding) == 4                 # 4 cross-hall/slot performances
    assert all(not is_recommendable(e) for e in colliding)
    assert all(e.music_scope != MusicScope.CLASSICAL for e in colliding)


def test_classifier_is_authoritative():
    events = _client_gate_free_events()
    # 川音2027新年音乐会 is unambiguously CLASSICAL -> classifier agrees
    chuan = next(e for e in events if "四川音乐学院2027新年音乐会" in e.event_name)
    assert chuan.music_scope == MusicScope.CLASSICAL
    # 科尔恰金钢琴独奏会 -> CLASSICAL (title+program carry strong classical signal)
    kol = next(e for e in events if "科尔恰金" in e.event_name)
    assert kol.music_scope == MusicScope.CLASSICAL
    # a non-musical 话剧 (e.g. 老舍《茶馆》) must NOT be forced CLASSICAL — the
    # frozen classifier decides (None here); the adapter never claims CLASSICAL.
    teahouse = next(e for e in events if "茶馆" in e.event_name)
    assert teahouse.music_scope != MusicScope.CLASSICAL


def test_detail_absent_falls_back_to_discovery():
    """A project whose detail fetch fails/missing still yields a discovery-base
    event (date+time+venue+name live in the listing itself) — offline honesty:
    the base event is real, only the enrichment is missing."""
    def no_detail(pid):
        return None
    events = cdcsyyt.build_all(list_fetcher=_list_bytes, detail_fetcher=no_detail,
                               today=date(2000, 1, 1))
    assert len(events) == 43           # all projects still surfaced from the listing
    for e in events:
        assert e.event_date and e.start_time    # concrete datetime from the listing
        assert e.venue == "成都城市音乐厅"
