"""
Event diff (V1.2).

``diff_events(previous, current)`` compares two snapshots of the same event and
returns a minimal, testable description:

  * ``Diff.kind``  — one of CREATED / UNCHANGED / UPDATED / MISSING
  * ``Diff.fields`` — which specific fields changed (the 8 named change flags)

Semantics that matter:
  * MISSING (current is None) is a structural "no longer present in the feed".
    MISSING is NEVER mapped to lifecycle CANCELLED here — cancellation is a
    lifecycle decision driven by an explicit source signal (see
    ``pipeline/lifecycle.py`` / ``pipeline/event_lifecycle.py``), not by the
    absence of a record.
  * A time change is reported as ``time_changed`` but is NOT, by itself, a
    RESCHEDULED lifecycle decision here — diff only describes the change; it
    does not assert what it means.

Field-change detection is field-wise equality on the frozen Event fields. The
schema carries no separate ``ticket_url``; the purchase/ticket pointer is
``source_url``, so ``ticket_url_changed`` reports a change in ``source_url``
(kept under that name so the diff vocabulary matches the project).
"""
from dataclasses import dataclass, field, fields as dc_fields
from typing import Optional, Union

from chordins_core.models.event import Event

CREATED = "CREATED"
UNCHANGED = "UNCHANGED"
UPDATED = "UPDATED"
MISSING = "MISSING"
KINDS = {CREATED, UNCHANGED, UPDATED, MISSING}


@dataclass
class FieldChanges:
    time_changed: bool = False
    venue_changed: bool = False
    name_changed: bool = False
    program_changed: bool = False
    performer_changed: bool = False
    price_changed: bool = False
    status_changed: bool = False          # event_status OR ticket_status changed
    ticket_url_changed: bool = False      # source_url changed (only URL field)

    def any(self) -> bool:
        return any(getattr(self, f.name) for f in dc_fields(self))


@dataclass
class Diff:
    kind: str = UNCHANGED
    fields: FieldChanges = field(default_factory=FieldChanges)


def _val_of(obj: Union[Event, dict, None], key: str):
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _changed(prev, cur, key: str) -> bool:
    return _val_of(prev, key) != _val_of(cur, key)


def diff_events(previous: Optional[Union[Event, dict]],
                current: Optional[Union[Event, dict]]) -> Diff:
    """Diff two snapshots of one event.

    ``previous`` is the older snapshot, ``current`` the newer. Either may be
    None or a dict/Event.

      * previous None            -> kind CREATED
      * current  None            -> kind MISSING  (never CANCELLED)
      * any tracked field change -> kind UPDATED + FieldChanges
      * otherwise                -> kind UNCHANGED
    """
    if previous is None:
        return Diff(kind=CREATED)
    if current is None:
        return Diff(kind=MISSING)

    fc = FieldChanges(
        time_changed=_changed(previous, current, "start_time"),
        venue_changed=_changed(previous, current, "venue"),
        name_changed=_changed(previous, current, "event_name"),
        program_changed=_changed(previous, current, "program"),
        performer_changed=_changed(previous, current, "performers"),
        price_changed=_changed(previous, current, "ticket_price"),
        status_changed=(
            _changed(previous, current, "event_status")
            or _changed(previous, current, "ticket_status")
        ),
        ticket_url_changed=_changed(previous, current, "source_url"),
    )
    if fc.any():
        return Diff(kind=UPDATED, fields=fc)
    return Diff(kind=UNCHANGED)
