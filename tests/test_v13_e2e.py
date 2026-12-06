"""V1.3 E2E capability-chain tests (Qwen independent).

Scenarios chain the V1.3旁路 capabilities (lifecycle_v13.resolve,
event_transition.transitions, dedup_resolution.resolve, freshness.freshness,
quality_v13.assess) over representative *offline, synthetic* event payloads for
Shanghai and Beijing sources. No network, no live crawling, no adapters invoked.

Each scenario asserts the end-to-end semantic V1.3 promises:

  * multi-source same event -> dedup reports an exact/probable match, never a
    fresh UNIQUE that would manufacture a second identity.
  * cancellation / postponement / finished -> correct transition + publication
    blocker; never degraded by date.
  * partial source failure / stale -> prior state preserved, STALE stays a
    freshness caution and is never CANCELLED.
  * status conflict (cancelled but tickets on sale) -> blocked, and the risk is
    surfaced (via the frozen quality.check_event risk layer).

These tests only exercise new/new V1.3+existing frozen modules read-only; no
frozen file, no DP production code, and no existing test is modified.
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
        ticket_price="80-580",
        ticket_status=TicketStatus.NOT_ON_SALE,
        event_status=EventStatus.NORMAL,
        source="sso",
        source_url="https://sso.test/show",
        last_updated="2026-09-15T10:00:00+00:00",
    )
    base.update(over)
    return Event(**{k: v for k, v in base.items() if v is not None})


# ---------------------------------------------------------------------------
# Multi-source same event: dedup reconciles, orchestration would not duplicate
# ---------------------------------------------------------------------------

def test_e2e_multi_source_same_event_matches_once():
    # The same real event crawled from Shanghai SSO and Beijing-source-shaped
    # Anticket payloads must collapse to ONE canonical match (not two UNIQUEs).
    sso = _ev(source="sso", source_url="https://sso.test/show")
    anticket = _ev(source="anticket", source_url="https://anticket.test/show")
    r = dres.resolve(anticket.to_dict(), [sso])
    assert r.reason == dres.EXACT_MATCH   # canonical id is source-agnostic
    assert r.probable_duplicate is True
    assert r.merged is False              # report only — caller decides to merge


def test_e2e_multi_source_different_venue_is_distinct():
    # Same title/date but a genuinely different venue/city is NOT collapsed.
    bj = _ev(city="北京", venue="国家大剧院", source="ncpa",
             source_url="https://ncpa.test/a")
    sh = _ev(venue="上海音乐厅", source="sso", source_url="https://sso.test/b")
    r = dres.resolve(bj.to_dict(), [sh])
    assert r.reason == dres.UNIQUE
    assert r.probable_duplicate is False


# ---------------------------------------------------------------------------
# Cancellation: official signal wins over date; cannot be un-cancelled by date
# ---------------------------------------------------------------------------

def test_e2e_cancelled_wins_over_past_and_future_date():
    # An explicit CANCELLED + future date must STAY cancelled (never resurrected
    # to FINISHED/ANNOUNCED by the date) — source signal beats date inference.
    cur = _ev(event_status=EventStatus.CANCELLED,
              ticket_status=TicketStatus.NOT_ON_SALE, event_date="2026-12-31")
    res = l13.resolve(None, cur, today=TODAY)
    assert res.state == "CANCELLED"
    # A cancelled event must be publication-blocked regardless of freshness.
    a = q13.assess(cur, today=TODAY)
    assert not a.publishable
    assert q13.BLOCKED_CANCELLED in a.blockers


def test_e2e_cancellation_transition_not_manufactured_from_missing():
    # ABSENT_from_feed is never a cancel: a source that simply stops listing the
    # event (MISSING) yields ABSENT_FROM_FEED / preserved prior — NOT CANCELLED.
    prev = _ev()
    t = et.transitions(prev.to_dict(), None)
    assert t.resolution == et.ABSENT_FROM_FEED
    assert t.resolution != et.CANCELLED
    r = l13.resolve(prev, None, fetch=l13.FetchOutcome.MISSING)
    assert r.is_terminal_cancel() is False


# ---------------------------------------------------------------------------
# Postponement: date shift must not manufacture a fresh identity when the
# source signals POSTPONED
# ---------------------------------------------------------------------------

def test_e2e_postponed_with_date_shift_is_postponed_not_created():
    # Even though a postponed event's date moved (so its canonical F-id changes),
    # the transition layer reports POSTPONED — NOT a fresh CREATED identity.
    old = _ev(event_date="2026-12-31")
    postponed = _ev(event_date="2027-01-15", event_status=EventStatus.POSTPONED)
    t = et.transitions(old.to_dict(), postponed.to_dict(), today=TODAY)
    assert t.resolution == et.POSTPONED
    assert t.resolution != et.CREATED
    # Publication is held; freshness STALE is a caution, never a cancel here.
    a = q13.assess(postponed, today=TODAY)
    assert not a.publishable
    assert q13.BLOCKED_POSTPONED in a.blockers


# ---------------------------------------------------------------------------
# Finished: past date with an explicit past anchor is FINISHED; today is not
# ---------------------------------------------------------------------------

def test_e2e_finished_past_but_not_today():
    past = _ev(event_date="2026-09-01", ticket_status=TicketStatus.UNKNOWN)
    res = l13.resolve(None, past, today=TODAY)
    assert res.state == "FINISHED"
    today_ev = _ev(event_date="2026-09-16", ticket_status=TicketStatus.UNKNOWN)
    res_today = l13.resolve(None, today_ev, today=TODAY)
    assert res_today.state != "FINISHED"


# ---------------------------------------------------------------------------
# Partial source failure: prior state preserved; freshness not degraded
# ---------------------------------------------------------------------------

def test_e2e_partial_source_failure_preserves_state():
    # One source's fetch FAILED for an otherwise-on-sale event: the prior
    # ON_SALE state is preserved, not wiped to UNKNOWN, not cancelled.
    prev = _ev(ticket_status=TicketStatus.ON_SALE)
    r = l13.resolve(prev, None, fetch=l13.FetchOutcome.FAILED)
    assert r.state == "ON_SALE"
    assert r.preserved is True
    assert r.is_terminal_cancel() is False


def test_e2e_stale_is_caution_never_cancellation():
    # A stale (old last_updated) record: freshness STALE, quality caution, but
    # never CANCELLED and never a lifecycle state.
    stale = _ev(last_updated="2026-01-01T00:00:00+00:00")
    assert fr.freshness(stale, TODAY).verdict == fr.STALE
    a = q13.assess(stale, today=TODAY)
    assert a.publishable is True            # stale != cancelled/blocked
    assert q13.CAUTION_STALE in a.cautions
    assert fr.STALE not in ("CANCELLED",)


# ---------------------------------------------------------------------------
# Status conflict: cancelled but tickets still on sale
# ---------------------------------------------------------------------------

def test_e2e_cancelled_but_on_sale_is_blocked_and_signalled():
    # The dominant source conflict (CANCELLED + tickets ON_SALE) must be
    # blocked; V1.3 blocks via blocked_cancelled and the frozen quality layer
    # independently signals the risk via status_risks.
    from chordins_core.pipeline import quality as base_quality
    conflicted = _ev(event_status=EventStatus.CANCELLED,
                     ticket_status=TicketStatus.ON_SALE)
    a = q13.assess(conflicted, today=TODAY)
    assert not a.publishable
    assert q13.BLOCKED_CANCELLED in a.blockers
    risks = base_quality.check_event(conflicted)
    assert "cancelled_but_tickets_on_sale" in risks  # frozen risk layer fires


# ---------------------------------------------------------------------------
# Single miss must not immediately make the record stale
# ---------------------------------------------------------------------------

def test_e2e_single_miss_does_not_mark_stale():
    # A single MISSING fetch preserves prior state and does NOT flip freshness
    # to STALE: freshness is age-based, absence is orthogonal (no miss counter).
    prev = _ev(last_updated="2026-09-15T10:00:00+00:00")
    before = fr.freshness(prev, TODAY).verdict
    l13.resolve(prev, None, fetch=l13.FetchOutcome.MISSING)
    after = fr.freshness(prev, TODAY).verdict
    assert before == after                 # freshness identical after one miss
    assert before == fr.FRESH
