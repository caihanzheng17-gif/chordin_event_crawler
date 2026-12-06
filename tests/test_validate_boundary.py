"""
Validation boundary regression tests (task asset expansion).

Records what pipeline/validate.py currently marks VERIFIED vs NEEDS_CHECK.

REQUIRED_FOR_VERIFIED is:
    event_date, start_time, city, venue, event_name, music_scope
Each must be present (non-null, non-empty, != "待核"). Every other field —
program, performers, conductor, soloists, ticket_price, ticket_status,
venue_hall, source, source_url — is NOT required, so their absence does not
prevent VERIFIED. This documents risk #4 directly.
"""
from chordins_core.models.event import DataStatus, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event


def _event(raw_title="贝多芬第五交响曲", raw_date_text="2026/09/16 19:30",
           raw_venue_text="上海音乐厅", raw_performer_text=None,
           raw_program_text="贝多芬第五交响曲", raw_price_text="¥100-380",
           raw_ticket_status="在售", city="上海"):
    c = RawCandidate(
        source="TEST",
        source_url="https://example.test",
        raw_title=raw_title,
        raw_date_text=raw_date_text,
        raw_venue_text=raw_venue_text,
        raw_performer_text=raw_performer_text,
        raw_program_text=raw_program_text,
        raw_price_text=raw_price_text,
        raw_ticket_status=raw_ticket_status,
        raw_page_content="",
    )
    return build_event(c, city=city)


# --- Complete vs field-missing ----------------------------------------------

def test_complete_event_is_verified():
    assert _event().data_status == DataStatus.VERIFIED


def test_missing_program_still_verified():
    # program is not in REQUIRED_FOR_VERIFIED; title still gives a classical
    # signal so scope resolves and the event VERIFIES.
    ev = _event(raw_program_text=None)
    assert ev.music_scope == "CLASSICAL"
    assert ev.data_status == DataStatus.VERIFIED


def test_missing_performers_still_verified():
    assert _event(raw_performer_text=None).data_status == DataStatus.VERIFIED


def test_missing_performers_and_program_still_verified_if_scope_known():
    # Neither performers nor program present, but title carries a classical
    # form word so music_scope resolves -> VERIFIED (both fields not required).
    ev = _event(raw_performer_text=None, raw_program_text=None,
                raw_title="贝多芬第五交响曲音乐会")
    assert ev.music_scope is not None
    assert ev.data_status == DataStatus.VERIFIED


def test_conductor_and_soloists_absence_does_not_affect_status():
    # build_event always leaves conductor/soloists None (not structured in raw
    # text); they are not required -> still VERIFIED.
    ev = _event()
    assert ev.data_status == DataStatus.VERIFIED


def test_missing_ticket_price_still_verified():
    assert _event(raw_price_text=None).data_status == DataStatus.VERIFIED


def test_missing_ticket_status_still_verified():
    ev = _event(raw_ticket_status=None)
    assert ev.ticket_status == TicketStatus.UNKNOWN
    assert ev.data_status == DataStatus.VERIFIED


# --- Field-level missing / invalid -> NEEDS_CHECK ----------------------------

def test_missing_date_is_needs_check():
    assert _event(raw_date_text=None).data_status == DataStatus.NEEDS_CHECK


def test_missing_start_time_is_needs_check():
    # Date present, no time -> start_time None -> NEEDS_CHECK (also covers
    # the existing documented rule, re-asserted from build_event).
    ev = _event(raw_date_text="2026/09/16")
    assert ev.start_time is None
    assert ev.data_status == DataStatus.NEEDS_CHECK


def test_blank_date_string_is_needs_check():
    assert _event(raw_date_text="").data_status == DataStatus.NEEDS_CHECK


def test_missing_venue_is_needs_check():
    assert _event(raw_venue_text=None).data_status == DataStatus.NEEDS_CHECK


def test_missing_event_name_is_needs_check():
    assert _event(raw_title=None).data_status == DataStatus.NEEDS_CHECK


def test_omitted_city_is_none_and_needs_check():
    # Risk #5 (fixed): build_event no longer defaults city to "北京". A caller
    # that forgets city gets an untagged (None city) event in NEEDS_CHECK, not
    # a silently-Beijing-tagged VERIFIED one.
    ev = build_event(_event_raw_default())  # city argument omitted
    assert ev.city is None
    assert ev.data_status == DataStatus.NEEDS_CHECK


def _event_raw_default():
    return RawCandidate(
        source="TEST", source_url="https://example.test",
        raw_title="贝多芬第五交响曲", raw_date_text="2026/09/16 19:30",
        raw_venue_text="上海音乐厅", raw_program_text="贝多芬第五交响曲",
        raw_page_content="",
    )


def test_explicit_none_city_is_needs_check():
    # Passing city=None (as opposed to defaulting it) yields a None city ->
    # NEEDS_CHECK. The trap is the silent default, not an explicit None.
    ev = build_event(_event_raw_default(), city=None)
    assert ev.city is None
    assert ev.data_status == DataStatus.NEEDS_CHECK


def test_invalid_date_is_needs_check():
    assert _event(raw_date_text="2026/13/40 19:30").data_status == DataStatus.NEEDS_CHECK


def test_invalid_time_is_needs_check():
    ev = _event(raw_date_text="2026/09/16 25:61")
    assert ev.event_date == "2026-09-16"
    assert ev.start_time is None
    assert ev.data_status == DataStatus.NEEDS_CHECK


def test_title_only_with_other_fields_missing_is_needs_check():
    # Only a title; everything else absent -> NEEDS_CHECK (missing date/city/
    # venue/time).
    ev = _event(raw_title="某某国乐团专场音乐会", raw_date_text=None,
                raw_venue_text=None, raw_program_text=None)
    assert ev.data_status == DataStatus.NEEDS_CHECK


def test_scope_none_forces_needs_check_even_when_fields_present():
    # A complete event whose text carries no classical/non-classical signal
    # gets music_scope None -> validate downgrades to NEEDS_CHECK.
    ev = _event(raw_title="某演出", raw_program_text="一些节目内容")
    assert ev.music_scope is None
    assert ev.data_status == DataStatus.NEEDS_CHECK
