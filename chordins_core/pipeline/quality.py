"""
V1.2 Data Quality layer — a DERIVED, non-mutating audit over the frozen Event
schema.

This module does NOT change the Event model, does NOT add any field to Event
(no `quality_reason` etc.), and never touches data_status / event_status /
ticket_status of the events it inspects. It reads events and returns:

  * `check_event(event)`   -> list[str] of issue reason-keys for one event
  * `status_risks(event)`  -> list[str] of event_status/ticket_status risks
  * `summarize(events)`    -> dict: aggregate quality statistics

The quality findings are independent of `data_status` by design: e.g. an event
with ticket_status UNKNOWN can still be data_status VERIFIED (validate.py only
requires date/time/city/venue/title/music_scope) while the quality layer
separately flags "ticket_unknown". This matches the spec that quality reasons
must be derived output, never folded back into the production data.

Reason-keys are stable lowercase identifiers, intended to be aggregated across
a population (see `summarize`).
"""
from collections import Counter
from typing import Dict, List

from chordins_core.models.event import DataStatus, Event, EventStatus, MusicScope, TicketStatus

# Present-but-non-concrete time tokens. Mirrors pipeline/validate._TBA_TOKENS so
# the quality layer agrees with validate on what counts as "no real time yet".
# Kept as its own constant (not importing the private name) so a future change
# to either is visible and intentional; the two must stay in sync.
_NON_CONCRETE_TIME_TOKENS = ("待核", "待公布")

# On-sale-ish ticket states that are RISKY when combined with a cancelled or
# postponed event (you shouldn't be selling tickets for a show that isn't
# happening). SOLD_OUT / CLOSED / NOT_ON_SALE are deliberately excluded: a
# sold-out/closed event being cancelled is consistent, not contradictory
# (mirrors lifecycle rule 5/6: sale state is not a cancellation signal).
_ON_SALE_RISK_STATES = {TicketStatus.ON_SALE}


def _is_blank(value) -> bool:
    return value is None or str(value).strip() == ""


def _is_non_concrete_time(value) -> bool:
    return value is not None and str(value).strip() in _NON_CONCRETE_TIME_TOKENS


def check_event(event: Event) -> List[str]:
    """Return a list of quality reason-keys for one event (stable order).

    Pure: never mutates ``event`` and never consults/derives data_status.
    """
    issues: List[str] = []

    if _is_blank(event.event_date):
        issues.append("missing_date")

    if _is_blank(event.start_time):
        issues.append("missing_time")
    elif _is_non_concrete_time(event.start_time):
        issues.append("time_tba")

    if _is_blank(event.city):
        issues.append("missing_city")

    if _is_blank(event.venue):
        issues.append("missing_venue")

    if _is_blank(event.event_name):
        issues.append("missing_title")

    if event.music_scope not in MusicScope.ALL:
        issues.append("music_scope_undetermined")

    if event.ticket_status == TicketStatus.UNKNOWN:
        issues.append("ticket_unknown")

    if _is_blank(event.source):
        issues.append("missing_source")

    if _is_blank(event.source_url):
        issues.append("missing_source_url")

    issues.extend(status_risks(event))
    return issues


def status_risks(event: Event) -> List[str]:
    """event_status/ticket_status combination risks (derived, never applied)."""
    risks: List[str] = []

    on_sale = event.ticket_status in _ON_SALE_RISK_STATES

    if event.event_status == EventStatus.CANCELLED and on_sale:
        risks.append("cancelled_but_tickets_on_sale")
    if event.event_status == EventStatus.POSTPONED and on_sale:
        risks.append("postponed_but_tickets_on_sale")
    if event.event_status == EventStatus.CANCELLED and event.data_status == DataStatus.VERIFIED:
        risks.append("cancelled_but_verified")

    return risks


# --- aggregate report -------------------------------------------------------

def _empty_source() -> dict:
    return {
        "count": 0,
        "verified": 0,
        "verified_ratio": None,   # None until count > 0
        "needs_check_reasons": {},
    }


def summarize(events) -> Dict:
    """Aggregate quality statistics over an iterable of Event.

    Returns a plain dict (JSON-serialisable):
      {
        "total": int,
        "data_status":  {VERIFIED: n, NEEDS_CHECK: n, ARCHIVED: n, REJECTED: n},
        "music_scope":  {CLASSICAL: n, MIXED: n, NON_CLASSICAL: n, "None": n},
        "sources": {
            "<source>": {
                "count": n,
                "verified": n,
                "verified_ratio": float|None,
                "needs_check_reasons": {reason_key: count},
            }, ...
        },
        "issue_totals": {reason_key: count},   # whole-population issue frequency
      }

    Pure: never mutates input events.
    """
    data_status = {s: 0 for s in DataStatus.ALL}
    music_scope = {s: 0 for s in MusicScope.ALL}
    music_scope["None"] = 0
    sources: Dict[str, dict] = {}
    issue_totals: Counter = Counter()

    for event in events:
        data_status[event.data_status] += 1
        ms = event.music_scope
        music_scope[ms if ms in MusicScope.ALL else "None"] += 1

        src = event.source if not _is_blank(event.source) else "<missing>"
        if src not in sources:
            sources[src] = _empty_source()
        s = sources[src]
        s["count"] += 1
        if event.data_status == DataStatus.VERIFIED:
            s["verified"] += 1

        if event.data_status == DataStatus.NEEDS_CHECK:
            for reason in check_event(event):
                s["needs_check_reasons"][reason] = \
                    s["needs_check_reasons"].get(reason, 0) + 1

        for reason in check_event(event):
            issue_totals[reason] += 1

    for s in sources.values():
        if s["count"]:
            s["verified_ratio"] = round(s["verified"] / s["count"], 4)

    return {
        "total": sum(data_status.values()),
        "data_status": data_status,
        "music_scope": music_scope,
        "sources": sources,
        "issue_totals": dict(issue_totals),
    }
