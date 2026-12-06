from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import is_probable_duplicate
from chordins_core.fixtures.synthetic_cases import CROSS_SOURCE_A, CROSS_SOURCE_B


def _candidate(d):
    return RawCandidate(
        source=d["source"],
        source_url="https://example.test/" + d["source"],
        raw_title=d["raw_title"],
        raw_date_text=d["raw_date_text"],
        raw_venue_text=d["raw_venue_text"],
        raw_performer_text=d["raw_performer_text"],
        raw_program_text=d["raw_program_text"],
        raw_page_content="",
    )


def test_same_event_from_two_sources_is_flagged_as_duplicate():
    event_a = build_event(_candidate(CROSS_SOURCE_A), year_hint=2026)
    event_b = build_event(_candidate(CROSS_SOURCE_B), year_hint=2026)

    assert is_probable_duplicate(event_a.to_dict(), event_b.to_dict())


def test_different_dates_are_not_duplicates():
    event_a = build_event(_candidate(CROSS_SOURCE_A), year_hint=2026)
    other = dict(CROSS_SOURCE_B)
    other["raw_date_text"] = "2026-12-02 19:30"
    event_b = build_event(_candidate(other), year_hint=2026)

    assert not is_probable_duplicate(event_a.to_dict(), event_b.to_dict())
