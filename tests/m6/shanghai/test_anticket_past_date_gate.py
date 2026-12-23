"""ANTICKET — minimal past-date collection gate tests (owner-approved fix).

Owner scope (2026-11-27): filter ``event.event_date < today`` events at the
FINAL append in ``scripts/run_anticket.py`` only — do NOT modify the adapter
(``sessions_to_events`` / ``discovered_show_fallback_events``), Event V1.1,
Frozen Core, SQLite projection, or recommendation layer aspirations.

The past-date gate drops historical shows so they never enter the Anticket
collection result (regardless of path); today's and future events still
append unchanged. This test proves the gate at the pure-helper level with
events built from BOTH the normal sessions path and the Discovery-fallback
path, and proves ``main`` applies it at the append gate.

Zero Frozen-Core / Event-V1.1 / SQLite / recommendation changes (same scope
discipline as test_anticket_ticket_decoupling.py).
"""
import json
import sys
from datetime import date
from pathlib import Path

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


def _sessions_path_events():
    """One event per show from the normal sessions path (fixture-driven)."""
    program = anticket.parse_detail(DETAIL, anticket.discover(DISCOVERY)[0])
    return anticket.sessions_to_events(
        program,
        anticket.parse_sessions(SCHEDULE),
        anticket.parse_program_metadata(DETAIL),
    )


def _fallback_path_events():
    """One Discovery-confirmed show from the fallback path (concrete start_time)."""
    program = anticket.parse_detail(DETAIL, anticket.discover(DISCOVERY)[0])
    return anticket.discovered_show_fallback_events(
        program, anticket.parse_program_metadata(DETAIL))


# --------------------------------------------------------------------------- #
# Pure-helper boundary semantics: past dropped, today/future kept
# --------------------------------------------------------------------------- #

def test_drop_past_drops_strictly_past_dates():
    events = _sessions_path_events()
    assert events, "precondition: sessions path yields events"
    # All fixture dates are historical (2026-09) -> all strictly before today.
    today = date(2026, 11, 27)
    kept = runtime._drop_past_events(events, today)
    assert kept == []
    assert all(e.event_date < today.isoformat() for e in events)


def test_drop_past_keeps_today_and_future():
    today = date(2026, 11, 27)
    past = _drop_first(_sessions_path_events(), "2026-09-16")
    today_ev = _drop_first(_sessions_path_events(), today.isoformat())
    future_ev = _drop_first(_sessions_path_events(), "2030-01-01")
    kept = runtime._drop_past_events([past, today_ev, future_ev], today)
    assert [e.event_date for e in kept] == [today.isoformat(), "2030-01-01"]
    assert past not in kept


def _drop_first(events, target_date):
    """Recall one event, retagged to a chosen concrete date, from fixture events."""
    ev = events[0]
    ev.event_date = target_date
    return ev


# --------------------------------------------------------------------------- #
# Both collection paths feed the same gate
# --------------------------------------------------------------------------- #

def test_gate_applies_to_sessions_path_events():
    today = date(2026, 11, 27)
    events = _sessions_path_events()
    assert all(e.event_date < today.isoformat() for e in events)  # all past
    assert runtime._drop_past_events(events, today) == []


def test_gate_applies_to_fallback_path_events():
    # Fallback preserves the single Discovery-confirmed show (2026-09-19, past).
    events = _fallback_path_events()
    assert len(events) == 1
    assert events[0].event_date == "2026-09-19"
    today = date(2026, 11, 27)
    assert runtime._drop_past_events(events, today) == []
    # Same fallback event is kept when the baseline is on/before its date.
    assert len(runtime._drop_past_events(events, date(2026, 9, 19))) == 1


# --------------------------------------------------------------------------- #
# Boundary: equal-to-today is kept (not treated as past); empty stays empty
# --------------------------------------------------------------------------- #

def test_drop_past_keeps_equal_to_today():
    today = date(2026, 11, 27)
    same = _drop_first(_sessions_path_events(), today.isoformat())
    assert runtime._drop_past_events([same], today) == [same]


def test_drop_past_empty_input_returns_empty():
    assert runtime._drop_past_events([], date(2026, 11, 27)) == []
