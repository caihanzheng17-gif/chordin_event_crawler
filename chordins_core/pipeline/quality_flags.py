"""
Rule-based quality flags (V1.2).

A thin, additive, rule-based audit over the frozen Event schema. It reuses the
blank/non-concrete-time helpers from ``pipeline/quality.py`` (so it stays in
sync with the V1.2 quality layer's idea of "present") and adds two pieces that
layer does not expose:

  * ``quality_flags(event)`` -> an ordered list of stable flag keys
  * ``quality_verdict(event)`` -> PASS / WARN / FAIL

Flags covered (stable lowercase keys, as required):

    MISSING_CITY
    MISSING_DATE
    MISSING_TIME
    MISSING_VENUE
    MISSING_EVENT_NAME
    MISSING_PROGRAM
    MISSING_TICKET_URL

Verdict (simple rule-based):
    FAIL  — unusable: no event_name, OR (missing date AND missing time).
    WARN  — degraded but usable: any other flag fires.
    PASS  — no flags.

Field mapping note: the frozen Event schema has no separate ``ticket_url`` — the
only purchase/buy pointer is ``source_url``. ``MISSING_TICKET_URL`` is therefore
reported when ``source_url`` is blank (no URL that can lead to the purchase
page); this is documented so a future real ``ticket_url`` field can slot in
without changing the flag's meaning.

Pure: never mutates ``event`` and never derives ``data_status``.
"""
from typing import List

from chordins_core.pipeline.quality import _is_blank, _is_non_concrete_time

# Stable flag keys.
MISSING_CITY = "MISSING_CITY"
MISSING_DATE = "MISSING_DATE"
MISSING_TIME = "MISSING_TIME"
MISSING_VENUE = "MISSING_VENUE"
MISSING_EVENT_NAME = "MISSING_EVENT_NAME"
MISSING_PROGRAM = "MISSING_PROGRAM"
MISSING_TICKET_URL = "MISSING_TICKET_URL"

PASS = "PASS"
WARN = "WARN"
FAIL = "FAIL"
VERDICTS = {PASS, WARN, FAIL}


def _missing_time(event) -> bool:
    return _is_blank(getattr(event, "start_time", None)) \
        or _is_non_concrete_time(getattr(event, "start_time", None))


def quality_flags(event) -> List[str]:
    """Return the ordered list of quality flag keys that fire for ``event``."""
    flags: List[str] = []

    if _is_blank(getattr(event, "city", None)):
        flags.append(MISSING_CITY)
    if _is_blank(getattr(event, "event_date", None)):
        flags.append(MISSING_DATE)
    if _missing_time(event):
        flags.append(MISSING_TIME)
    if _is_blank(getattr(event, "venue", None)):
        flags.append(MISSING_VENUE)
    if _is_blank(getattr(event, "event_name", None)):
        flags.append(MISSING_EVENT_NAME)
    if _is_blank(getattr(event, "program", None)):
        flags.append(MISSING_PROGRAM)
    if _is_blank(getattr(event, "source_url", None)):
        flags.append(MISSING_TICKET_URL)

    return flags


def quality_verdict(event) -> str:
    """PASS / WARN / FAIL for one event (see module docstring for the rules)."""
    flags = quality_flags(event)

    if MISSING_EVENT_NAME in flags:
        return FAIL
    if MISSING_DATE in flags and MISSING_TIME in flags:
        return FAIL
    if flags:
        return WARN
    return PASS
