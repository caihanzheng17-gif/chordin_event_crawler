"""
Recommendability (Batch 4): a minimal, derived layer — Event -> bool.

V1 keeps this deliberately small. The recommendation gate reuses the already
VALIDATED data_status/music_scope rather than re-running validation:

    is_recommendable(event) = data_status == VERIFIED AND music_scope == CLASSICAL

VERIFIED already guarantees event_date / start_time / city / venue / event_name /
music_scope (see pipeline.validate), so we don't copy a second validation here.

program / performers are NOT part of the V1 recommendation gate. They only
feed the independent `is_info_rich` signal below — that signal is descriptive
("is this event informationally rich?"), NOT a recommendation threshold. A
VERIFIED + CLASSICAL event with both program=None and performers=None is still
recommendable but simply not information-rich.

No side effects, never mutates the Event, no source-specific branches.
"""
from typing import Optional

from chordins_core.models.event import DataStatus, MusicScope


def _is_present(value: Optional[str]) -> bool:
    return value is not None and str(value).strip() != ""


def is_recommendable(event) -> bool:
    """A CLASSICAL event that already passed validation is recommendable.

    Returns False as soon as either gate fails; never touches the Event.
    """
    if event.data_status != DataStatus.VERIFIED:
        return False
    if event.music_scope != MusicScope.CLASSICAL:
        return False
    return True


def is_info_rich(event) -> bool:
    """Whether the event carries any repertoire/performer detail.

    V1 rule: program non-empty OR performers non-empty. This expresses that
    the event is informationally rich; it is NOT a recommendation threshold.
    """
    return _is_present(event.program) or _is_present(event.performers)
