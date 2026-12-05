"""
Event model — V1.1 frozen schema (20 fields). DO NOT add fields here without
first writing up a reason (see project spec §3). If you think a field is
missing, that's a decision for Franz, not something to patch silently.
"""
from dataclasses import dataclass, field, asdict
from typing import Optional


# --- Enums (kept as plain string constants, not Python Enum classes, to stay
# close to "just data" and avoid serialization ceremony we don't need yet) ---

class MusicScope:
    CLASSICAL = "CLASSICAL"
    MIXED = "MIXED"
    NON_CLASSICAL = "NON_CLASSICAL"
    ALL = {CLASSICAL, MIXED, NON_CLASSICAL}


class DataStatus:
    VERIFIED = "VERIFIED"
    NEEDS_CHECK = "NEEDS_CHECK"
    ARCHIVED = "ARCHIVED"
    REJECTED = "REJECTED"
    ALL = {VERIFIED, NEEDS_CHECK, ARCHIVED, REJECTED}


class TicketStatus:
    ON_SALE = "ON_SALE"
    NOT_ON_SALE = "NOT_ON_SALE"
    SOLD_OUT = "SOLD_OUT"
    FREE_RESERVATION = "FREE_RESERVATION"
    CLOSED = "CLOSED"
    UNKNOWN = "UNKNOWN"
    ALL = {ON_SALE, NOT_ON_SALE, SOLD_OUT, FREE_RESERVATION, CLOSED, UNKNOWN}


class EventStatus:
    # Spec (§8) only pins down that event_status and ticket_status are
    # independent (SOLD_OUT tickets != a closed event). It doesn't hand us a
    # full enum. Keeping this to the minimum the tests actually require
    # rather than inventing a taxonomy no one asked for.
    NORMAL = "NORMAL"
    CANCELLED = "CANCELLED"
    POSTPONED = "POSTPONED"
    UNKNOWN = "UNKNOWN"


@dataclass
class Event:
    id: Optional[str] = None                 # internal DB id, set on insert
    event_id: Optional[str] = None           # stable fingerprint (see pipeline/dedup.py)
    event_name: Optional[str] = None
    music_scope: Optional[str] = None        # one of MusicScope.ALL, or None if undetermined
    event_date: Optional[str] = None         # ISO "YYYY-MM-DD"
    start_time: Optional[str] = None         # "HH:MM", or "待公布" (TBA) per §17
    city: Optional[str] = None
    venue: Optional[str] = None
    venue_hall: Optional[str] = None
    performers: Optional[str] = None
    conductor: Optional[str] = None
    soloists: Optional[str] = None
    program: Optional[str] = None
    ticket_price: Optional[str] = None       # kept as string, never numeric (§9)
    ticket_status: str = TicketStatus.UNKNOWN
    event_status: str = EventStatus.NORMAL
    data_status: str = DataStatus.NEEDS_CHECK
    source: Optional[str] = None
    source_url: Optional[str] = None
    last_updated: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)
