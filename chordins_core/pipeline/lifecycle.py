"""
Lifecycle signals (HR-3).

A narrow, controllable mapping from lifecycle signals to EventStatus /
data_status. Rules:

  1. official CANCELLED signal  -> event_status = CANCELLED
  2. official POSTPONED signal  -> event_status = POSTPONED
  3. official date/time change  -> update event_date/start_time, NORMAL + NEEDS_CHECK
  4. discovery-layer title carries a cancel marker -> data_status = NEEDS_CHECK
     only (never event_status = CANCELLED)
  5. SOLD_OUT ticket is NEVER derived into CANCELLED
  6. CLOSED ticket alone is NEVER derived into CANCELLED
  7. no new enum (reuse EventStatus / DataStatus / TicketStatus)

This is deliberately a standalone pure helper, NOT woven into every adapter:
no official-source cancel/postpone signal flows through the pipeline today, and
rewiring the stable adapters is out of scope for 2B. When an official source
does expose one, call apply_lifecycle(...) from that adapter and pass the signal
through. Changing the independent sale states (SOLD_OUT/CLOSED) can never cause
a cancellation here, so the function is structurally unable to implement rules
5/6 as a positive transition.
"""
from typing import Optional

from chordins_core.models.event import DataStatus, EventStatus

# Discovery-layer cancel markers observed in real titles (Le You fixtures):
# e.g. "取消 未来大师…", "已取消 孙楚泊…", "（取消）20260307 …", "…（演出取消）".
_DISCOVERY_CANCEL_TOKENS = ("取消", "已取消", "演出取消", "延期", "演出延期")


def apply_lifecycle(event, *, official: Optional[str] = None,
                    discovery_title: Optional[str] = None,
                    new_date: Optional[str] = None,
                    new_time: Optional[str] = None):
    """Apply lifecycle rules (HR-3) to ``event`` in place; returns ``event``.

    ``official`` is the only path that moves ``event_status`` (one of
    EventStatus.CANCELLED / POSTPONED) and is only meaningful from an official
    source. ``discovery_title`` is a raw discovery-layer title; its cancel
    markers only raise data_status to NEEDS_CHECK — never CANCELLED.
    Supplying ``new_date`` / ``new_time`` models an official date/time
    adjustment (NORMAL + NEEDS_CHECK). SOLD_OUT / CLOSED ticket states are
    accepted as-is and never converted to CANCELLED here.
    """
    # A ticket's sale state is never, by itself, a cancellation signal. This
    # function never reads ticket_status to decide event_status (rules 5/6 hold
    # structurally), so SOLD_OUT / CLOSED can pass through unchanged.

    if official == EventStatus.CANCELLED:
        event.event_status = EventStatus.CANCELLED
        return event
    if official == EventStatus.POSTPONED:
        event.event_status = EventStatus.POSTPONED
        return event
    if new_date is not None or new_time is not None:
        if new_date is not None:
            event.event_date = new_date
        if new_time is not None:
            event.start_time = new_time
        event.event_status = EventStatus.NORMAL
        event.data_status = DataStatus.NEEDS_CHECK
        return event
    if discovery_title and any(
            token in str(discovery_title) for token in _DISCOVERY_CANCEL_TOKENS):
        # Discovery-layer hint: flag for manual review; never mark CANCELLED.
        event.data_status = DataStatus.NEEDS_CHECK
        return event
    return event
