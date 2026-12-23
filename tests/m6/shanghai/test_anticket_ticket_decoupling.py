"""ANTICKET — ticket/session-decoupling tests.

Core product principle being enforced (owner decision, 2026-11-27):
  * 先发现，后完善；先确认真实具体场次，再进入事件推荐。
  * If 1125 only blocks the per-show TICKET interface (listScheduleByDate) but
    the concrete show (date/time/venue/hall/city) was already obtained from
    Discovery, do NOT let the ticket outage drop the Event.
  * Non-ticket fields (price/remaining/on-sale/purchase-link) may be absent;
    ticket_status uses the existing UNKNOWN, never guessed.

This exercises:
  1. ticket path healthy  -> full per-show collection (unchanged semantics);
  2. ticket 1125 but show confirmed (Discovery start_time) -> Event preserved,
     ticket_status=UNKNOWN, through the real-mode harness;
  3. no concrete show      -> no fabricated Event;
  4. UNKNOWN is never mislabeled ON_SALE / SOLD_OUT / etc.

It drives the REAL ``scripts/run_anticket.py`` collection functions with
injected fetch seams (no network) — mirroring test_bj_sh_s2_run_sso_offline.py.
Zero Frozen-Core / Event-V1.1 / SQLite-projection / recommendation changes.
"""
import json
import sys
from pathlib import Path

from chordins_core.models.event import DataStatus, TicketStatus
from chordins_core.sources import anticket

SCRIPTS_DIR = Path(__file__).parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR / 'm6' / 'shanghai'))
import run_anticket as runtime  # noqa: E402

FIXTURES = Path(__file__).parents[3] / "chordins_core" / "fixtures" / "anticket"


def _load(name):
    with open(FIXTURES / name, encoding="utf-8") as f:
        return json.load(f)


DISCOVERY = _load("anticket_discovery.json")
DETAIL = _load("anticket_detail.json")
DATES = _load("anticket_schedule_dates.json")
SCHEDULE = _load("anticket_schedule.json")
ERROR1125 = _load("anticket_error.json")  # {"errcode":"1125", ...}


# --------------------------------------------------------------------------- #
# 1) Ticket healthy -> full per-show collection (unchanged)
# --------------------------------------------------------------------------- #

def test_ticket_healthy_full_collection_via_sessions():
    program = anticket.parse_detail(DETAIL, anticket.discover(DISCOVERY)[0])
    events = anticket.sessions_to_events(
        program,
        anticket.parse_sessions(SCHEDULE),
        anticket.parse_program_metadata(DETAIL),
    )
    assert len(events) == 3
    assert all(e.ticket_status in (TicketStatus.ON_SALE, TicketStatus.SOLD_OUT)
               for e in events)


# --------------------------------------------------------------------------- #
# 2) Ticket 1125 but show confirmed -> Event preserved (pure helper)
# --------------------------------------------------------------------------- #

def test_fallback_preserves_confirmed_show():
    program = anticket.parse_detail(DETAIL, anticket.discover(DISCOVERY)[0])
    # Discovery row 22557 carries a concrete start_time "2026-09-19 19:30:00".
    events = anticket.discovered_show_fallback_events(
        program, anticket.parse_program_metadata(DETAIL))
    assert len(events) == 1
    ev = events[0]
    assert ev.event_date == "2026-09-19"
    assert ev.start_time == "19:30"
    assert ev.city == "上海市"
    assert ev.venue == "上海大剧院"
    assert ev.venue_hall == "中剧场"
    # Concrete show confirmed -> VERIFIED (ticket status is independent).
    assert ev.data_status == DataStatus.VERIFIED
    assert ev.ticket_status == TicketStatus.UNKNOWN


def test_fallback_ticket_never_guessed():
    program = anticket.parse_detail(DETAIL, anticket.discover(DISCOVERY)[0])
    ev = anticket.discovered_show_fallback_events(
        program, anticket.parse_program_metadata(DETAIL))[0]
    assert ev.ticket_status == TicketStatus.UNKNOWN
    assert ev.ticket_status not in (TicketStatus.ON_SALE, TicketStatus.SOLD_OUT,
                                    TicketStatus.NOT_ON_SALE, TicketStatus.CLOSED)


# --------------------------------------------------------------------------- #
# 3) No concrete show -> no fabricated Event
# --------------------------------------------------------------------------- #

def test_fallback_no_fabrication_without_show():
    from chordins_core.sources.anticket import DiscoveredProgram
    no_show = DiscoveredProgram(program_id="x", title="无场次", venue="上海大剧院",
                                city="上海市")
    assert anticket.discovered_show_fallback_events(no_show) == []

    blank_show = DiscoveredProgram(program_id="y", title="无",
                                   start_time="", venue="上海大剧院", city="上海市")
    assert anticket.discovered_show_fallback_events(blank_show) == []


# --------------------------------------------------------------------------- #
# 2b + 3b) Harness-level: real-mode collection with an injected 1125 seam
# --------------------------------------------------------------------------- #

def _real_collect_with(monkeypatch, discovery_payload, detail_payload=None,
                       session_dates_payload=None, sessions_payload=None):
    """Drive runtime._collect_events_real with injected fetchers (no network)."""
    monkeypatch.setattr(anticket, "fetch_discovery", lambda: discovery_payload)
    monkeypatch.setattr(
        anticket, "fetch_detail",
        lambda pid: (detail_payload or {}).get(pid))
    monkeypatch.setattr(
        anticket, "fetch_session_dates",
        lambda pid: session_dates_payload or {"errcode": "0000", "data": []})
    monkeypatch.setattr(
        anticket, "fetch_sessions",
        lambda pid, date: sessions_payload or ERROR1125)
    return runtime._collect_events_real(limit=None)


def _single_program_payload(start_time, pid="9999"):
    return {
        "errcode": "0000",
        "data": [{
            "id": pid, "cnName": "巴赫无伴奏小提琴",
            "stadiumName": "上海大剧院", "venueName": "大剧场",
            "startTime": start_time, "stadiumCityName": "上海市",
            "minPrice": 100, "maxPrice": 380,
        }],
    }


def test_real_harness_keeps_show_when_sessions_1125(monkeypatch):
    # Discovery confirms a concrete show; the ticket/session endpoint 1125s.
    events, failures, fallbacks = _real_collect_with(
        monkeypatch,
        _single_program_payload("2026-09-19 19:30:00"),
        detail_payload={"9999": DETAIL},
        session_dates_payload={"errcode": "0000", "data": ["2026-09-19"]},
        sessions_payload=ERROR1125,
    )
    # Program preserved via fallback, not dropped, not a failure.
    assert failures == []
    assert len(fallbacks) == 1 and fallbacks[0][2] == 1
    assert len(events) == 1
    ev = events[0]
    assert ev.event_date == "2026-09-19"
    assert ev.start_time == "19:30"
    assert ev.ticket_status == TicketStatus.UNKNOWN
    assert ev.data_status == DataStatus.VERIFIED


def test_real_harness_no_fabrication_when_show_missing(monkeypatch):
    # Discovery shows a program with NO concrete start_time + sessions 1125
    # -> nothing fabricated, program skipped honestly.
    events, failures, fallbacks = _real_collect_with(
        monkeypatch,
        _single_program_payload(None),
        detail_payload={"9999": DETAIL},
        session_dates_payload={"errcode": "0000", "data": ["2026-09-19"]},
        sessions_payload=ERROR1125,
    )
    assert events == []
    # The fallback path is attempted but finds no concrete show -> no event.
    assert len(fallbacks) == 0 or fallbacks[0][2] == 0
    # Without a concrete show we must NOT mark the program as a hard network
    # failure either; it is just not emitted (no fabricated event).
    assert len(events) == 0


def test_real_harness_sessions_healthy_unchanged(monkeypatch):
    healthy = {"errcode": "0000", "data": [
        {"date": "2026-09-19", "playTime": "19:30", "venueName": "大剧场",
         "allowBuy": True, "sessionKey": "9999-20260919"},
    ]}
    events, failures, fallbacks = _real_collect_with(
        monkeypatch,
        _single_program_payload("2026-09-19 19:30:00"),
        detail_payload={"9999": DETAIL},
        session_dates_payload={"errcode": "0000", "data": ["2026-09-19"]},
        sessions_payload=healthy,
    )
    assert failures == [] and fallbacks == []
    assert len(events) == 1
    assert events[0].ticket_status == TicketStatus.ON_SALE


# --------------------------------------------------------------------------- #
# 4) Offline path (fixture seam) is unchanged: 3 observations / 3 events
# --------------------------------------------------------------------------- #

def test_offline_collect_unchanged_three_events():
    seams = runtime._OfflineFixtures(FIXTURES)
    events = runtime._collect_events(seams, limit=None)
    assert len(events) == 3
    assert all(e.ticket_status in (TicketStatus.ON_SALE, TicketStatus.SOLD_OUT)
               for e in events)
