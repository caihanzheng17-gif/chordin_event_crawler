"""V1.3 event *transition* tests (pipeline/event_transition.py).

Reconciles two snapshots: diff (frozen event_diff) + lifecycle before/after
(frozen event_lifecycle) into one旁路 resolution. Emphasizes the distinctions
the V1.3 semantics require:

  * MISSING (record absent) -> ABSENT_FROM_FEED, never CANCELLED
  * explicit CANCELLED / POSTPONED -> named resolutions (来源明确优先)
  * SOLD_OUT / CLOSED -> sale states, never cancellation
  * a start_time-only change -> TIME_CHANGED, never RESCHEDULED
  * STALE is never a resolution here

New module, new tests only.
"""
from datetime import date

from chordins_core.models.event import DataStatus, Event, EventStatus, TicketStatus
from chordins_core.pipeline import event_transition as et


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
    )
    base.update(over)
    return Event(**{k: v for k, v in base.items() if v is not None})


TODAY = date(2026, 9, 16)


def test_missing_is_absent_never_cancelled():
    t = et.transitions(_event().to_dict(), None)
    assert t.kind == "MISSING"
    assert t.resolution == et.ABSENT_FROM_FEED
    assert t.missing is True
    assert t.resolution != "CANCELLED"


def test_created():
    t = et.transitions(None, _event().to_dict())
    assert t.kind == "CREATED"
    assert t.resolution == et.CREATED


def test_unchanged_is_resolved():
    t = et.transitions(_event(), _event())
    assert t.kind == "UNCHANGED"
    assert t.resolution == et.RESOLVED


def test_cancelled_explicit():
    t = et.transitions(_event(), _event(event_status=EventStatus.CANCELLED,
                                        ticket_status=TicketStatus.ON_SALE))
    assert t.resolution == et.CANCELLED


def test_postponed_explicit():
    t = et.transitions(_event(), _event(event_status=EventStatus.POSTPONED))
    assert t.resolution == et.POSTPONED


def test_sold_out_is_not_cancellation():
    t = et.transitions(_event(), _event(ticket_status=TicketStatus.SOLD_OUT))
    assert t.resolution == et.SOLD_OUT
    assert t.resolution != et.CANCELLED


def test_closed_is_not_cancellation():
    t = et.transitions(_event(), _event(ticket_status=TicketStatus.CLOSED))
    assert t.resolution == et.CLOSED
    assert t.resolution != et.CANCELLED


def test_on_sale_change():
    t = et.transitions(_event(), _event(ticket_status=TicketStatus.ON_SALE))
    assert t.resolution == et.ON_SALE_CHANGED


def test_time_only_change_is_time_changed_never_rescheduled():
    t = et.transitions(_event(), _event(start_time="20:00"))
    assert t.time_changed is True
    assert t.resolution == et.TIME_CHANGED
    # Never assert a reschedule from a time change alone.
    assert t.resolution != "RESCHEDULED"
    assert t.resolution != et.CANCELLED


def test_stale_is_never_a_resolution():
    # Freshness/STALE is an orthogonal dimension; never a transition resolution.
    from chordins_core.pipeline import freshness as fr
    stale_event = _event(last_updated="2026-01-01T00:00:00+00:00")
    assert fr.freshness(stale_event, TODAY).verdict == fr.STALE
    t = et.transitions(_event(), stale_event)
    assert t.resolution not in (fr.STALE,)


def test_reasons_are_sorted_and_deterministic():
    a = _event()
    b = _event(start_time="20:00", venue="上海大剧院")
    r1 = et.transitions(a, b).reasons
    r2 = et.transitions(a, b).reasons
    assert r1 == r2 == ("time_changed", "venue_changed")
