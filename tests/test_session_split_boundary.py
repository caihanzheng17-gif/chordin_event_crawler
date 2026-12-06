"""
Session-split boundary regression tests (task asset expansion).

These RECORD current behavior of pipeline/session_split.py — they are NOT
spec-driven assertions to be "fixed". If a case below surprises you, that
surprise is the point: it documents exactly what the simple regex-based
splitter does today so we can judge later whether it needs a change.

Notably (verified):
- Cross-year sequences (12月31日 -> 1月1日) are all captured, but the splitter
  itself carries no year. Year assignment is downstream (build_event year_hint),
  which applies ONE year to every session — so a 12月31日/1月1日 pair would both
  land in the same year unless downstream special-cases it. See test_validate/
  build tests for that downstream behavior.
- "N月N日" is required; dotted "9.16 / 9.17" is NOT matched.
- Extra Chinese interleaved between date and a time (e.g. （周五）) breaks the
  time capture: the regex only allows optional whitespace between 日 and HH:MM.
"""
import pytest

from chordins_core.pipeline.session_split import split_sessions


# --- A. Date/time combinations ----------------------------------------------

def test_same_day_multiple_times_yields_multiple_sessions():
    raw = (
        "9月16日19:30第一场\n"
        "节目A\n"
        "9月16日20:30第二场\n"
        "节目B\n"
    )
    sessions = split_sessions(raw)
    assert len(sessions) == 2
    assert [(s.month, s.day, s.time) for s in sessions] == [
        (9, 16, "19:30"),
        (9, 16, "20:30"),
    ]
    assert "节目A" in sessions[0].body
    assert "节目B" in sessions[1].body


def test_multiple_days_same_time_yields_multiple_sessions():
    raw = (
        "9月16日19:30\n"
        "节目A\n"
        "9月17日19:30\n"
        "节目B\n"
    )
    sessions = split_sessions(raw)
    assert len(sessions) == 2
    assert [(s.month, s.day, s.time) for s in sessions] == [
        (9, 16, "19:30"),
        (9, 17, "19:30"),
    ]


def test_consecutive_days_16_17_18():
    raw = (
        "9月16日\n节目A\n"
        "9月17日\n节目B\n"
        "9月18日\n节目C\n"
    )
    sessions = split_sessions(raw)
    assert [(s.month, s.day) for s in sessions] == [(9, 16), (9, 17), (9, 18)]


def test_full_year_prefixed_date_is_not_matched():
    # "2026年9月16日": the regex anchors on "(\d{1,2})月(\d{1,2})日"; the
    # leading "2026年" is not consumed and the digit-run "16" still matches,
    # so this yields a valid (9,16) session. This records CURRENT behavior.
    raw = "2026年9月16日19:30\n节目A\n"
    sessions = split_sessions(raw)
    assert [(s.month, s.day, s.time) for s in sessions] == [(9, 16, "19:30")]


def test_dotted_date_only_is_not_matched():
    # "9.16 / 9.17" does not contain "N月N日" -> no sessions. Current behavior.
    raw = "9.16 / 9.17"
    assert split_sessions(raw) == []


def test_cross_year_pair_is_split_but_carries_no_year():
    raw = (
        "2026年12月31日19:30\n"
        "节目A\n"
        "2027年1月1日19:30\n"
        "节目B\n"
    )
    sessions = split_sessions(raw)
    # Both captured; the splitter itself has no notion of year (no year rollover).
    assert [(s.month, s.day, s.time) for s in sessions] == [
        (12, 31, "19:30"),
        (1, 1, "19:30"),
    ]


def test_yearless_cross_new_year_pair():
    raw = (
        "12月31日19:30\n节目A\n"
        "1月1日19:30\n节目B\n"
    )
    sessions = split_sessions(raw)
    assert [(s.month, s.day, s.time) for s in sessions] == [
        (12, 31, "19:30"),
        (1, 1, "19:30"),
    ]


def test_14_00_time_captured():
    assert split_sessions("9月16日14:00\n节目A\n")[0].time == "14:00"


def test_19_15_time_captured():
    assert split_sessions("9月16日19:15\n节目A\n")[0].time == "19:15"


# --- Missing tokens ----------------------------------------------------------

def test_time_missing_yields_none():
    sessions = split_sessions("9月16日\n节目A\n")
    assert sessions[0].time is None
    assert sessions[0].month == 9 and sessions[0].day == 16


def test_date_only_header_in_text_block():
    # Header appears alone within prose; still matched.
    sessions = split_sessions("本场演出将于9月16日举行。\n")
    assert [(s.month, s.day) for s in sessions] == [(9, 16)]


def test_interleaved_chinese_breaks_time_capture():
    # "9月16日（周五）19:15" — the regex allows only optional whitespace
    # between 日 and HH:MM, so the （周五） token stops the time match.
    sessions = split_sessions("9月16日（周五）19:15\n节目A\n")
    assert [(s.month, s.day, s.time) for s in sessions] == [(9, 16, None)]


def test_no_session_header_returns_empty():
    assert split_sessions("这是一场演出，没有任何日期标题。") == []
