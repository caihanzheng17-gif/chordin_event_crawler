"""V1.3 lifecycle *result* — a thin旁路 wrapper over the frozen V1.2
``event_lifecycle.derive_lifecycle`` read-only view.

V1.2 exposed a single-event projection (7 states). V1.3 adds the run-time
context the operator actually needs: what a fetch run delivered for an event
and how that may NOT overwrite what we already know.

Design (旁路 capability — no Event field, no mutation, no DB, no scheduler):

  * ``FetchOutcome``  — OK / MISSING / FAILED describes what a fetch delivered.
  * ``LifecycleResult`` — an immutable projection: the lifecycle state plus
    where it came from and whether it was preserved from a prior run.
  * ``resolve(...)`` — the pure decision. Guarantees:

      - ``fetch == FAILED``  -> the PRIOR known state is preserved verbatim.
        A failed fetch never overwrites known state and never degrades it to
        UNKNOWN / CANCELLED (抓取失败不覆盖已有状态).
      - ``fetch == MISSING`` -> structurally absent from the feed; this is NOT
        CANCELLED. Prior state is preserved; the MISSING signal is surfaced
        separately (reconciled at the transition layer, event_transition.py).
      - otherwise           -> derived from ``current`` via the frozen V1.2
        view, so CANCELLED / POSTPONED win over date inference, SOLD_OUT
        stays SOLD_OUT, CLOSED is not cancelled, and STALE is never produced
        here (freshness is a separate, orthogonal dimension).

``resolve`` is a pure function of its inputs; ``today`` is passed explicitly so
runs are repeatable and order-independent.
"""
from dataclasses import dataclass
from datetime import date
from typing import Optional

from chordins_core.pipeline import event_lifecycle as elc


class FetchOutcome:
    """What a single fetch run delivered for an event."""
    OK = "OK"           # a fresh event object was produced this run
    MISSING = "MISSING" # event is absent from the feed (structural, not cancel)
    FAILED = "FAILED"   # fetch errored/aborted -> nothing new was delivered


# Why a state came to be (stable keys; used for traceability / reporting).
SRC_OK_DERIVED = "DERIVED_FROM_CURRENT"
SRC_PRESERVED_MISSING = "PREVIOUS_PRESERVED__MISSING_FETCH"
SRC_PRESERVED_FAILED = "PREVIOUS_PRESERVED__FAILED_FETCH"
SRC_NO_HISTORY = "NO_STATE_YET"


@dataclass(frozen=True)
class LifecycleResult:
    """The lifecycle projection for one event after one fetch run."""

    state: Optional[str]            # one of event_lifecycle.LIFECYCLE_STATES, or
                                    # the prior state when preserved; None only
                                    # when there was no prior state to keep.
    derived_from: str               # SRC_* key explaining the decision.
    preserved: bool                 # True == prior state carried forward (the
                                    # new fetch did not overwrite it).
    previous_state: Optional[str]   # the prior known state (traceability).

    def is_terminal_cancel(self) -> bool:
        """True only when the state is an *explicit* CANCELLED (never from a
        MISSING / FAILED fetch)."""
        return (not self.preserved
                and self.state == elc.CANCELLED
                and self.derived_from == SRC_OK_DERIVED)


def _to_event(obj: Optional[object]):
    """Normalize a dict into the Event type the frozen V1.2
    ``event_lifecycle.derive_lifecycle`` requires (it reads attributes)."""
    from chordins_core.models.event import Event
    if obj is None or isinstance(obj, Event):
        return obj
    if isinstance(obj, dict):
        return Event(**obj)
    return obj


def _frozen_state(event) -> Optional[str]:
    if event is None:
        return None
    return elc.derive_lifecycle(_to_event(event))


def resolve(previous: Optional[object],
            current: Optional[object],
            fetch: str = FetchOutcome.OK,
            today: Optional[date] = None) -> LifecycleResult:
    """Decide the lifecycle state for one event after a fetch run.

    ``previous`` / ``current`` are Event-like objects (or dicts / None).
    ``fetch`` is one of ``FetchOutcome``.

      * FAILED  -> preserve previous (or None state if none known).
      * MISSING -> preserve previous (structural absence is never CANCELLED).
      * OK      -> derive from ``current`` via the frozen V1.2 view; if
        ``current`` is None this raises no error and behaves like MISSING
        (defensive).
    """
    if fetch in (FetchOutcome.FAILED, FetchOutcome.MISSING) or current is None:
        prior = _frozen_state(previous)
        src = (SRC_PRESERVED_FAILED if fetch == FetchOutcome.FAILED
               else SRC_PRESERVED_MISSING)
        return LifecycleResult(
            state=prior,
            derived_from=src,
            preserved=prior is not None,
            previous_state=prior,
        )
    cur = _to_event(current)
    state = elc.derive_lifecycle(cur, today=today)
    return LifecycleResult(
        state=state,
        derived_from=SRC_OK_DERIVED,
        preserved=False,
        previous_state=_frozen_state(previous),
    )
