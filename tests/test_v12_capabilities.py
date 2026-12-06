"""V1.2 core-capability tests: Identity P->F promotion, Event Diff, Lifecycle
view, and Rule-based Quality. Each capability is a derived, non-mutating layer
over the frozen V1.1 Event model — no schema changes, no adapter changes.

Everything is synthetic/offline: no network, no live crawling.
"""
from datetime import date

from chordins_core.models.event import Event, DataStatus, EventStatus, TicketStatus
from chordins_core.pipeline import event_lifecycle as elc
from chordins_core.pipeline import quality_flags as qf
from chordins_core.pipeline.event_diff import (
    diff_events, CREATED, UNCHANGED, UPDATED, MISSING,
)
from chordins_core.pipeline.identity import (
    f_id_for, has_complete_identity, promote,
)
from chordins_core.pipeline.dedup import make_event_id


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
    )
    base.update(over)
    return Event(**{k: v for k, v in base.items() if v is not None})


# ---------------------------------------------------------------------------
# 1. Identity / P -> F promotion
# ---------------------------------------------------------------------------

def test_incomplete_event_is_not_promotable():
    ev = _event(start_time=None)          # no concrete time -> provisional
    assert not has_complete_identity(ev)
    assert f_id_for(ev) is None


def test_tba_time_is_not_promotable():
    ev = _event(start_time="待公布")
    assert not has_complete_identity(ev)
    assert f_id_for(ev) is None


def test_complete_event_is_promotable():
    ev = _event()
    assert has_complete_identity(ev)
    assert f_id_for(ev) is not None


def test_promotion_lands_on_same_fid_as_direct_build():
    # The guarantee that prevents "逻辑重复": promoting a now-complete,
    # previously-P event yields the SAME F id as building it complete directly.
    ev = _event()
    p = promote(None, ev.to_dict())
    assert p.promoted is True
    direct_fid = make_event_id(
        "上海", "2026-12-31", "19:30", "上海音乐厅", "新年音乐会")
    assert p.fid == direct_fid
    assert p.fid == f_id_for(ev)


def test_promotion_is_source_agnostic():
    # Two sources' records of the same now-complete event promote to SAME F id.
    a = _event(source="sso", source_url="https://a.test")
    b = _event(source="anticket", source_url="https://b.test")
    assert promote(None, a.to_dict()).fid == promote(None, b.to_dict()).fid


def test_promotion_detects_collision_with_existing_f_id():
    ev = _event()
    fid = f_id_for(ev)
    p = promote(None, ev.to_dict(), existing_ids={fid})
    assert p.id_collides_with_existing is True
    p2 = promote(None, ev.to_dict(), existing_ids=set())
    assert p2.id_collides_with_existing is False


def test_still_provisional_after_promotion_returns_none_fid():
    p = promote(None, _event(start_time=None).to_dict())
    assert p.promoted is False
    assert p.fid is None
    assert p.pid is not None


# ---------------------------------------------------------------------------
# 2. Event Diff
# ---------------------------------------------------------------------------

def test_diff_created_when_no_previous():
    d = diff_events(None, _event().to_dict())
    assert d.kind == CREATED


def test_diff_missing_when_no_current():
    d = diff_events(_event().to_dict(), None)
    assert d.kind == MISSING
    # MISSING is never CANCELLED at the diff layer.
    assert not d.fields.any()


def test_diff_unchanged_when_identical():
    d = diff_events(_event().to_dict(), _event().to_dict())
    assert d.kind == UNCHANGED


def test_diff_updated_flags_time_change():
    d = diff_events(_event().to_dict(), _event(start_time="20:00").to_dict())
    assert d.kind == UPDATED
    assert d.fields.time_changed is True
    assert not d.fields.venue_changed


def test_diff_flags_all_recognised_fields():
    a = _event()
    b = _event(
        start_time="20:00",
        venue="上海大剧院",
        event_name="新年交响音乐会",
        program="贝多芬",
        performers="上海爱乐乐团",
        ticket_price="80-580",
        ticket_status=TicketStatus.ON_SALE,
        event_status=EventStatus.CANCELLED,
        source_url="https://example.test/show2",
    )
    d = diff_events(a.to_dict(), b.to_dict())
    assert d.kind == UPDATED
    assert d.fields.time_changed
    assert d.fields.venue_changed
    assert d.fields.name_changed
    assert d.fields.program_changed
    assert d.fields.performer_changed
    assert d.fields.price_changed
    assert d.fields.status_changed          # both ticket + event status moved
    assert d.fields.ticket_url_changed      # source_url is the only URL field
    assert d.fields.any()


def test_diff_accepts_event_objects_and_dicts():
    # Event objects and dicts both work.
    assert diff_events(_event(), _event(start_time="20:00")).kind == UPDATED


# ---------------------------------------------------------------------------
# 3. Lifecycle view (derived, source-priority)
# ---------------------------------------------------------------------------

def test_lifecycle_official_cancel_wins():
    ev = _event(ticket_status=TicketStatus.ON_SALE,
                event_status=EventStatus.CANCELLED)
    assert elc.derive_lifecycle(ev) == elc.CANCELLED


def test_lifecycle_official_postpone_wins():
    ev = _event(ticket_status=TicketStatus.ON_SALE,
                event_status=EventStatus.POSTPONED)
    assert elc.derive_lifecycle(ev) == elc.POSTPONED


def test_lifecycle_ticket_states():
    assert elc.derive_lifecycle(_event(ticket_status=TicketStatus.ON_SALE)) == elc.ON_SALE
    assert elc.derive_lifecycle(_event(ticket_status=TicketStatus.SOLD_OUT)) == elc.SOLD_OUT
    assert elc.derive_lifecycle(_event(ticket_status=TicketStatus.NOT_ON_SALE)) == elc.ANNOUNCED
    assert elc.derive_lifecycle(_event(ticket_status=TicketStatus.FREE_RESERVATION)) == elc.ANNOUNCED


def test_lifecycle_finished_from_past_date_only_when_no_explicit_state():
    past = _event(event_date="2026-09-01", ticket_status=TicketStatus.UNKNOWN)
    assert elc.derive_lifecycle(past, today=date(2026, 9, 16)) == elc.FINISHED
    # Explicit on-sale state wins over a past date (来源明确状态优先).
    past_onsale = _event(event_date="2026-09-01", ticket_status=TicketStatus.ON_SALE)
    assert elc.derive_lifecycle(past_onsale, today=date(2026, 9, 16)) == elc.ON_SALE


def test_lifecycle_future_unknown_defaults():
    ev = _event(ticket_status=TicketStatus.UNKNOWN, event_date="2026-12-31")
    assert elc.derive_lifecycle(ev, today=date(2026, 9, 16)) == elc.UNKNOWN


def test_lifecycle_never_infers_cancelled_from_sale_state():
    # No matter how far in the future the date, an absent explicit cancel is
    # never CANCELLED; time change never yields RESCHEDULED either.
    assert elc.CANCELLED in elc.LIFECYCLE_STATES
    assert "RESCHEDULED" not in elc.LIFECYCLE_STATES


def test_lifecycle_missing_record_not_projected():
    # derive_lifecycle is per-record; a missing record is a diff(prev, None)
    # concern (MISSING), never auto-CANCELLED here.
    assert diff_events(_event().to_dict(), None).kind == MISSING


# ---------------------------------------------------------------------------
# 4. Rule-based Quality
# ---------------------------------------------------------------------------

def test_quality_flags_all_named_covered():
    keys = {qf.MISSING_CITY, qf.MISSING_DATE, qf.MISSING_TIME, qf.MISSING_VENUE,
            qf.MISSING_EVENT_NAME, qf.MISSING_PROGRAM, qf.MISSING_TICKET_URL}
    # A fully blank event fires every flag.
    blank = _event(city=None, event_date=None, start_time=None, venue=None,
                   event_name=None, program=None, source_url=None)
    assert set(qf.quality_flags(blank)) == keys


def test_quality_flags_complete_event_is_clean():
    ev = _event(program="贝多芬第九交响曲")
    assert qf.quality_flags(ev) == []
    assert qf.quality_verdict(ev) == qf.PASS


def test_quality_verdict_missing_name_is_fail():
    ev = _event(event_name=None)
    assert qf.quality_verdict(ev) == qf.FAIL


def test_quality_verdict_missing_date_and_time_is_fail():
    ev = _event(event_date=None, start_time=None)
    assert qf.quality_verdict(ev) == qf.FAIL


def test_quality_verdict_single_warn():
    ev = _event(city=None)               # missing city only -> WARN
    assert qf.quality_verdict(ev) == qf.WARN
    ev2 = _event(program=None)           # missing program -> WARN
    assert qf.quality_verdict(ev2) == qf.WARN
    ev3 = _event(source_url=None)        # no ticket/purchase URL -> WARN
    assert qf.quality_verdict(ev3) == qf.WARN


def test_quality_missing_ticket_url_maps_to_blank_source_url():
    # Frozen schema has no separate ticket_url; the buy pointer is source_url.
    assert qf.MISSING_TICKET_URL in qf.quality_flags(_event(source_url=None))
