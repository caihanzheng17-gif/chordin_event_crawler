"""
njsjy (江苏大剧院) adapter tests — fixture-based (no network). Fixture is the
real captured newOperasDetail discovery response (37 projects, live 2026-12-09).

Covered (R1-B acceptance):
  1. discovery envelope: PageHelper JSON -> Project mapping (location/date/price)
  2. pagination-until-collected (single page here: total 37)
  3. concert-hall scope prefilter (音乐厅) narrows; classifier is still authoritative
  4. single-day guard: multi-day projects never fabricate a misleading event_date
  5. one Event per single-day concert-hall project; venue/hall split via
     frozen split_venue -> (江苏大剧院, 音乐厅)
  6. ticket_status is conservative UNKNOWN (per-scene state not reversed)
  7. start_time is None (discovery has no signature-free wall-clock); per Owner
     "先发现，后完善" (M7-P1-A-R) a confirmed CLASSICAL event is promoted to
     VERIFIED (source-specific) and is recommendable, while start_time/program/
     performers/ticket stay UNKNOWN (nothing fabricated).
  8. city="南京" accepted (R1 CITY_TZ) and event_id stable bijection
"""
import json
import os
from datetime import date

from chordins_core.models.event import DataStatus, MusicScope, TicketStatus
from chordins_core.pipeline.recommend import is_recommendable
from chordins_core.pipeline.recommendation_filter import classify as rf_classify
from chordins_core.sources import njsjy

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "njsjy")

TODAY = date(2026, 11, 16)


def _doc():
    with open(os.path.join(FIXTURE_DIR, "newOperasDetail.json"), encoding="utf-8") as f:
        return json.load(f)


def _fetcher(page, size):
    return json.dumps(_doc(), ensure_ascii=False).encode("utf-8")


def _projects(today=TODAY):
    return njsjy.discover(_fetcher, today=today)


# --- 1 / 2. discovery mapping + pagination --------------------------------

def test_discover_returns_all_projects():
    ps = _projects()
    assert len(ps) == 35  # 37 minus 2 dated pre-window (2026-08/10 digital shows)
    p0 = ps[0]
    assert p0.project_id
    assert p0.name
    assert p0.location
    assert p0.start_date


def test_discover_carry_price_range_fen_to_yuan():
    by_name = {p.name: p for p in _projects()}
    # 孔嘉宁钢琴独奏 80-499 分 -> "0.8-4.99"
    p = next(v for v in by_name.values() if "孔嘉宁" in v.name)
    assert p.price_text == "0.8-4.99"


# --- 3. concert-hall prefilter ---------------------------------------------

def test_concert_hall_prefilter_narrows():
    allp = njsjy.discover(_fetcher, today=date(2000, 1, 1))  # no past gate
    hall = [p for p in allp if njsjy.is_concert_hall(p)]
    non_hall = [p for p in allp if not njsjy.is_concert_hall(p)]
    # 15 concert-hall + 22 other-hall (37 total) in the fixture
    assert len(hall) == 15
    assert len(non_hall) == 22
    # drama/opera/studio projects are NOT concert-hall (they never reach events)
    assert all("音乐厅" in p.location for p in hall)


# --- 5. one event per single-day concert-hall project ----------------------

def test_build_events_concert_hall_only_and_single_day():
    events = njsjy._build_all(njsjy.discover(_fetcher, today=date(2000, 1, 1)),
                              today=date(2000, 1, 1))
    assert len(events) == 15
    for e in events:
        assert e.venue == "江苏大剧院"
        assert e.venue_hall == "音乐厅"
        assert e.city == "南京"
        assert e.event_date is not None
        assert e.source == "njsjy"


def test_multi_day_projects_not_fabricated():
    # 歌舞剧《红楼梦》 is multi-day (12-18~12-27) but NOT concert-hall -> already
    # filtered by scope; call build_project_events directly to prove multi-day
    # guard returns [].
    multi = njsjy.Project(project_id="x", name="跨日项目",
                          location="江苏大剧院--音乐厅",
                          start_date="2026-12-18", end_date="2026-12-27",
                          price_text=None, play_time_min=120)
    assert njsjy.build_project_events(multi, today=date(2026, 1, 1)) == []


# --- 6 / 7. honesty: start_time/ticket stay UNKNOWN, but a confirmed
#          CLASSICAL event is VERIFIED+recommendable (Owner "先发现，后完善") ---

def test_ticket_status_unknown_and_start_time_none():
    """ticket_status and start_time are NEVER fabricated — even for events that
    are now VERIFIED+recommendable, both stay UNKNOWN/None."""
    events = njsjy.build_all_from_fetcher(_fetcher, today=date(2000, 1, 1))
    for e in events:
        assert e.ticket_status == TicketStatus.UNKNOWN
        assert e.start_time is None


def test_confirmed_classical_recommendable_without_start_time():
    """M7-P1-A-R: a real title+date+venue+CLASSICAL event with no signature-free
    start_time is still VERIFIED+recommendable (start_time is supplementable, not
    an authenticity marker). program/performers also stay UNKNOWN."""
    events = njsjy.build_all_from_fetcher(_fetcher, today=date(2000, 1, 1))
    klass = [e for e in events if e.music_scope == MusicScope.CLASSICAL]
    assert klass
    for e in klass:
        assert e.data_status == DataStatus.VERIFIED
        assert is_recommendable(e)
        assert e.start_time is None          # not fabricated (no wall-clock)
        assert e.program == e.event_name     # discovery backfill (no separate programme)
        assert e.performers is None          # not fabricated
        assert e.ticket_status == TicketStatus.UNKNOWN  # not upgraded
        assert e.event_date is not None
        assert e.venue == "江苏大剧院"
        assert e.city == "南京"


def test_unconfirmed_scope_stays_needs_check():
    """An event whose music_scope is NOT classifier-confirmed (None) stays
    NEEDS_CHECK and is NOT recommendable — authenticity/classification is the
    gap, not a supplementable field. This keeps the standard strict."""
    events = njsjy.build_all_from_fetcher(_fetcher, today=date(2000, 1, 1))
    undecided = [e for e in events if e.music_scope is None]
    assert undecided  # e.g. 越剧团 / 龚琳娜 in the fixture
    for e in undecided:
        assert e.data_status == DataStatus.NEEDS_CHECK
        assert not is_recommendable(e)


def test_mixed_not_auto_classical():
    """A MIXED event (流行合唱) may be VERIFIED (authenticity confirmed) but is
    NOT recommendable because it is not CLASSICAL — field-completeness never
    fakes a CLASSICAL classification."""
    events = njsjy.build_all_from_fetcher(_fetcher, today=date(2000, 1, 1))
    mixed = next(e for e in events if e.music_scope == MusicScope.MIXED)
    assert mixed.data_status == DataStatus.VERIFIED  # authenticity confirmed
    assert not is_recommendable(mixed)               # but scope != CLASSICAL
    assert mixed.music_scope == MusicScope.MIXED


def test_later_start_time_enrichment_enters_existing_flow():
    """When a later independent source supplies a concrete start_time for the
    same event, the standard build_event -> validate chain still captures it and
    the event remains VERIFIED with a concrete time — the source-specific
    promotion does NOT block later enrichment nor alter the generic pipeline."""
    from chordins_core.pipeline.build_event import build_event
    from chordins_core.models.raw_candidate import RawCandidate
    enriched = build_event(
        RawCandidate(
            source="njsjy", source_url="https://www.jsartcentre.org",
            raw_title="“乐圣的棱镜”——孔嘉宁钢琴独奏音乐会",
            raw_date_text="2027-03-27 19:30",   # concrete time now available
            raw_venue_text="江苏大剧院--音乐厅",
            raw_program_text="“乐圣的棱镜”——孔嘉宁钢琴独奏音乐会",
            raw_page_content="",
        ),
        city="南京", year_hint=2027,
    )
    assert enriched.data_status == DataStatus.VERIFIED
    assert enriched.start_time == "19:30"          # concrete time captured
    assert is_recommendable(enriched)              # still recommendable


def test_promotion_only_for_confirmed_single_day_concert_hall():
    """The source-specific VERIFIED promotion is scoped to NJSJY's own confirmed
    single-day concert-hall path. A multi-day project is still dropped (returns
    []) and a missing event_date still yields no event — no casual VERIFY."""
    multi = njsjy.Project(project_id="x", name="跨日",
                          location="江苏大剧院--音乐厅",
                          start_date="2026-12-18", end_date="2026-12-27",
                          price_text=None, play_time_min=120)
    assert njsjy.build_project_events(multi, today=date(2026, 1, 1)) == []
    no_date = njsjy.Project(project_id="y", name="无日期",
                            location="江苏大剧院--音乐厅",
                            start_date=None, end_date=None,
                            price_text=None, play_time_min=None)
    assert njsjy.build_project_events(no_date, today=date(2026, 1, 1)) == []


# --- 8. city accepted + recommendability is THE ONLY remaining gate --------

def test_city_nanjing_accepted_by_product_gate():
    """With R1 CITY_TZ extended, a VERIFIED+CLASSICAL row in 南京 passes the
    product filter (INCLUDED in-window). This proves travel window/city are not
    blockers for real njsjy recommendable candidates."""
    from copy import deepcopy
    events = njsjy.build_all_from_fetcher(_fetcher, today=date(2000, 1, 1))
    # Pick the clearly-classical 孔嘉宁 event and simulate a filled start_time
    target = next(e for e in events if "孔嘉宁" in e.event_name)
    row = {
        "event_id": target.event_id,
        "event_date": target.event_date,
        "city": target.city,
        "venue": target.venue,
        "event_name": target.event_name,
        "program": target.event_name,
        "performers": "",
        "ticket_status": "UNKNOWN",
    }
    r = rf_classify(row, date(2027, 3, 22))  # within 30d of 2027-03-27
    assert r["recommendation_status"] == "INCLUDED"


def test_event_id_stable_bijection():
    events_a = njsjy.build_all_from_fetcher(_fetcher, today=date(2000, 1, 1))
    events_b = njsjy.build_all_from_fetcher(_fetcher, today=date(2000, 1, 1))
    ids_a = [e.event_id for e in events_a]
    ids_b = [e.event_id for e in events_b]
    assert ids_a == ids_b
    assert len(set(ids_a)) == len(ids_a)  # no two projects collapse to one id


def test_classifier_scope_authoritative_including_none():
    """The adapter never claims CLASSICAL; the frozen classifier decides, and may
    return None (no classical signal -> NEEDS_CHECK-scope) or MIXED for
    borderline/overlap titles."""
    events = njsjy.build_all_from_fetcher(_fetcher, today=date(2000, 1, 1))
    beethoven = next(e for e in events if "贝多芬" in e.event_name)
    assert beethoven.music_scope == MusicScope.CLASSICAL
    pop_chorus = next(e for e in events if "流行合唱" in e.event_name)
    assert pop_chorus.music_scope == MusicScope.MIXED  # overlap -> review, not auto-CLASSICAL
    yueju = next(e for e in events if "越剧团" in e.event_name)
    assert yueju.music_scope is None  # no classical signal -> no fake CLASSICAL
