"""Per-source probe functions for the source lifecycle tracker (Task C).

Each function is a thin, non-persisting read over an EXISTING source adapter
(``sources.gzdjy`` / ``sources.cpo``) — reusing the same discovery + build
functions the runtimes use. It never writes a delivery, never starts its own
crawler, and never touches current_run.json.

Each probe returns a :class:`source_tracker.ProbeResult` with:
  * outcome   — RECORDS_PRESENT / EMPTY / NETWORK_ERROR / STRUCTURE_CHANGE /
                INTERNAL_ERROR
  * snapshots — one EntitySnapshot per built Event (early leads when identity
                is incomplete, e.g. CPO season cards without a clock time)
  * detail    — human summary for the probe log

Outcome honesty (never guess):
  * GZDJY: a genuinely empty ``searchV5`` rows list is EMPTY (proof the source
    has no long-term value is *not* inferred); a transport/HTTP GZDJYError is
    NETWORK_ERROR; a parse/blank-envelope GZDJYError is STRUCTURE_CHANGE.
  * CPO: ``fetch_program_page`` raising is NETWORK_ERROR; a fetched season page
    that no longer yields any cards is STRUCTURE_CHANGE.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from chordins_core.pipeline.source_tracker import (
    ENTITY_EVENT,
    ENTITY_LEAD,
    EntitySnapshot,
    ProbeOutcome,
    ProbeResult,
    is_concrete_session,
)
from chordins_core.sources import cpo, gzdjy

# CPO official 2026-27 season-schedule article (mirrors run_cpo.DEFAULT_SEASON_URL).
_CPO_SEASON_URL = "http://www.cpolive.com/art/2026/9/18/art_1694_49322.html"


# --- shared Event -> fields --------------------------------------------------

def _event_fields(ev) -> Dict[str, Any]:
    """Extract the tracked Event-like fields from a built Event."""
    return {
        "event_id": ev.event_id,
        "event_name": ev.event_name,
        "event_date": ev.event_date,
        "start_time": ev.start_time,
        "city": ev.city,
        "venue": ev.venue,
        "venue_hall": getattr(ev, "venue_hall", None),
        "program": ev.program,
        "performers": ev.performers,
        "ticket_price": ev.ticket_price,
        "ticket_status": ev.ticket_status,
        "event_status": getattr(ev, "event_status", None),
        "source": ev.source,
        "source_url": ev.source_url,
        "music_scope": getattr(ev, "music_scope", None),
        "data_status": getattr(ev, "data_status", None),
    }


def _snapshot_from_event(ev, observed_at: str) -> EntitySnapshot:
    fields = _event_fields(ev)
    key = f"{ev.source}:{ev.event_id}"
    return EntitySnapshot(
        key=key,
        source=ev.source,
        kind=ENTITY_EVENT if is_concrete_session(fields) else ENTITY_LEAD,
        fields=fields,
        observed_at=observed_at,
    )


# --- GZDJY -------------------------------------------------------------------

def probe_gzdjy(today: Optional[date] = None,
                observed_at: str = "",
                fetch_fns: Optional[Dict[str, Any]] = None) -> ProbeResult:
    """Probe GZDJY's live catalogue -> concrete-session Events.

    ``fetch_fns`` (optional, for offline tests) overrides the two network calls:
        {"discovery": callable(today)->List[DiscoveredProgram],
         "detail":    callable(program)->Optional[_Detail]}
    """
    disc = (fetch_fns or {}).get("discovery", gzdjy.fetch_discovery)
    det = (fetch_fns or {}).get("detail", gzdjy.fetch_detail_page)
    base = today or date.today()
    try:
        programs = disc(today=base)
    except gzdjy.GZDJYError as exc:
        msg = str(exc)
        out = ProbeOutcome.STRUCTURE_CHANGE if (
            any(k in msg for k in ("envelope", "parse", "rows", "decode",
                                   "shape", "structure"))) \
            else ProbeOutcome.NETWORK_ERROR
        return ProbeResult(out, "gzdjy", detail=f"{type(exc).__name__}: {msg}")
    except Exception as exc:  # noqa: BLE001
        return ProbeResult(ProbeOutcome.NETWORK_ERROR, "gzdjy",
                           detail=f"{type(exc).__name__}: {exc}")

    if not programs:
        # Genuinely empty catalogue — EMPTY, not a defect. No inference of
        # long-term lack of value.
        return ProbeResult(ProbeOutcome.EMPTY, "gzdjy",
                           detail="live searchV5 returned 0 programmes")

    snapshots: List[EntitySnapshot] = []
    page_errors = 0
    for program in programs:
        if not gzdjy.is_concert_category(program):
            continue
        try:
            detail = det(program)
            if detail is not None:
                events = gzdjy.build_events_from_detail(program, detail, today=base)
            else:
                events = gzdjy.build_program_events(program, today=base)
        except Exception as exc:  # noqa: BLE001
            page_errors += 1
            continue
        for ev in events:
            snapshots.append(_snapshot_from_event(ev, observed_at))

    outcome = ProbeOutcome.RECORDS_PRESENT
    detail = f"{len(snapshots)} event snapshot(s) from {len(programs)} programme(s)"
    if page_errors:
        detail += f"; {page_errors} programme(s) failed"
    return ProbeResult(outcome, "gzdjy", snapshots, detail, page_errors)


# --- CPO ---------------------------------------------------------------------

def probe_cpo(today: Optional[date] = None,
              observed_at: str = "",
              season_url: Optional[str] = None,
              fetch_fns: Optional[Dict[str, Any]] = None) -> ProbeResult:
    """Probe CPO's official season-schedule article -> early-lead Snapshots.

    Season cards carry a date + venue + title + cast + programme but NO clock
    time, so each builds an Event with ``start_time=None`` -> early lead (not a
    concrete session). Later probes can watch a card mature to concrete when a
    clock time appears.
    """
    url = season_url or _CPO_SEASON_URL
    fetch = (fetch_fns or {}).get("fetch_season", cpo.fetch_program_page)
    base = today or date.today()
    try:
        html = fetch(url)
    except Exception as exc:  # noqa: BLE001
        return ProbeResult(ProbeOutcome.NETWORK_ERROR, "cpo",
                           detail=f"{type(exc).__name__}: {exc}")

    cards = cpo.parse_season_schedule(html, url)
    if not cards:
        # Page fetched but no cards parse -> structure/surface change, likely
        # needs adapter inspection; NOT an empty verdict.
        return ProbeResult(ProbeOutcome.STRUCTURE_CHANGE, "cpo",
                           detail="season page fetched but 0 cards parsed")

    snapshots: List[EntitySnapshot] = []
    for card in cards:
        ev = cpo.season_card_to_event(card, city="北京", today=base)
        if ev is None:
            continue
        fields = _event_fields(ev)
        snapshots.append(EntitySnapshot(
            key=f"{ev.source}:{ev.event_id}",
            source=ev.source,
            # A season card has no clock time -> early lead, not concrete.
            kind=ENTITY_LEAD if not is_concrete_session(fields) else ENTITY_EVENT,
            fields=fields,
            observed_at=observed_at,
        ))

    return ProbeResult(ProbeOutcome.RECORDS_PRESENT, "cpo", snapshots,
                       detail=f"{len(snapshots)} early-lead snapshot(s) from "
                              f"{len(cards)} season card(s)")
