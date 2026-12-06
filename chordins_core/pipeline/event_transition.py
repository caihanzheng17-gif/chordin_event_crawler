"""V1.3 event *transition* — reconcile two snapshots of one event.

Combines the frozen V1.2 building blocks into a single旁路 result:

  * ``event_diff.diff_events``  -> what changed (kind + per-field flags)
  * ``event_lifecycle.derive_lifecycle`` -> lifecycle state before / after

and synthesizes a ``resolution`` that distinguishes the real-world cases the
task cares about — WITHOUT inventing a merge, a reschedule, or a cancellation
from ambiguous evidence:

  * ``MISSING`` (current is None)  -> resolution ``ABSENT_FROM_FEED``.
    ABSENT != CANCELLED. Cancellation is only ever reported when the new
    snapshot's own lifecycle state is an explicit CANCELLED.
  * An explicit CANCELLED / POSTPONED lifecycle on the new snapshot is reported
    as ``CANCELLED `` / ``POSTPONED`` (来源明确，优先于日期推断 — delegated to
    the frozen V1.2 view, which already enforces this).
  * SOLD_OUT / CLOSED are never reported as cancel; a movement to them is
    ``SOLD_OUT`` / ``CLOSED`` respectively.
  * A start_time change is reported via ``fields.time_changed`` and a
    ``time_changed=True`` signal, but resolution is NEVER "RESCHEDULED" — a
    time change alone does not assert a reschedule (mirrors diff/lifecycle).
  * STALE is never a resolution here — freshness is an orthogonal dimension.

``EventTransition`` is frozen and produced by a pure function of (previous,
current, today), so it is repeatable and independent of input order.
"""
from dataclasses import dataclass, field, fields as dc_fields
from datetime import date
from typing import Optional, Tuple

from chordins_core.models.event import TicketStatus as _TICKET
from chordins_core.pipeline import event_diff
from chordins_core.pipeline.event_diff import Diff, FieldChanges
from chordins_core.pipeline import event_lifecycle as elc


def _val_of(obj, key: str):
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


# Transition resolutions (stable keys).
RESOLVED = "RESOLVED"               # plain UPDATED/UNCHANGED with no signal
CREATED = "CREATED"
ABSENT_FROM_FEED = "ABSENT_FROM_FEED"   # MISSING record — never CANCELLED
CANCELLED = "CANCELLED"             # explicit lifecycle CANCELLED on new snapshot
POSTPONED = "POSTPONED"             # explicit lifecycle POSTPONED on new snapshot
ON_SALE_CHANGED = "ON_SALE_CHANGED"
SOLD_OUT = "SOLD_OUT"               # moved to SOLD_OUT — not cancel
CLOSED = "CLOSED"                   # moved to CLOSED — not cancel
TIME_CHANGED = "TIME_CHANGED"       # time moved; NOT a reschedule assertion


@dataclass(frozen=True)
class EventTransition:
    """One event's transition between two fetch runs."""

    kind: str                          # event_diff kind (CREATED/UNCHANGED/UPDATED/MISSING)
    resolution: str                    # RESOLVED / CREATED / ABSENT_FROM_FEED / CANCELLED / ...
    from_state: Optional[str]          # lifecycle state before (V1.2 view)
    to_state: Optional[str]            # lifecycle state after (V1.2 view)
    diff: Diff = field(default_factory=lambda: Diff(kind=event_diff.UNCHANGED))
    reasons: Tuple[str, ...] = ()      # deterministic (sorted) human-readable notes

    @property
    def time_changed(self) -> bool:
        return self.diff.fields.time_changed

    @property
    def missing(self) -> bool:
        return self.kind == event_diff.MISSING


def _to_event(obj: Optional[object]):
    """Normalize a dict (or Event) into the Event type the frozen V1.2
    ``event_lifecycle.derive_lifecycle`` requires (it accesses attributes, not
    dict keys). Returns ``obj`` unchanged when it is already an Event / None."""
    from chordins_core.models.event import Event
    if obj is None or isinstance(obj, Event):
        return obj
    if isinstance(obj, dict):
        return Event(**obj)
    return obj


def acknowledge_absent(previous: Optional[object]) -> EventTransition:
    """Transition produced when the current snapshot is absent (MISSING).

    Never CANCELLED — cancellation requires an explicit signal on a present
    snapshot. Only surfaced here as structural absence.
    """
    prev = _to_event(previous)
    return EventTransition(
        kind=event_diff.MISSING,
        resolution=ABSENT_FROM_FEED,
        from_state=elc.derive_lifecycle(prev) if prev is not None else None,
        to_state=None,
        diff=Diff(kind=event_diff.MISSING),
        reasons=(ABSENT_FROM_FEED,),
    )


def transitions(previous: Optional[object],
                current: Optional[object],
                today: Optional[date] = None) -> EventTransition:
    """Compute the transition from ``previous`` to ``current``.

    ``previous`` / ``current`` are Event-like objects (or dicts / None).
    Pure and deterministic.
    """
    if current is None:
        return acknowledge_absent(previous)

    prev = _to_event(previous)
    cur = _to_event(current)
    diff = event_diff.diff_events(prev, cur)
    from_state = (elc.derive_lifecycle(prev, today=today)
                  if prev is not None else None)
    to_state = elc.derive_lifecycle(cur, today=today)

    if prev is None:
        return _transition(diff, CREATED, from_state, to_state)

    if diff.kind == event_diff.UNCHANGED:
        return _transition(diff, RESOLVED, from_state, to_state)

    resolution = _classify_resolution(diff, from_state, to_state, cur)
    return _transition(diff, resolution, from_state, to_state)


def _transition(diff: Diff, resolution: str,
                from_state: Optional[str],
                to_state: Optional[str]) -> EventTransition:
    """Build an EventTransition, keeping ``reasons`` deterministic by sorting."""
    reasons = _collect_reasons(diff)
    return EventTransition(
        kind=diff.kind,
        resolution=resolution,
        from_state=from_state,
        to_state=to_state,
        diff=diff,
        reasons=reasons,
    )


def _classify_resolution(diff: Diff, from_state: Optional[str],
                         to_state: Optional[str], cur) -> str:
    """Pick the resolution for an UPDATED transition.

    Explicit lifecycle signals on the NEW snapshot win (来源明确优先):
      * new lifecycle state CANCELLED  -> CANCELLED
      * new lifecycle state POSTPONED  -> POSTPONED
    Then the NEW ticket_status is inspected directly (not the lifecycle
    projection), because the frozen V1.2 lifecycle view never yields a
    CLOSED/SOLD_OUT-specific state for all cases and we must not conflate
    sale states with cancellation:
      * ticket_status moved to SOLD_OUT -> SOLD_OUT (not cancel)
      * ticket_status moved to CLOSED   -> CLOSED   (not cancel)
      * moved to ON_SALE                -> ON_SALE_CHANGED
    Otherwise, a start_time-only change -> TIME_CHANGED (never RESCHEDULED —
    a time change alone does not assert a reschedule).
    Otherwise -> RESOLVED.
    """
    if to_state == elc.CANCELLED:
        return CANCELLED
    if to_state == elc.POSTPONED:
        return POSTPONED

    fields = diff.fields
    ticket = _val_of(cur, "ticket_status")

    # SOLD_OUT / CLOSED: sale states are never cancellation.
    if ticket == _TICKET.SOLD_OUT and fields.status_changed:
        return SOLD_OUT
    if ticket == _TICKET.CLOSED and fields.status_changed:
        return CLOSED
    if ticket == _TICKET.ON_SALE and fields.status_changed \
            and from_state != elc.ON_SALE:
        return ON_SALE_CHANGED

    if fields.time_changed and not _any_change_other_than_time(fields):
        return TIME_CHANGED
    return RESOLVED


def _any_change_other_than_time(fields: FieldChanges) -> bool:
    """True if any change flag OTHER than ``time_changed`` is set.

    Iterates the frozen ``FieldChanges`` dataclass fields directly so we stay
    downstream of the frozen schema without adding a method to it.
    """
    for f in dc_fields(fields):
        if f.name == "time_changed":
            continue
        if getattr(fields, f.name):
            return True
    return False


def _collect_reasons(diff: Diff) -> Tuple[str, ...]:
    """Deterministic, sorted list of changed-field reason keys."""
    f = diff.fields
    keys = []
    if f.time_changed:
        keys.append("time_changed")
    if f.venue_changed:
        keys.append("venue_changed")
    if f.name_changed:
        keys.append("name_changed")
    if f.program_changed:
        keys.append("program_changed")
    if f.performer_changed:
        keys.append("performer_changed")
    if f.price_changed:
        keys.append("price_changed")
    if f.status_changed:
        keys.append("status_changed")
    if f.ticket_url_changed:
        keys.append("ticket_url_changed")
    return tuple(sorted(keys))
