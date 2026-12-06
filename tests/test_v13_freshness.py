"""V1.3 *freshness* tests (pipeline/freshness.py).

Freshness is an orthogonal dimension to lifecycle:

  * STALE is NEVER a lifecycle state.
  * SOLD_OUT / CANCELLED are never freshness verdicts.
  * last_updated is the preferred anchor; event_date is a weak fallback;
    neither -> UNKNOWN.

New module, new tests only.
"""
from datetime import date

from chordins_core.models.event import DataStatus, Event, EventStatus, TicketStatus
from chordins_core.pipeline import event_lifecycle as elc
from chordins_core.pipeline import freshness as fr

TODAY = date(2026, 9, 16)


def _event(**over):
    base = dict(
        event_name="新年音乐会",
        event_date="2026-12-31",
        start_time="19:30",
        city="上海",
        venue="上海音乐厅",
        ticket_status=TicketStatus.NOT_ON_SALE,
        event_status=EventStatus.NORMAL,
        data_status=DataStatus.NEEDS_CHECK,
        source="test",
        source_url="https://example.test/show",
        last_updated="2026-09-15T10:00:00+00:00",
    )
    base.update(over)
    return Event(**{k: v for k, v in base.items() if v is not None})


def test_recent_last_updated_is_fresh():
    f = fr.freshness(_event(last_updated="2026-09-15T10:00:00+00:00"), TODAY)
    assert f.verdict == fr.FRESH
    assert f.stale is False


def test_old_last_updated_is_stale():
    f = fr.freshness(_event(last_updated="2026-01-01T00:00:00+00:00"), TODAY)
    assert f.verdict == fr.STALE
    assert f.stale is True


def test_freshness_boundary_max_age():
    # Exactly max_age days old is still fresh; one more is stale.
    exactly = fr.freshness(_event(last_updated="2026-08-17T00:00:00+00:00"),
                           TODAY, max_age_days=30)
    assert exactly.verdict == fr.FRESH
    beyond = fr.freshness(_event(last_updated="2026-08-16T00:00:00+00:00"),
                          TODAY, max_age_days=30)
    assert beyond.verdict == fr.STALE


def test_no_anchor_is_unknown():
    f = fr.freshness(_event(last_updated=None, event_date=None), TODAY)
    assert f.verdict == fr.UNKNOWN
    assert f.age_days is None


def test_event_date_fallback_when_no_last_updated():
    # Weak proxy: an upcoming event_date keeps it fresh; a past one is stale.
    upcoming = fr.freshness(_event(last_updated=None, event_date="2026-12-31"),
                            TODAY)
    assert upcoming.verdict == fr.FRESH
    past = fr.freshness(_event(last_updated=None, event_date="2026-01-01"), TODAY)
    assert past.verdict == fr.STALE


def test_stale_is_not_a_lifecycle_state():
    # Orthogonality: STALE is absent from the frozen lifecycle state set, and a
    # stale record is never projected to CANCELLED.
    assert fr.STALE not in elc.LIFECYCLE_STATES
    stale = _event(last_updated="2026-01-01T00:00:00+00:00")
    assert elc.derive_lifecycle(stale, today=TODAY) != elc.CANCELLED


def test_accepts_dict():
    f = fr.freshness(_event(last_updated="2026-01-01T00:00:00+00:00").to_dict(),
                     TODAY)
    assert f.verdict == fr.STALE


def test_deterministic():
    e = _event(last_updated="2026-01-01T00:00:00+00:00")
    assert fr.freshness(e, TODAY) == fr.freshness(e, TODAY)
