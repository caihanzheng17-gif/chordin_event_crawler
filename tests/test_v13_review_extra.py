"""V1.3 independent review tests (Qwen) — priorities, immutability, properties.

These tests lock properties DP's suite does not directly pin:

  * lifecycle priorities — CANCELLED not overridden by a past date, POSTPONED
    not overridden by an old date, SOLD_OUT/CLOSED never become CANCELLED,
    same-day && missing-date are never FINISHED — asserted across the V1.3
    transition/lifecycle layer.
  * snapshot/failure semantics — a single MISSING fetch neither cancels nor
    flips freshness to STALE; a FAILED fetch never degrades a known state.
  * dedup determinism — repeat evaluation is identical; different start_time /
    venue are never collapsed; a date-shift signals POSTPONED (not CREATED)
    while dedup alone reports UNIQUE (read-only, no identity manufactured).
  * quality immutability — assess() never mutates the event.

Read-only; only new test file, no frozen / DP-production / existing-test edits.
"""
from datetime import date

from chordins_core.models.event import Event, EventStatus, TicketStatus
from chordins_core.pipeline import dedup_resolution as dres
from chordins_core.pipeline import event_transition as et
from chordins_core.pipeline import freshness as fr
from chordins_core.pipeline import lifecycle_v13 as l13
from chordins_core.pipeline import quality_v13 as q13

TODAY = date(2026, 9, 16)


def _ev(**over):
    base = dict(
        event_name="新年音乐会",
        event_date="2026-12-31",
        start_time="19:30",
        city="上海",
        venue="上海音乐厅",
        program="贝多芬第九交响曲",
        performers="上海爱乐乐团",
        ticket_status=TicketStatus.NOT_ON_SALE,
        event_status=EventStatus.NORMAL,
        source="sso",
        source_url="https://sso.test/show",
        last_updated="2026-09-15T10:00:00+00:00",
    )
    base.update(over)
    return Event(**{k: v for k, v in base.items() if v is not None})


# ---------------------------------------------------------------------------
# Lifecycle priorities (from the V1.3 module perspective)
# ---------------------------------------------------------------------------

def test_cancel_not_overridden_by_past_date():
    # CANCELLED + a past date must still be CANCELLED (date FINISHED inference
    # is subordinate to the explicit source signal).
    e = _ev(event_status=EventStatus.CANCELLED, event_date="2026-09-01")
    assert l13.resolve(None, e, today=TODAY).state == "CANCELLED"
    # First-seen transition is CREATED (there is no prior to transition from);
    # the cancellation still surfaces on the derived state, never lost to the
    # past date, and quality blocks publication.
    t = et.transitions(None, e.to_dict(), today=TODAY)
    assert t.to_state == "CANCELLED"        # cancel visible on the state
    assert t.to_state != "FINISHED"         # past date did not override it
    assert q13.assess(e, today=TODAY).publishable is False


def test_postponed_not_overridden_by_old_date():
    e = _ev(event_status=EventStatus.POSTPONED, event_date="2026-01-01")
    assert l13.resolve(None, e, today=TODAY).state == "POSTPONED"
    a = q13.assess(e, today=TODAY)
    assert q13.BLOCKED_POSTPONED in a.blockers


def test_sold_out_never_cancelled_across_layers():
    e = _ev(ticket_status=TicketStatus.SOLD_OUT)
    assert l13.resolve(None, e, today=TODAY).state == "SOLD_OUT"
    t = et.transitions(_ev(), e.to_dict(), today=TODAY)
    assert t.resolution == et.SOLD_OUT
    assert t.resolution != et.CANCELLED
    a = q13.assess(e, today=TODAY)
    assert a.publishable is True            # sold out is listable, not cancelled


def test_closed_never_cancelled():
    e = _ev(ticket_status=TicketStatus.CLOSED)
    t = et.transitions(_ev(), e.to_dict(), today=TODAY)
    assert t.resolution == et.CLOSED
    assert t.resolution != et.CANCELLED


def test_same_day_never_finished():
    same = _ev(event_date="2026-09-16", ticket_status=TicketStatus.UNKNOWN)
    assert l13.resolve(None, same, today=TODAY).state != "FINISHED"
    assert et.transitions(None, same.to_dict(), today=TODAY).to_state != "FINISHED"


def test_missing_date_never_finished():
    undated = _ev(event_date=None, ticket_status=TicketStatus.UNKNOWN)
    assert l13.resolve(None, undated, today=TODAY).state != "FINISHED"


# ---------------------------------------------------------------------------
# Snapshot / failure semantics
# ---------------------------------------------------------------------------

def test_single_miss_does_not_flip_freshness_to_stale():
    prev = _ev(last_updated="2026-09-15T10:00:00+00:00")
    assert fr.freshness(prev, TODAY).verdict == fr.FRESH
    l13.resolve(prev, None, fetch=l13.FetchOutcome.MISSING)
    assert fr.freshness(prev, TODAY).verdict == fr.FRESH


def test_failed_fetch_never_degrades_known_state_to_unknown():
    prev = _ev(ticket_status=TicketStatus.ON_SALE)
    r = l13.resolve(prev, None, fetch=l13.FetchOutcome.FAILED)
    assert r.state == "ON_SALE"
    assert r.state != "UNKNOWN"
    assert r.preserved is True


def test_lifecycle_result_is_immutable():
    r = l13.resolve(None, _ev(), today=TODAY)
    import dataclasses
    assert dataclasses.is_dataclass(r) and r.__dataclass_params__.frozen


# ---------------------------------------------------------------------------
# Dedup determinism & non-collision
# ---------------------------------------------------------------------------

def test_dedup_repeat_evaluation_is_stable():
    known = [_ev(), _ev(event_name="另一场音乐会", city="北京", venue="国家大剧院")]
    cand = _ev().to_dict()
    r1 = dres.resolve(cand, known)
    assert dres.resolve(cand, known) == r1       # idempotent


def test_dedup_different_start_time_not_merged():
    r = dres.resolve(_ev(start_time="20:00").to_dict(), [_ev(start_time="19:30")])
    assert r.reason == dres.UNIQUE


def test_dedup_different_venue_not_merged():
    r = dres.resolve(_ev(venue="上海大剧院").to_dict(), [_ev(venue="上海音乐厅")])
    assert r.reason == dres.UNIQUE


def test_dedup_undated_never_forced_into_match():
    # H3 (frozen): an undated event has no concrete slot and is never merged.
    undated = _ev(event_date=None)
    r = dres.resolve(undated.to_dict(), [_ev()])
    assert r.reason == dres.UNIQUE


def test_dedup_date_shift_reports_unique_not_false_exact():
    # A postponement shifts the canonical date => ids differ; dedup_resolution
    # must honestly report UNIQUE (never a false EXACT_MATCH). "No new identity"
    # is guaranteed by routing through the transition layer, which reports
    # POSTPONED (see test_postponed_transition_not_created).
    old = _ev(event_date="2026-12-31")
    postponed = _ev(event_date="2027-01-15", event_status=EventStatus.POSTPONED)
    r = dres.resolve(postponed.to_dict(), [old])
    assert r.reason == dres.UNIQUE
    assert r.reason != dres.EXACT_MATCH


def test_postponed_transition_not_created():
    old = _ev(event_date="2026-12-31")
    postponed = _ev(event_date="2027-01-15", event_status=EventStatus.POSTPONED)
    t = et.transitions(old.to_dict(), postponed.to_dict(), today=TODAY)
    assert t.resolution == et.POSTPONED
    assert t.resolution != et.CREATED


# ---------------------------------------------------------------------------
# Quality immutability & diagnostics
# ---------------------------------------------------------------------------

def test_quality_assess_does_not_mutate_event():
    e = _ev(event_status=EventStatus.CANCELLED, ticket_status=TicketStatus.ON_SALE)
    before = e.to_dict()
    q13.assess(e, today=TODAY)
    assert e.to_dict() == before


def test_quality_probable_duplicate_is_not_merged():
    r = dres.resolve(_ev().to_dict(), [_ev()])
    assert r.probable_duplicate is True
    assert r.merged is False


def test_quality_stale_is_not_cancelled():
    stale = _ev(last_updated="2026-01-01T00:00:00+00:00")
    a = q13.assess(stale, today=TODAY)
    assert q13.CAUTION_STALE in a.cautions
    assert a.publishable is True            # not blocked, not cancelled
    assert a.verdict in ("REVIEW", "OK")    # stale is caution, not a blocker
