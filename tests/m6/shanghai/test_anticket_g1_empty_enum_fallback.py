"""ANTICKET — G1 empty-session-enum controlled fallback reachability tests (M7-D).

Owner-approved minimal change (M7-D): in ``_collect_events_real``, when
``fetch_session_dates`` returns a clean empty list, re-request sessions AT the
Discovery ``startTime`` and keep the ONE Discovery-confirmed show ONLY when that
explicit request actually returns business-code 1125. Every other outcome
produces NO Event:

  * clean empty return              -> no Event (no 1125 evidence, R8);
  * a different business code       -> no Event (not a 1125 trigger);
  * a non-Anticket transport error  -> no Event (never blanket-fallback);
  * 00:00:00 placeholder startTime  -> no Event (R7, always rejected);
  * missing / malformed startTime   -> no Event (no fabricated show).

When the trigger DOES fire, exactly ONE Event @ Discovery startTime is generated
with ticket_status=UNKNOWN (never upgraded), and no multi-day duplicates are
invented. The existing per-date 1125 fallback (non-empty session enum) and the
normal per-session path are unchanged.

Zero Frozen-Core / Event-V1.1 / M4 / recommendation / ``sources.anticket.py``
changes. Tests drive the real ``_collect_events_real`` with injected fetch seams
(no network), mirroring ``test_anticket_ticket_decoupling.py``.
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


DETAIL = _load("anticket_detail.json")
ERROR1125 = _load("anticket_error.json")  # {"errcode":"1125","msg":...}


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


def _collect_empty_enum(monkeypatch, start_time, sessions_behavior, dates=None):
    """Drive ``_collect_events_real`` with a chosen session-date enum outcome.

    ``dates`` defaults to a clean-empty enum (the G1 path). Pass non-empty
    dates to exercise the G2 / per-date path instead.
    """
    monkeypatch.setattr(
        anticket, "fetch_discovery",
        lambda: _single_program_payload(start_time))
    monkeypatch.setattr(anticket, "fetch_detail", lambda pid: DETAIL)
    enum = dates if dates is not None else {"errcode": "0000", "data": []}
    monkeypatch.setattr(anticket, "fetch_session_dates", lambda pid: enum)
    monkeypatch.setattr(anticket, "fetch_sessions", sessions_behavior)
    return runtime._collect_events_real(limit=None)


# --------------------------------------------------------------------------- #
# Recheck seams — each selects one explicit outcome for the empty-enum recheck.
# --------------------------------------------------------------------------- #

def _raise1125(pid, date):
    raise anticket.AnticketError(
        "Anticket business code '1125': 业务系统繁忙")


def _payload1125(pid, date):
    # Real-backend contract: fetch_sessions RETURNS the raw 1125 payload (it
    # does NOT raise); the business-code check happens in parse_sessions. This
    # seam mirrors the live ``listScheduleByDate`` behaviour.
    return {"errcode": "1125", "msg": "业务系统繁忙，请稍后重试！", "data": None,
            "success": False}


def _raise_other_code(pid, date):
    raise anticket.AnticketError("Anticket business code '9500': 其他业务错误")


def _raise_transport(pid, date):
    # A transport failure is ALSO wrapped into AnticketError but carries NO
    # business code — must NOT be treated as a 1125 trigger.
    raise anticket.AnticketError("request failed for listScheduleByDate: boom")


def _raise_unhandled(pid, date):
    raise RuntimeError("unexpected non-Anticket fault")


def _normal_empty(pid, date):
    return {"errcode": "0000", "data": []}


# --------------------------------------------------------------------------- #
# G1 hit: concrete Discovery time + empty enum + explicit 1125 -> ONE Event
# --------------------------------------------------------------------------- #

def test_g1_concrete_time_empty_enum_1125_keeps_one_event(monkeypatch):
    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, "2027-01-30 19:30:00", _raise1125)
    assert failures == []
    assert len(fallbacks) == 1 and fallbacks[0][2] == 1
    assert len(events) == 1
    ev = events[0]
    # Discovery startTime -> Event V1.1 date + start_time (the one named show).
    assert ev.event_date == "2027-01-30"
    assert ev.start_time == "19:30"
    assert ev.data_status == DataStatus.VERIFIED
    assert ev.ticket_status == TicketStatus.UNKNOWN


def test_g1_fallback_ticket_status_always_unknown(monkeypatch):
    events, _, _ = _collect_empty_enum(monkeypatch, "2027-01-30 19:30:00",
                                       _raise1125)
    assert len(events) == 1
    assert events[0].ticket_status == TicketStatus.UNKNOWN
    assert events[0].ticket_status not in (
        TicketStatus.ON_SALE, TicketStatus.SOLD_OUT,
        TicketStatus.NOT_ON_SALE, TicketStatus.CLOSED)


def test_g1_payload1125_real_backend_contract_keeps_one_event(monkeypatch):
    # Live backend fidelity: fetch_sessions returns the raw 1125 payload; the
    # fallback must STILL trigger via parse_sessions' business-code check.
    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, "2027-01-30 19:30:00", _payload1125)
    assert failures == []
    assert len(fallbacks) == 1 and fallbacks[0][2] == 1
    assert len(events) == 1
    ev = events[0]
    assert ev.event_date == "2027-01-30"
    assert ev.start_time == "19:30"
    assert ev.data_status == DataStatus.VERIFIED
    assert ev.ticket_status == TicketStatus.UNKNOWN


# --------------------------------------------------------------------------- #
# No 1125 evidence -> NO Event (R8 / strict trigger)
# --------------------------------------------------------------------------- #

def test_g1_empty_enum_normal_empty_return_zero_events(monkeypatch):
    # Empty enum + explicit re-request returns a clean empty payload -> no Event.
    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, "2027-01-30 19:30:00", _normal_empty)
    assert events == []
    # Not a hard network failure, just an honest skip (no 1125 evidence).
    assert failures == []
    assert fallbacks == []


def test_g1_empty_enum_other_business_code_zero_events(monkeypatch):
    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, "2027-01-30 19:30:00", _raise_other_code)
    assert events == []
    assert failures == []
    assert fallbacks == []


def test_g1_empty_enum_transport_error_zero_events(monkeypatch):
    # A transport AnticketError (no business code) must NOT be misread as 1125.
    # Any non-1125 recheck outcome (clean empty, other code, transport) simply
    # yields no Event and no fallback — a quiet, honest skip (no 1125 evidence).
    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, "2027-01-30 19:30:00", _raise_transport)
    assert events == []
    assert fallbacks == []
    assert failures == []


def test_g1_empty_enum_unexpected_fault_recorded_failure(monkeypatch):
    # A non-AnticketError during recheck propagates -> honest program failure.
    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, "2027-01-30 19:30:00", _raise_unhandled)
    assert events == []
    assert fallbacks == []
    assert len(failures) == 1


# --------------------------------------------------------------------------- #
# Placeholder / missing startTime -> NO Event (R7, no fabrication)
# --------------------------------------------------------------------------- #

def test_g1_placeholder_0000_time_zero_events(monkeypatch):
    # 00:00:00 placeholder startTime is always rejected -> no recheck, no Event.
    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, "2027-01-30 00:00:00", _raise1125)
    assert events == []
    assert failures == []
    assert fallbacks == []


def test_g1_missing_start_time_zero_events(monkeypatch):
    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, None, _raise1125)
    assert events == []
    assert failures == []
    assert fallbacks == []


def test_g1_blank_start_time_zero_events(monkeypatch):
    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, "", _raise1125)
    assert events == []
    assert failures == []
    assert fallbacks == []


# --------------------------------------------------------------------------- #
# ONE Event @ Discovery startTime only — no multi-day duplicates
# --------------------------------------------------------------------------- #

def test_g1_only_one_event_no_multiday_duplicate(monkeypatch):
    # even if the recheck somehow returned multiple sessions, the G1 path only
    # preserves the ONE Discovery-confirmed show via the fallback -> exactly 1.
    def many_sessions(pid, date):
        return {"errcode": "0000", "data": [
            {"date": "2027-01-30", "playTime": "19:30"},
            {"date": "2027-01-31", "playTime": "19:30"},
        ]}

    # The recheck returns a clean (non-1125) payload -> no fallback -> 0 events.
    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, "2027-01-30 19:30:00", many_sessions)
    assert events == []
    assert failures == []
    assert fallbacks == []
    # With an actual 1125 the fallback still yields exactly ONE event.
    events2, _, fb2 = _collect_empty_enum(
        monkeypatch, "2027-01-30 19:30:00", _raise1125)
    assert len(events2) == 1
    assert fb2[0][2] == 1


# --------------------------------------------------------------------------- #
# Existing paths stay untouched — per-date 1125 fallback & healthy sessions
# --------------------------------------------------------------------------- #

def test_per_date_1125_fallback_unchanged(monkeypatch):
    # Non-empty session enum + per-date 1125 -> existing per-date fallback keeps
    # one Discovery show (this is the G2 path, unchanged).
    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, "2027-02-08 19:30:00", _raise1125,
        dates={"errcode": "0000", "data": ["2027-02-08", "2027-02-09"]})
    assert failures == []
    assert len(fallbacks) == 1
    assert len(events) == 1
    assert events[0].ticket_status == TicketStatus.UNKNOWN


def test_g2_session_dates_path_unaffected(monkeypatch):
    # Known G2-like case: real session dates present -> per-date loop runs and a
    # per-date 1125 triggers the EXISTING fallback (a single Discovery show).
    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, "2026-09-19 19:30:00", _raise1125,
        dates={"errcode": "0000", "data": ["2026-09-19"]})
    assert failures == []
    assert len(fallbacks) == 1
    assert len(events) == 1


def test_normal_session_path_unaffected(monkeypatch):
    # Healthy session path (non-empty enum, healthy per-date sessions) -> full
    # per-show events, unchanged semantics.
    def healthy_sessions(pid, date):
        return {"errcode": "0000", "data": [
            {"date": str(date), "playTime": "19:30", "venueName": "大剧场",
             "allowBuy": True, "sessionKey": f"{pid}-{date}"},
        ]}

    events, failures, fallbacks = _collect_empty_enum(
        monkeypatch, "2027-01-30 19:30:00", healthy_sessions,
        dates={"errcode": "0000", "data": ["2027-01-30"]})
    assert failures == [] and fallbacks == []
    assert len(events) == 1
    assert events[0].ticket_status == TicketStatus.ON_SALE


# --------------------------------------------------------------------------- #
# Helper unit checks
# --------------------------------------------------------------------------- #

def test_anticket_business_code_extraction():
    err = anticket.AnticketError("Anticket business code '1125': 忙")
    assert runtime._anticket_business_code(err) == "1125"
    transport = anticket.AnticketError("request failed for x: boom")
    assert runtime._anticket_business_code(transport) is None
    assert runtime._anticket_business_code(RuntimeError("nope")) is None


def test_discovery_start_datetime_placeholder_and_concrete():
    from datetime import datetime as _dt
    assert runtime._discovery_start_datetime("2027-01-30 00:00:00") is None
    assert runtime._discovery_start_datetime(None) is None
    assert runtime._discovery_start_datetime("") is None
    parsed = runtime._discovery_start_datetime("2027-01-30 19:30:00")
    assert parsed == _dt(2027, 1, 30, 19, 30)
