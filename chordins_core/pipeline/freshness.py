"""V1.3 *freshness* — an orthogonal dimension to lifecycle.

A record's lifecycle state (CANCELLED / ON_SALE / … / FINISHED) says what the
event IS. Freshness says how CURRENT the *record* we hold is. The two must not
be conflated:

  * ``STALE`` is **never** a lifecycle state (it is absent from
    ``event_lifecycle.LIFECYCLE_STATES``).
  * ``SOLD_OUT`` / ``CANCELLED`` are never freshness verdicts.

Freshness is judged from ``last_updated`` (a concrete timestamp), falling back
to ``event_date`` only as a weak proxy when no update timestamp is available.
A record with neither is ``UNKNOWN``.

Design (旁路 capability — no Event field, no mutation, deterministic):
  * ``freshness(event, today, max_age_days=...)`` -> a frozen ``Freshness``.
  * ``STALE`` means the record is older than ``max_age_days`` and SHOULD be
    refreshed — it does NOT change lifecycle state and does NOT cancel.
"""
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional


FRESH = "FRESH"
STALE = "STALE"
UNKNOWN = "UNKNOWN"

FRESHNESS_VERDICTS = (FRESH, STALE, UNKNOWN)

# Default: consider a record stale after this many days without confirmation.
DEFAULT_MAX_AGE_DAYS = 30


@dataclass(frozen=True)
class Freshness:
    verdict: str                # FRESH / STALE / UNKNOWN
    age_days: Optional[int]     # whole days since last_updated, else None
    reason: str                 # stable reason key

    @property
    def stale(self) -> bool:
        return self.verdict == STALE


def _parse_date(text: Optional[str]) -> Optional[date]:
    """Parse 'YYYY-MM-DD' (or leading date of an ISO datetime) as a date."""
    if not text:
        return None
    s = str(text).strip()
    if not s:
        return None
    # Accept a full ISO timestamp, using only its date part.
    s = s.split("T")[0].split(" ")[0]
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None


def _age_days_since(last_date: date, today: date) -> int:
    return max(0, (today - last_date).days)


def freshness(event: object,
              today: date,
              max_age_days: int = DEFAULT_MAX_AGE_DAYS) -> Freshness:
    """Judge how fresh a record is, from ``event.last_updated`` (preferred) or
    ``event.event_date`` (weak proxy).

    ``event`` is Event-like (dict or object). ``today`` is passed explicitly for
    repeatability. ``max_age_days`` bounds what counts as fresh.
    """
    latest = _latest_anchor(event)
    if latest is None:
        return Freshness(verdict=UNKNOWN, age_days=None, reason="no_date_anchor")
    age = _age_days_since(latest, today)
    if age > max_age_days:
        return Freshness(verdict=STALE, age_days=age,
                         reason="last_updated_stale" if _has_last_updated(event)
                         else "event_date_stale")
    return Freshness(verdict=FRESH, age_days=age, reason="within_max_age")


def _has_last_updated(event: object) -> bool:
    val = _val_of(event, "last_updated")
    return bool(val is not None and str(val).strip())


def _latest_anchor(event: object) -> Optional[date]:
    """Most concrete date anchor: last_updated wins over event_date."""
    d = _parse_date(_val_of(event, "last_updated"))
    if d is not None:
        return d
    return _parse_date(_val_of(event, "event_date"))


def _val_of(obj: object, key: str):
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)
