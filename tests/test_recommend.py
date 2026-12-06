"""Batch 4 Recommendability Layer tests.

V1 gate: is_recommendable = VERIFIED AND CLASSICAL. program/performers are NOT
part of the recommendation gate (only is_info_rich reads them).
"""
from chordins_core.models.event import DataStatus, Event, MusicScope, TicketStatus
from chordins_core.pipeline.recommend import is_info_rich, is_recommendable


def _verified_event(music_scope=MusicScope.CLASSICAL, **overrides) -> Event:
    """A valid Event with every VERIFIED requirement satisfied."""
    event = Event(
        event_name="贝多芬交响曲音乐会",
        music_scope=music_scope,
        event_date="2026-09-18",
        start_time="19:30",
        city="上海",
        venue="捷豹上海交响音乐厅",
        source="sso",
    )
    event.data_status = DataStatus.VERIFIED
    for key, value in overrides.items():
        setattr(event, key, value)
    return event


# --- Positive ---------------------------------------------------------------

def test_verified_classical_is_recommendable():
    assert is_recommendable(_verified_event()) is True


# --- Negative: scope / data_status -----------------------------------------

def test_verified_mixed_is_not_recommendable():
    assert is_recommendable(_verified_event(MusicScope.MIXED)) is False


def test_verified_non_classical_is_not_recommendable():
    assert is_recommendable(_verified_event(MusicScope.NON_CLASSICAL)) is False


def test_needs_check_classical_is_not_recommendable():
    event = _verified_event()
    event.data_status = DataStatus.NEEDS_CHECK
    assert is_recommendable(event) is False


def test_archived_classical_is_not_recommendable():
    event = _verified_event()
    event.data_status = DataStatus.ARCHIVED
    assert is_recommendable(event) is False


def test_rejected_classical_is_not_recommendable():
    event = _verified_event()
    event.data_status = DataStatus.REJECTED
    assert is_recommendable(event) is False


# --- Missing-info boundaries (program/performers are NOT a gate) -----------

def test_verified_classical_program_none_is_recommendable():
    event = _verified_event(program=None)
    assert event.program is None
    assert is_recommendable(event) is True


def test_verified_classical_performers_none_is_recommendable():
    event = _verified_event(performers=None)
    assert event.performers is None
    assert is_recommendable(event) is True


def test_verified_classical_both_none_is_recommendable():
    event = _verified_event(program=None, performers=None)
    assert event.program is None and event.performers is None
    assert is_recommendable(event) is True


def test_recommendable_does_not_mutate_event():
    event = _verified_event(program=None, performers=None)
    before = (event.program, event.performers, event.data_status)
    is_recommendable(event)
    after = (event.program, event.performers, event.data_status)
    assert before == after


# --- info_rich (descriptive only, not a gate) -------------------------------

def test_info_rich_program_present():
    assert is_info_rich(_verified_event(program="贝多芬第五交响曲")) is True


def test_info_rich_performers_present():
    assert is_info_rich(_verified_event(performers="上海交响乐团")) is True


def test_info_rich_both_missing_is_false():
    event = _verified_event(program=None, performers=None)
    assert is_info_rich(event) is False


def test_info_rich_not_a_recommendation_gate():
    # both missing -> not info-rich but STILL recommendable
    event = _verified_event(program=None, performers=None)
    assert is_info_rich(event) is False
    assert is_recommendable(event) is True
