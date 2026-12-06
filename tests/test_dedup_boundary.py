"""
Dedup boundary regression tests (task asset expansion).

Records what pipeline/dedup.py treats as "the same real-world Event" today.
The fingerprint is (city, event_date, start_time, normalized venue,
normalized event_name) — venue_hall and project identity are NOT part of it.
Same-slot events are duplicates only if their normalized name similarity
(SequenceMatcher.ratio) >= 0.8.

These tests document that boundary; they do not "fix" dedup (out of scope).
"""
import pytest

from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import is_probable_duplicate, make_event_id


def _event(name="贝多芬第五交响曲", date="2026/09/16 19:30", venue="上海音乐厅",
           venue_hall=None, city="上海", source="A", program="贝多芬第五交响曲"):
    raw_venue = venue if not venue_hall else venue + venue_hall
    c = RawCandidate(
        source=source,
        source_url="https://example.test/" + source,
        raw_title=name,
        raw_date_text=date,
        raw_venue_text=raw_venue,
        raw_program_text=program,
        raw_page_content="",
    )
    return build_event(c, city=city)


def test_identical_event_is_duplicate():
    a, b = _event(), _event()
    assert is_probable_duplicate(a.to_dict(), b.to_dict())
    assert a.event_id == b.event_id


def test_same_slot_name_differs_but_similar_is_duplicate():
    # Same city/date/time/venue; name differs only by a suffix "音乐会" ->
    # high similarity -> duplicate.
    a = _event(name="贝多芬第五交响曲")
    b = _event(name="贝多芬第五交响曲音乐会")
    assert is_probable_duplicate(a.to_dict(), b.to_dict())


def test_same_slot_completely_different_name_not_duplicate():
    # Distinct titles AND distinct programs -> genuinely different events.
    # (Under the H4 fix, identical program text on both sides would corroborate
    # a fuzzy title, so the fixtures use distinct programs to keep this a real
    # "different event" case.)
    a = _event(name="贝多芬第五交响曲", program="贝多芬第五交响曲")
    b = _event(name="舒伯特第九交响曲", program="舒伯特第九交响曲")
    assert not is_probable_duplicate(a.to_dict(), b.to_dict())


def test_same_name_different_date_not_duplicate():
    a = _event(date="2026/09/16 19:30")
    b = _event(date="2026/09/17 19:30")
    assert not is_probable_duplicate(a.to_dict(), b.to_dict())


def test_same_name_same_date_different_time_not_duplicate():
    a = _event(date="2026/09/16 19:30")
    b = _event(date="2026/09/16 20:00")
    assert not is_probable_duplicate(a.to_dict(), b.to_dict())


def test_same_project_different_sessions_are_not_duplicate():
    # Multi-session project: same name, different concrete date+time slots.
    a = _event(date="2026/09/16 19:30")
    b = _event(date="2026/09/18 19:30")
    assert not is_probable_duplicate(a.to_dict(), b.to_dict())


def test_different_venue_hall_is_still_flagged_duplicate():
    # venue_hall is NOT in the fingerprint. 国家大剧院音乐厅 vs 小剧场 split to
    # the same base venue ("国家大剧院") -> duplicate. This documents risk #2.
    a = _event(venue="国家大剧院", venue_hall="音乐厅", city="北京")
    b = _event(venue="国家大剧院", venue_hall="小剧场", city="北京")
    assert a.venue == b.venue == "国家大剧院"
    assert a.venue_hall == "音乐厅"
    assert b.venue_hall == "小剧场"
    assert is_probable_duplicate(a.to_dict(), b.to_dict())


def test_two_sources_same_event_is_duplicate():
    a = _event(source="NCPA", name="王健大提琴独奏音乐会", program="巴赫无伴奏大提琴组曲")
    b = _event(source="TICKET", name="王健 大提琴独奏音乐会", program="巴赫：无伴奏大提琴组曲")
    assert is_probable_duplicate(a.to_dict(), b.to_dict())


def test_make_event_id_ignores_venue_hall():
    id_a = make_event_id("北京", "2026-09-16", "19:30", "国家大剧院", "某音乐会")
    id_b = make_event_id("北京", "2026-09-16", "19:30", "国家大剧院", "某音乐会")
    assert id_a == id_b
    # Same inputs, different hall string argument is not even a parameter ->
    # hall cannot influence the id by construction (one string arg for venue).
    assert len(id_a) == 16


def test_make_event_id_collapses_punctuation_only_venue_difference():
    # _norm drops separators, so "上海·音乐厅" and "上海音乐厅" (differ only by
    # a "·") collapse to the same key / event_id.
    id_a = make_event_id("上海", "2026-09-16", "19:30", "上海·音乐厅", "某音乐会")
    id_b = make_event_id("上海", "2026-09-16", "19:30", "上海音乐厅", "某音乐会")
    assert id_a == id_b
    # But genuine extra text ("东厅") is NOT dropped -> ids differ.
    id_c = make_event_id("上海", "2026-09-16", "19:30", "上海音乐厅东厅", "某音乐会")
    assert id_c != id_a
