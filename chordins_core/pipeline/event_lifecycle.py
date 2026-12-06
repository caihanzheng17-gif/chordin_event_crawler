"""
Lifecycle *view* (V1.2) — a DERIVED, read-only 7-state lifecycle over the frozen
Event schema.

The frozen Event model already carries the raw source signals in
``event_status`` (CANCELLED / POSTPONED / NORMAL / UNKNOWN) and ``ticket_status``
(ON_SALE / NOT_ON_SALE / SOLD_OUT / …). This module projects those onto a single
coarse lifecycle state the operator can act on, WITHOUT adding any field to
Event (same pattern as ``pipeline/quality.py``):

    UNKNOWN / ANNOUNCED / ON_SALE / SOLD_OUT / POSTPONED / CANCELLED / FINISHED

Rule rationale (来源明确状态优先 — explicit source state wins over inference):

  1. ``event_status == CANCELLED``  -> CANCELLED        (official source wins)
  2. ``event_status == POSTPONED``  -> POSTPONED        (official source wins)
  3. ``ticket_status == ON_SALE``   -> ON_SALE          (source explicit)
  4. ``ticket_status == SOLD_OUT``  -> SOLD_OUT         (source explicit)
  5. ``ticket_status`` in (NOT_ON_SALE, FREE_RESERVATION)
                                    -> ANNOUNCED        (announced, not yet on sale)
  6. concrete past event_date       -> FINISHED         (date inference — only
                                                         reached when NO explicit
                                                         sale/postpone signal above)
  7. otherwise                      -> UNKNOWN

Deliberate non-behaviors:
  * A date/time change alone NEVER produces RESCHEDULED — diff reports
    ``time_changed``; lifecycle still follows the source's explicit state.
  * A missing/sparse record is NEVER projected to CANCELLED — this module only
    ever yields CANCELLED from an explicit ``event_status``, mirroring the rule
    that MISSING != CANCELLED.
"""
from datetime import date
from typing import Optional

from chordins_core.models.event import EventStatus, TicketStatus

UNKNOWN = "UNKNOWN"
ANNOUNCED = "ANNOUNCED"
ON_SALE = "ON_SALE"
SOLD_OUT = "SOLD_OUT"
POSTPONED = "POSTPONED"
CANCELLED = "CANCELLED"
FINISHED = "FINISHED"

LIFECYCLE_STATES = (UNKNOWN, ANNOUNCED, ON_SALE, SOLD_OUT, POSTPONED, CANCELLED, FINISHED)

# Ticket states that mean "this show is announced but not yet purchasable".
_ANNOUNCED_TICKET_STATES = {TicketStatus.NOT_ON_SALE, TicketStatus.FREE_RESERVATION}


def _is_blank(value) -> bool:
    return value is None or str(value).strip() == ""


def _event_date_in_past(event, today: Optional[date]) -> bool:
    """True iff event.event_date is a concrete ISO date strictly before today.
    Missing dates never count as finished."""
    if _is_blank(event.event_date) or today is None:
        return False
    try:
        from datetime import datetime
        ev_date = datetime.strptime(event.event_date, "%Y-%m-%d").date()
    except ValueError:
        return False
    return ev_date < today


def derive_lifecycle(event, today: Optional[date] = None) -> str:
    """Project ``event`` onto one of the 7 lifecycle states.

    ``today`` is only consulted for the FINISHED (past-date) inference and may
    be omitted (then FINISHED is never inferred). Pass it from the run date.
    Pure: never mutates ``event``.
    """
    if event.event_status == EventStatus.CANCELLED:
        return CANCELLED
    if event.event_status == EventStatus.POSTPONED:
        return POSTPONED
    if event.ticket_status == TicketStatus.ON_SALE:
        return ON_SALE
    if event.ticket_status == TicketStatus.SOLD_OUT:
        return SOLD_OUT
    if event.ticket_status in _ANNOUNCED_TICKET_STATES:
        return ANNOUNCED
    if _event_date_in_past(event, today):
        return FINISHED
    return UNKNOWN
