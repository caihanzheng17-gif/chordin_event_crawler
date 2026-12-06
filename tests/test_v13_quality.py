"""V1.3 *quality advisory* tests (pipeline/quality_v13.py).

Combines the frozen V1.2 quality verdict + lifecycle + freshness into one
publishable/blockers/cautions decision lattice. No numeric score, no Event
fields, deterministic.

Key semantics:
  * quality FAIL -> blocker
  * CANCELLED / POSTPONED -> blocker
  * SOLD_OUT / CLOSED -> NOT a blocker (sale state, still listable)
  * STALE / UNKNOWN freshness -> caution, NOT a blocker
  * publishable == no blockers

New module, new tests only.
"""
from datetime import date

from chordins_core.models.event import DataStatus, Event, EventStatus, TicketStatus
from chordins_core.pipeline import quality_v13 as q13

TODAY = date(2026, 9, 16)


def _event(**over):
    base = dict(
        event_name="新年音乐会",
        event_date="2026-12-31",
        start_time="19:30",
        city="上海",
        venue="上海音乐厅",
        program="贝多芬第九交响曲",
        performers="上海爱乐乐团",
        ticket_price="80-580",
        ticket_status=TicketStatus.NOT_ON_SALE,
        event_status=EventStatus.NORMAL,
        data_status=DataStatus.NEEDS_CHECK,
        source="test",
        source_url="https://example.test/show",
        last_updated="2026-09-15T10:00:00+00:00",
    )
    base.update(over)
    return Event(**{k: v for k, v in base.items() if v is not None})


def test_clean_event_is_publishable():
    a = q13.assess(_event(), today=TODAY)
    assert a.publishable is True
    assert a.blockers == ()
    assert a.verdict == "OK"


def test_missing_event_name_blocks():
    a = q13.assess(_event(event_name=None), today=TODAY)
    assert a.publishable is False
    assert q13.BLOCKED_QUALITY in a.blockers


def test_cancelled_blocks():
    a = q13.assess(_event(event_status=EventStatus.CANCELLED,
                          ticket_status=TicketStatus.ON_SALE), today=TODAY)
    assert a.publishable is False
    assert q13.BLOCKED_CANCELLED in a.blockers


def test_postponed_blocks():
    a = q13.assess(_event(event_status=EventStatus.POSTPONED), today=TODAY)
    assert a.publishable is False
    assert q13.BLOCKED_POSTPONED in a.blockers


def test_sold_out_is_not_a_blocker():
    a = q13.assess(_event(ticket_status=TicketStatus.SOLD_OUT), today=TODAY)
    assert a.publishable is True
    assert q13.CAUTION_SOLD_OUT in a.cautions


def test_closed_is_not_a_blocker():
    a = q13.assess(_event(ticket_status=TicketStatus.CLOSED), today=TODAY)
    assert a.publishable is True
    assert q13.CAUTION_CLOSED in a.cautions


def test_quality_warn_is_caution_not_blocker():
    a = q13.assess(_event(program=None), today=TODAY)
    assert a.publishable is True
    assert q13.CAUTION_QUALITY_WARN in a.cautions


def test_stale_is_caution_not_blocker():
    a = q13.assess(_event(last_updated="2026-01-01T00:00:00+00:00"), today=TODAY)
    assert a.publishable is True
    assert q13.CAUTION_STALE in a.cautions


def test_missing_date_and_time_fails_quality_and_blocks():
    a = q13.assess(_event(event_date=None, start_time=None), today=TODAY)
    assert q13.BLOCKED_QUALITY in a.blockers
    assert a.publishable is False


def test_accepts_dict():
    a = q13.assess(_event().to_dict(), today=TODAY)
    assert a.publishable is True


def test_deterministic():
    e = _event()
    assert q13.assess(e, today=TODAY) == q13.assess(e, today=TODAY)
