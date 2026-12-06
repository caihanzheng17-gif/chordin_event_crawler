"""V1.3 *quality advisory* — combine the frozen V1.2 quality verdict with
lifecycle and freshness into one actionable,旁路 publication decision.

Reuses (read-only, never modified):
  * ``quality_flags.quality_flags`` / ``quality_flags.quality_verdict`` (V1.2)
  * ``event_lifecycle.derive_lifecycle`` (V1.2)
  * ``freshness.freshness`` (V1.3)

The advisory is a *decision lattice*, NOT a numeric score (no score / no AI):

  * ``publishable`` -> may a consumer/listing show this event?
  * ``blockers``    -> deterministic sorted reasons that block publication.
  * ``cautions``    -> deterministic sorted warnings that do not block.

Rules:
  - quality FAIL (missing event_name, or missing date AND time) -> blocker.
  - lifecycle CANCELLED / POSTPONED -> blocker (must not be listed as upcoming).
  - quality WARN -> caution only.
  - freshness STALE / UNKNOWN -> caution (needs refresh), never a blocker —
    STALE is not a lifecycle state and does not cancel.
  - SOLD_OUT / CLOSED lifecycle -> NOT a blocker (a sold-out show is still a
    valid listing state); surfaced as a caution only.

Deterministic and pure; ``today`` passed explicitly.
"""
from dataclasses import dataclass
from datetime import date
from typing import Optional, Tuple

from chordins_core.pipeline import event_lifecycle as elc
from chordins_core.pipeline import freshness as fr
from chordins_core.pipeline import quality_flags as qf


@dataclass(frozen=True)
class QualityAdvisory:
    quality: str                    # PASS / WARN / FAIL (reuse V1.2 verdict)
    publishable: bool               # may be listed as an upcoming/active show
    blockers: Tuple[str, ...]       # deterministic sorted blocker reasons
    cautions: Tuple[str, ...]       # deterministic sorted non-blocking warnings
    verdict: str = "OK"             # OK (publish) / HOLD (blocked) / REVIEW (warn-only)


BLOCKED_QUALITY = "blocked_by_quality_fail"
BLOCKED_CANCELLED = "blocked_cancelled"
BLOCKED_POSTPONED = "blocked_postponed"
CAUTION_QUALITY_WARN = "quality_warn"
CAUTION_STALE = "stale_needs_refresh"
CAUTION_UNKNOWN_FRESHNESS = "freshness_unknown"
CAUTION_SOLD_OUT = "sold_out_listing"
CAUTION_CLOSED = "closed_listing"


def assess(event: object,
           today: Optional[date] = None,
           *,
           max_age_days: int = fr.DEFAULT_MAX_AGE_DAYS) -> QualityAdvisory:
    """Produce the publication advisory for ``event``.

    ``event`` is Event-like (object or dict). ``today`` optional (only used for
    lifecycle FINISHED inference and freshness). ``max_age_days`` feeds the
    freshness boundary.
    """
    event = _to_event(event)
    quality = qf.quality_verdict(event)
    lifecycle = elc.derive_lifecycle(event, today=today)
    fresh = fr.freshness(event, today) if today is not None \
        else _no_freshness()

    blockers: list = []
    cautions: list = []

    if quality == qf.FAIL:
        blockers.append(BLOCKED_QUALITY)
    if lifecycle == elc.CANCELLED:
        blockers.append(BLOCKED_CANCELLED)
    if lifecycle == elc.POSTPONED:
        blockers.append(BLOCKED_POSTPONED)

    if quality == qf.WARN:
        cautions.append(CAUTION_QUALITY_WARN)
    if fresh.verdict == fr.STALE:
        cautions.append(CAUTION_STALE)
    if fresh.verdict == fr.UNKNOWN:
        cautions.append(CAUTION_UNKNOWN_FRESHNESS)
    if lifecycle == elc.SOLD_OUT:
        cautions.append(CAUTION_SOLD_OUT)
    if _is_closed(event):
        cautions.append(CAUTION_CLOSED)

    publishable = not blockers
    verdict = "OK" if publishable and not cautions \
        else ("HOLD" if not publishable else "REVIEW")
    return QualityAdvisory(
        quality=quality,
        publishable=publishable,
        blockers=tuple(sorted(blockers)),
        cautions=tuple(sorted(cautions)),
        verdict=verdict,
    )


def _to_event(obj: object):
    """Normalize a dict into the Event type the frozen V1.2 helpers require."""
    from chordins_core.models.event import Event
    if isinstance(obj, Event) or obj is None:
        return obj
    if isinstance(obj, dict):
        return Event(**obj)
    return obj


def _is_closed(event: object) -> bool:
    from chordins_core.models.event import TicketStatus
    val = _val_of(event, "ticket_status")
    return val == TicketStatus.CLOSED


def _val_of(obj: object, key: str):
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


@dataclass(frozen=True)
class _NoFreshness:
    verdict: str = fr.UNKNOWN
    age_days: Optional[int] = None
    reason: str = "no_today"

    @property
    def stale(self) -> bool:
        return False


def _no_freshness() -> _NoFreshness:
    return _NoFreshness()
