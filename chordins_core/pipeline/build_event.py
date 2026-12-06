"""
Glue: RawCandidate -> Event. Deliberately a single small function, not a
class hierarchy — there's one shape of transformation right now.
"""
from datetime import datetime, timezone
from typing import Optional

from chordins_core.models.event import Event, DataStatus, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline import classify as classify_mod
from chordins_core.pipeline import normalize
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.validate import validate

TICKET_STATUS_MAP = {
    "在售": TicketStatus.ON_SALE,
    "售票中": TicketStatus.ON_SALE,        # SHOAC's observed token (task spec §8)
    "未开售": TicketStatus.NOT_ON_SALE,
    "已售罄": TicketStatus.SOLD_OUT,
    "免费预约": TicketStatus.FREE_RESERVATION,
    "已关闭": TicketStatus.CLOSED,
    "已结束": TicketStatus.CLOSED,          # SHOAC common post-run token
}


def _parse_cn_date_text(raw_date_text: Optional[str], year_hint: Optional[int]):
    """Handles both '9月16日' (from session split) and '2026/11/02[ HH:MM]'
    (from synthetic/other-source fixtures) without pretending they're the
    same format under the hood."""
    if not raw_date_text:
        return None, None
    raw_date_text = raw_date_text.strip()

    import re
    m = re.match(r"(\d{1,2})月(\d{1,2})日", raw_date_text)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        return normalize.normalize_date(month, day, year_hint), None

    m = re.match(r"(\d{4})[/-](\d{2})[/-](\d{2})(?:[ T](\d{2}:\d{2}))?", raw_date_text)
    if m:
        year, month, day, time_ = m.groups()
        try:
            datetime.strptime(f"{year}-{month}-{day}", "%Y-%m-%d")
        except ValueError:
            return None, None
        return f"{year}-{month}-{day}", normalize.normalize_time(time_)
    return None, None


def build_event(candidate: RawCandidate, city: Optional[str] = None, year_hint: Optional[int] = None) -> Event:
    event_date, parsed_time = _parse_cn_date_text(candidate.raw_date_text, year_hint)
    start_time = normalize.normalize_time(parsed_time)
    venue, venue_hall = normalize.split_venue(candidate.raw_venue_text)

    event_name = normalize.collapse_whitespace(candidate.raw_title)
    program = normalize.collapse_whitespace(candidate.raw_program_text)
    performers = normalize.collapse_whitespace(candidate.raw_performer_text)

    music_scope = classify_mod.classify(
        program_text=program or "", performer_text=performers or "", title_text=event_name or ""
    )

    ticket_status = TICKET_STATUS_MAP.get(candidate.raw_ticket_status, TicketStatus.UNKNOWN)

    event = Event(
        event_name=event_name,
        music_scope=music_scope,
        event_date=event_date,
        start_time=start_time,
        city=city,
        venue=venue,
        venue_hall=venue_hall,
        performers=performers,
        conductor=None,   # not separately identifiable in raw text yet (see README limitations)
        soloists=None,    # ditto — currently folded into `program`/`performers` text
        program=program,
        ticket_price=candidate.raw_price_text,
        ticket_status=ticket_status,
        source=candidate.source,
        source_url=candidate.source_url,
        last_updated=datetime.now(timezone.utc).isoformat(),
    )
    event.event_id = make_event_id(
        city, event_date or "", start_time, venue or "", event_name or "",
        source=candidate.source or "", source_url=candidate.source_url or "",
    )
    return validate(event)
