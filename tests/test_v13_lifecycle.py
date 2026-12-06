"""V1.3 lifecycle *result* tests (pipeline/lifecycle_v13.py).

Covers the fetch-failure-aware projection over the frozen V1.2
``event_lifecycle.derive_lifecycle`` view:

  * OK       -> derives from the current snapshot via the V1.2 view
  * FAILED   -> preserves the prior known state (抓取失败不覆盖已有状态)
  * MISSING  -> structural absence; never CANCELLED
  * preserved flag + terminal-cancel helper

New module, new tests only — frozen files and existing tests untouched.
"""
from chordins_core.models.event import DataStatus, Event, EventStatus, TicketStatus
from chordins_core.pipeline import event_lifecycle as elc
from chordins_core.pipeline import lifecycle_v13 as l13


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


def test_ok_derives_from_current():
    # OK fetch -> derived from current via the V1.2 view (CANCELLED wins).
    r = l13.resolve(None, _event(event_status=EventStatus.CANCELLED,
                                 ticket_status=TicketStatus.ON_SALE))
    assert r.state == elc.CANCELLED
    assert r.derived_from == l13.SRC_OK_DERIVED
    assert r.preserved is False


def test_ok_derives_announced_when_not_on_sale():
    r = l13.resolve(None, _event(ticket_status=TicketStatus.NOT_ON_SALE))
    assert r.state == elc.ANNOUNCED
    assert r.preserved is False


def test_failed_fetch_preserves_prior_state():
    # A failed fetch must NOT overwrite known state (never degrade to UNKNOWN).
    prev = _event(event_status=EventStatus.CANCELLED)
    r = l13.resolve(prev, None, fetch=l13.FetchOutcome.FAILED)
    assert r.state == elc.CANCELLED
    assert r.preserved is True
    assert r.derived_from == l13.SRC_PRESERVED_FAILED


def test_failed_fetch_with_no_history_is_unknown_not_cancelled():
    # No prior state + failed fetch -> preserve "none", never fabricate CANCELLED.
    r = l13.resolve(None, None, fetch=l13.FetchOutcome.FAILED)
    assert r.state is None
    assert r.preserved is False
    assert r.derived_from == l13.SRC_PRESERVED_FAILED


def test_missing_fetch_is_never_cancelled():
    # Structural absence (MISSING) is NOT cancellation; prior state preserved.
    prev = _event()
    r = l13.resolve(prev, None, fetch=l13.FetchOutcome.MISSING)
    assert r.state == elc.ANNOUNCED
    assert r.preserved is True
    assert r.derived_from == l13.SRC_PRESERVED_MISSING
    # The terminal-cancel helper must be False for a MISSING/FAILED path.
    assert r.is_terminal_cancel() is False


def test_failed_fetch_does_not_overwrite_sold_out():
    # SOLD_OUT is a valid prior state; a failed fetch keeps it (not cancelled).
    prev = _event(ticket_status=TicketStatus.SOLD_OUT)
    r = l13.resolve(prev, None, fetch=l13.FetchOutcome.FAILED)
    assert r.state == elc.SOLD_OUT
    assert r.preserved is True


def test_terminal_cancel_only_when_explicit_ok_path():
    # is_terminal_cancel is True only for an explicit, non-preserved CANCELLED.
    ok = l13.resolve(None, _event(event_status=EventStatus.CANCELLED))
    assert ok.is_terminal_cancel() is True
    preserved = l13.resolve(_event(event_status=EventStatus.CANCELLED), None,
                            fetch=l13.FetchOutcome.MISSING)
    assert preserved.is_terminal_cancel() is False


def test_resolve_accepts_dicts():
    r = l13.resolve(None, _event().to_dict())
    assert r.state == elc.ANNOUNCED
