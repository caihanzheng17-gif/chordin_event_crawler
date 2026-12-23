"""Xinghai Concert Hall (星海音乐厅) adapter tests.

Fixture-driven, no network. Fixtures are real HTTP responses captured from
www.concerthall.com.cn (cmpappkey=XHwebsite) — a classical symphony (#21945),
a chamber/民乐 soloist (#22012), and a non-classical pop piano (#21886), each
with its schedule dates and per-date session rows. These cover discovery,
detail, session->Event, classification, venue/hall identity, ticket status,
price, event-id stability, and cross-source dedup against a GSO event.
"""
import copy
import json
import os
from datetime import date

from chordins_core.models.event import DataStatus, Event, EventStatus, MusicScope, TicketStatus
from chordins_core.pipeline.dedup import is_probable_duplicate, make_event_id
from chordins_core.sources.xinghai import (
    CANONICAL_VENUE,
    CITY,
    SOURCE_NAME,
    XinghaiError,
    build_events,
    crawl_program,
    discover,
    map_ticket_status,
    parse_cast_list,
    parse_detail,
    parse_program_info,
    parse_price_range,
    parse_schedule_dates,
    parse_sessions,
)

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "xinghai")

# (program_id, session date) captured live for the three fixture programs.
CLASSICAL = "21945"     # 杨洋演绎莫扎特 — 交响乐
CHAMBER = "22012"       # 李江智子琵琶独奏音乐会 — 民乐
POP = "21886"           # Pianoboy 高至豪 流行钢琴音乐会 — non-classical


def _load(name):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as handle:
        return json.load(handle)


def _detail(pid):
    return _load(f"detail_{pid}.json")


def _sessions(pid):
    day = _load(f"scheduledates_{pid}.json")["data"][0]
    return _load(f"sessions_{pid}_{day}.json")


def _session_rows(pid):
    return _sessions(pid)["data"]


# --------------------------------------------------------------------------- #
# 1. Discovery
# --------------------------------------------------------------------------- #
def test_discovery_parses_programs_and_fields():
    # Reference date before the discovery list's programme window (earliest
    # start 2026-04-23, known 2026-09-30 programme) so the full captured list —
    # not just the still-future tail — is parsed; the live list is 60.
    programs = discover(_load("discovery.json"), today=date(2026, 9, 1))
    assert len(programs) >= 50          # the live list is 60
    by_id = {p.program_id: p for p in programs}
    assert CLASSICAL in by_id and CHAMBER in by_id and POP in by_id
    p = by_id[CLASSICAL]
    assert p.title == "杨洋演绎莫扎特"
    assert p.venue == CANONICAL_VENUE          # 星海音乐厅
    assert p.venue_hall == "交响乐演奏大厅"
    assert p.city == CITY                       # 广州
    assert p.start_time.startswith("2026-09-30")


def test_discovery_filters_past_programs():
    # With a cutoff after the programme's start the row is dropped.
    before = len(discover(_load("discovery.json"), today=date(2026, 8, 1)))
    after = len(discover(_load("discovery.json"), today=date(2027, 8, 1)))
    assert after <= before
    # A specific stale sale leftover (2026-08-15) disappears after its date.
    gone = [p for p in discover(_load("discovery.json"), today=date(2026, 8, 16))
            if p.program_id == "21974"]
    assert gone == []


def test_discovery_handles_non_classical_mix():
    # FIRM `today` so the test is not date-sensitive: the POP programme (#21886)
    # starts 2026-10-16, and an implicit date.today() on/after that date would
    # drop it as stale -> StopIteration. A cutoff before the fixture window's
    # programmes (earliest 2026-09-30, same stable reference as the sibling
    # discovery test) keeps the target record in the future deterministically.
    # The business intent (POP has category=None, so classification is delegated
    # to classify.py, not the raw category field) is unchanged.
    programs = discover(_load("discovery.json"), today=date(2026, 9, 1))
    pop = next(p for p in programs if p.program_id == POP)
    # category is not a reliable classical filter (POP has category=None) —
    # classification is delegated to classify.py, not the raw category field.
    assert pop.title == "「复刻回忆」Pianoboy高至豪流行钢琴音乐会"


# --------------------------------------------------------------------------- #
# 2. Detail
# --------------------------------------------------------------------------- #
def test_parse_detail_fields():
    d = parse_detail(_detail(CLASSICAL))
    assert d.program_id == CLASSICAL
    assert d.title == "杨洋演绎莫扎特"
    assert d.venue == CANONICAL_VENUE
    assert d.venue_hall == "交响乐演奏大厅"
    assert d.city == CITY
    assert d.start_time == "2026-09-30 20:00:00"


def test_parse_detail_missing_object_raises():
    import pytest
    with pytest.raises(XinghaiError):
        parse_detail({"errcode": "0000", "data": []})


# --------------------------------------------------------------------------- #
# 3. Program -> Session -> Event
# --------------------------------------------------------------------------- #
def _build(pid):
    return build_events(_detail(pid), _session_rows(pid))


def test_build_single_event_per_session():
    for pid in (CLASSICAL, CHAMBER, POP):
        events = _build(pid)
        assert len(events) == 1            # each captured programme is single-date
        e = events[0]
        assert isinstance(e, Event)
        assert e.venue == CANONICAL_VENUE
        assert e.source == SOURCE_NAME
        assert e.event_id and len(e.event_id) == 16


def test_one_session_one_event_multi_date():
    # Two distinct real session rows (different dates) -> exactly two Events
    # with distinct F-IDs; they are never collapsed into one Event.
    a = _session_rows(CLASSICAL)[0]
    b = copy.deepcopy(a)
    b["playDate"] = "2026-10-01"      # a different (hypothetical) performance date
    b["playTime"] = "2026-10-01 20:00:00"
    b["id"] = a["id"] + 1
    events = build_events(_detail(CLASSICAL), [a, b])
    assert len(events) == 2
    assert events[0].event_date != events[1].event_date
    assert events[0].event_id != events[1].event_id


def test_empty_sessions_still_emits_event():
    # A programme not yet on sale (no session rows) must not be silently dropped.
    events = build_events(_detail(CLASSICAL), [])
    assert len(events) == 1
    assert events[0].event_date == "2026-09-30"
    assert events[0].ticket_status == TicketStatus.UNKNOWN


# --------------------------------------------------------------------------- #
# 4. One Session = one Event + 5. Event-id stability
# --------------------------------------------------------------------------- #
def test_event_id_stable_and_distinct():
    ev_a = _build(CLASSICAL)[0]
    ev_b = _build(CLASSICAL)[0]
    assert ev_a.event_id == ev_b.event_id          # same raw -> same F-ID

    # Different programme (different title) -> different F-ID.
    chamber = _build(CHAMBER)[0]
    assert ev_a.event_id != chamber.event_id


def test_event_id_is_canonical_fingerprint():
    e = _build(CLASSICAL)[0]
    expected = make_event_id(
        e.city or "", e.event_date or "", e.start_time or "",
        e.venue or "", e.event_name or "",
    )
    assert e.event_id == expected
    assert e.event_id != CLASSICAL      # never the raw program id


# --------------------------------------------------------------------------- #
# 6. Venue identity (星海音乐厅 must NOT become 星海 + 音乐厅)
# --------------------------------------------------------------------------- #
def test_venue_identity_preserved():
    for pid in (CLASSICAL, CHAMBER, POP):
        e = _build(pid)[0]
        assert e.venue == "星海音乐厅", f"venue wrong for {pid}"
        # The generic hall-split must never have chopped the venue name.
        assert e.venue != "星海"
        assert e.venue_hall != "音乐厅"
    assert _build(CLASSICAL)[0].venue_hall == "交响乐演奏大厅"
    assert _build(CHAMBER)[0].venue_hall == "室内乐演奏厅"


# --------------------------------------------------------------------------- #
# 7. Classification (delegated to existing classify.py)
# --------------------------------------------------------------------------- #
def test_classical_symphony_classified_classical():
    assert _build(CLASSICAL)[0].music_scope == MusicScope.CLASSICAL


def test_chamber_soloist_classified_classical():
    assert _build(CHAMBER)[0].music_scope == MusicScope.CLASSICAL


def test_non_classical_not_misclassified_classical():
    scope = _build(POP)[0].music_scope
    assert scope != MusicScope.CLASSICAL      # MIXED or NON_CLASSICAL both fine
    assert scope in MusicScope.ALL


# --------------------------------------------------------------------------- #
# 8. Cast parsing (conductor / soloists / performers)
# --------------------------------------------------------------------------- #
def test_cast_parsing_classical():
    e = _build(CLASSICAL)[0]
    assert e.conductor == "杨洋"
    # soloists are the instrument-labelled players, labels stripped (陈擎 etc.).
    assert e.soloists == "陈擎；杨天明；马科；黄一翀"
    assert e.performers == "广州交响乐团"


def test_cast_parsing_clean_no_metadata_leak():
    e = _build(CHAMBER)[0]
    # Metadata (主办/时间/地点/票价/演出曲目/prose) must never leak into cast fields.
    for field in (e.performers or "", e.soloists or "", e.conductor or ""):
        for token in ("主办", "时间：", "地点：", "票价", "演出曲目", "购票", "温馨提示"):
            assert token not in field
    assert "李江智子" in (e.soloists or "")
    assert e.performers == "广东民族乐团"


# --------------------------------------------------------------------------- #
# 9. Ticket status (evidence-first, no availableNum==0 heuristic)
# --------------------------------------------------------------------------- #
def test_ticket_status_on_sale_from_allowbuy():
    for pid in (CLASSICAL, CHAMBER, POP):
        assert map_ticket_status(_session_rows(pid)[0]) == TicketStatus.ON_SALE


def test_ticket_status_not_inferred_from_available_num():
    # availableNum==0 alone must NOT become SOLD_OUT.
    row = copy.deepcopy(_session_rows(CLASSICAL)[0])
    row["availableNum"] = 0
    assert map_ticket_status(row) != TicketStatus.SOLD_OUT


def test_ticket_status_sold_out_marker():
    row = copy.deepcopy(_session_rows(CLASSICAL)[0])
    row["allowBuy"] = "N"
    row["usedStatusMsg"] = "已售罄"
    assert map_ticket_status(row) == TicketStatus.SOLD_OUT


def test_ticket_status_unknown_conservative():
    row = copy.deepcopy(_session_rows(CLASSICAL)[0])
    row["allowBuy"] = "N"
    row["usedStatusMsg"] = None
    row["usedStatusCode"] = "whatever"
    assert map_ticket_status(row) == TicketStatus.UNKNOWN


# --------------------------------------------------------------------------- #
# 10. Price
# --------------------------------------------------------------------------- #
def test_price_range_and_single():
    assert parse_price_range(_detail(CLASSICAL)["data"]) == "¥80–380"
    assert parse_price_range(_detail(CHAMBER)["data"]) == "¥99"
    assert parse_price_range(_detail(POP)["data"]) == "¥180–980"
    assert parse_price_range({}) is None


# --------------------------------------------------------------------------- #
# 11. source_url (SPA buy route, no ticket_url field)
# --------------------------------------------------------------------------- #
def test_source_url_buy_route():
    assert _build(CLASSICAL)[0].source_url == (
        "https://www.concerthall.com.cn/xinghaiconcert/#/ticket/detail/21945"
    )
    assert _build(CHAMBER)[0].source_url.endswith("/22012")


# --------------------------------------------------------------------------- #
# 12. data_status / VERIFIED
# --------------------------------------------------------------------------- #
def test_data_status_verified_for_complete():
    for pid in (CLASSICAL, CHAMBER, POP):
        assert _build(pid)[0].data_status == DataStatus.VERIFIED


# --------------------------------------------------------------------------- #
# 13. Schedule dates + sessions parsing
# --------------------------------------------------------------------------- #
def test_schedule_dates_parse():
    sd = parse_schedule_dates(_load("scheduledates_21945.json"))
    assert sd.temporary_error is False
    assert sd.dates == ["2026-09-30"]
    assert parse_schedule_dates({"errcode": "1125"}).temporary_error is True


def test_sessions_parse():
    rows = parse_sessions(_sessions(CLASSICAL))
    assert len(rows) == 1
    assert rows[0]["playDate"] == "2026-09-30"
    assert rows[0]["allowBuy"] == "Y"


def test_program_info_clean():
    pi = parse_program_info(_detail(CLASSICAL)["data"].get("programInfo"))
    assert pi is not None and "莫扎特" in pi
    assert "<" not in pi   # HTML stripped


# --------------------------------------------------------------------------- #
# 14. crawl_program (offline, monkeypatched fetchers)
# --------------------------------------------------------------------------- #
def test_crawl_program_flow(monkeypatch):
    seen = {"detail": 0, "dates": 0, "sessions": 0}

    def fake_fetch_detail(pid):
        seen["detail"] += 1
        return _detail(pid)

    def fake_fetch_schedule_dates(pid):
        seen["dates"] += 1
        return parse_schedule_dates(_load(f"scheduledates_{pid}.json"))

    def fake_fetch_sessions(pid, day):
        seen["sessions"] += 1
        return _session_rows(pid)

    monkeypatch.setattr("chordins_core.sources.xinghai.fetch_detail", fake_fetch_detail)
    monkeypatch.setattr("chordins_core.sources.xinghai.fetch_schedule_dates", fake_fetch_schedule_dates)
    monkeypatch.setattr("chordins_core.sources.xinghai.fetch_sessions", fake_fetch_sessions)

    from chordins_core.sources.xinghai import DiscoveredProgram
    prog = DiscoveredProgram(program_id=CLASSICAL, title="杨洋演绎莫扎特")
    events = crawl_program(prog)
    assert len(events) == 1
    assert seen["detail"] == 1 and seen["dates"] == 1 and seen["sessions"] == 1
    assert events[0].venue == CANONICAL_VENUE


# --------------------------------------------------------------------------- #
# 15. No Event schema additions (venue/hall are the only street identity fields)
# --------------------------------------------------------------------------- #
def test_no_new_event_attributes():
    e = _build(CLASSICAL)[0]
    # The adapter reuses the fixed 20-field Event shape; nothing extra.
    assert set(e.to_dict().keys()) == {
        "id", "event_id", "event_name", "music_scope", "event_date", "start_time",
        "city", "venue", "venue_hall", "performers", "conductor", "soloists",
        "program", "ticket_price", "ticket_status", "event_status", "data_status",
        "source", "source_url", "last_updated",
    }


# --------------------------------------------------------------------------- #
# 16. Cross-source dedup vs GSO (no dedup.py modification)
# --------------------------------------------------------------------------- #
def _gso_event(**overrides):
    # A synthetic GSO-derived Event (WordPress source) for the same concert:
    # 2026-09-30 20:00 星海音乐厅 杨洋演绎莫扎特 — the GSO season concert #2.
    base = _build(CLASSICAL)[0]
    gso_title = overrides.pop("event_name", "杨洋演绎莫扎特")
    return {
        "event_date": overrides.pop("event_date", base.event_date),
        "start_time": overrides.pop("start_time", base.start_time),
        "city": overrides.pop("city", "广州"),
        "venue": overrides.pop("venue", base.venue),
        "event_name": gso_title,
        "performers": overrides.pop("performers", "广州交响乐团"),
        "program": overrides.pop("program", base.program or ""),
    }


def test_cross_source_dedup_same_concert_positive():
    xh = _build(CLASSICAL)[0]
    gso = _gso_event()
    # Same slot + same programme/ensemble corroboration -> probable duplicate.
    assert is_probable_duplicate(
        xh.to_dict(),
        {**gso, "event_id": "gso"+gso["event_name"]},
    ) is True


def test_cross_source_dedup_different_concert_negative():
    xh = _build(CLASSICAL)[0]
    # Different event, same city/venue/date: 天空之城 anime concert that night.
    gso = _gso_event(event_name="天空之城动漫经典音乐作品浪漫音乐会",
                     performers="爱乐汇轻音乐团")
    assert is_probable_duplicate(
        xh.to_dict(),
        {**gso, "event_id": "gso"+gso["event_name"]},
    ) is False


def test_cross_source_dedup_different_date_negative():
    xh = _build(CLASSICAL)[0]
    gso = _gso_event(event_date="2026-10-01")
    assert is_probable_duplicate(xh.to_dict(), gso) is False
