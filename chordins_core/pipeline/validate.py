"""
Validation (spec §7/§8). Decides data_status. Never touches event_status
based on ticket_status — those two fields are independent by design.
"""
from chordins_core.models.event import Event, DataStatus, MusicScope


# Non-concrete placeholder tokens that must NOT count toward a VERIFIED event.
# "待核" (to-be-checked) and "待公布" (TBA) are both "no real value yet":
# an event with start_time="待公布" has no concrete time (spec §17 stores the
# token), so it must not VERIFY on that basis. This keeps validate consistent
# with dedup, which already treats "待公布" as a non-concrete time (dedup.py
# `_start_time_present` / `make_event_id`).
_TBA_TOKENS = ("待核", "待公布")


def _is_present(value) -> bool:
    if value is None or str(value).strip() == "":
        return False
    return str(value).strip() not in _TBA_TOKENS


REQUIRED_FOR_VERIFIED = [
    "event_date", "start_time", "city", "venue", "event_name", "music_scope",
]


def validate(event: Event) -> Event:
    """Mutates and returns event.data_status. Does not touch event_status."""
    if event.music_scope not in MusicScope.ALL:
        event.data_status = DataStatus.NEEDS_CHECK
        return event

    all_present = all(_is_present(getattr(event, field)) for field in REQUIRED_FOR_VERIFIED)
    if all_present:
        event.data_status = DataStatus.VERIFIED
    else:
        event.data_status = DataStatus.NEEDS_CHECK
    return event
