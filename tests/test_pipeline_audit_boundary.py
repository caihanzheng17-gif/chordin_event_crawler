"""
Pipeline audit boundary regression tests (2026-09-13 audit baseline).

These RECORD current behavior of the shared pipeline for risks that the real
sources have actually exposed, per the audit scope. They are observations, not
fixes — if a case below looks wrong, that is the point: it pins down the exact
current behavior so the "fix / don't fix" decision for the next phase is made
against evidence, not vibes.

Each test docstring names the risk (by the audit's numbering) and any existing
coverage gap it fills. Targets:

  R1  cross-year: a multi-session project spanning New Year assigns ONE
      year_hint to every session, so a 1月1日 session mis-dates into the
      previous year when year_hint isn't bumped. Meant to expose this at the
      downstream build_event level (session_split tests only assert the
      splitter carries no year).
  R2  city-default pollution: an omitted `city` silently becomes 北京 in the
      fingerprint, so the same real Shanghai event gets a different event_id
      than the correctly-tagged copy and never dedups (and it still VERIFIES).
  R3  TBA dead-path: normalize_time("待公布") returns the token, but validate
      now treats it as non-present (aligned with dedup), so a TBA start_time can
      never on its own VERIFY an event. No build_event path produces a TBA
      start_time today either, so the §17 TBA case remains unreachable — but the
      VERIFY hazard is closed regardless.
  R4  NCPA hall-token leak: the NCPA hall suffix list is applied generically,
      so "上海音乐厅" splits into venue="上海" + hall="音乐厅".
  R5  venue_hall NOT in the fingerprint -> two genuinely different concerts in
      different halls of one venue collapse to the same event_id AND pass the
      name-similarity gate (mis-merge).
  R6  missing-date fingerprint collision: an undated event's event_date=None
      becomes "" in the fingerprint, so ANY two undated events with the same
      name/venue/time share an id and are flagged duplicates (mis-merge).
  R7  dedup compares ONLY event_name for similarity (program/performer are
      ignored despite the module docstring) -> same real event whose titles
      differ past threshold across sources is MISSED (漏合并).
  R8  validate REQUIRED_FOR_VERIFIED gate: start_time="待公布" is now treated
      as non-present (TBA placeholder), consistent with dedup, so it cannot
      VERIFY. Confirms which fields are / are not required (program, performers,
      price, hall, source are NOT required).
"""
import pytest

from chordins_core.models.event import DataStatus, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import is_probable_duplicate, make_event_id
from chordins_core.pipeline.normalize import normalize_time, split_venue
from chordins_core.pipeline.dedup import _norm


def _cand(raw_date_text, title="贝多芬第五交响曲", venue="上海音乐厅",
          program="贝多芬第五交响曲", city="上海", time_hint=None):
    return build_event(
        RawCandidate(
            source="AUDIT", source_url="https://example.test/audit",
            raw_title=title, raw_date_text=raw_date_text, raw_venue_text=venue,
            raw_program_text=program, raw_page_content="",
        ),
        city=city, year_hint=time_hint,
    )


# --- R1: cross-year downstream mis-dating ------------------------------------

def test_cross_year_pair_both_land_in_year_hint_years():
    """A project spanning 12月31日 -> 1月1日 built with a single year_hint gives
    BOTH sessions that year: the 1月1日 one is mis-dated one year late. The
    splitter carries no year (see test_session_split), so the whole burden is on
    the year_hint — which upstream NCPA applies once per project."""
    dec31 = _cand("12月31日 19:30", time_hint=2026)
    jan1 = _cand("1月1日 19:30", time_hint=2026)
    assert dec31.event_date == "2026-12-31"
    # Risk: 1月1日 of the NEXT year is stamped 2026, not 2027.
    assert jan1.event_date == "2026-01-01"


def test_full_year_date_strings_stay_correctly_distinct():
    """Where the source itself carries the full year (SHOAC/anticket/leyou),
    year_hint is ignored and the string's own year wins — so no cross-year bug
    for those adapters. This delimits R1 to the session-split/NCPA path."""
    a = _cand("2026/12/31 19:30", time_hint=1999)
    b = _cand("2027/01/01 19:30", time_hint=1999)
    assert a.event_date == "2026-12-31"
    assert b.event_date == "2027-01-01"
    assert a.event_date != b.event_date


# --- H2 (fixed): build_event no longer defaults city to 北京 ------------------
# Regression contract for the P0-1 city fix.

def test_h2_omitted_city_is_none_and_needs_check():
    ev = build_event(RawCandidate(
        source="H2", raw_title="贝多芬第五交响曲",
        raw_date_text="2026/09/16 19:30", raw_venue_text="上海音乐厅",
        raw_program_text="贝多芬第五交响曲", raw_page_content="",
    ))  # city omitted
    assert ev.city != "北京"
    assert ev.city is None
    assert ev.data_status == DataStatus.NEEDS_CHECK


def test_h2_explicit_none_city_is_needs_check():
    ev = build_event(RawCandidate(
        source="H2", raw_title="贝多芬第五交响曲",
        raw_date_text="2026/09/16 19:30", raw_venue_text="上海音乐厅",
        raw_program_text="贝多芬第五交响曲", raw_page_content="",
    ), city=None)
    assert ev.city is None
    assert ev.data_status == DataStatus.NEEDS_CHECK


def test_h2_explicit_shanghai_keeps_verified():
    ev = build_event(RawCandidate(
        source="H2", raw_title="贝多芬第五交响曲",
        raw_date_text="2026/09/16 19:30", raw_venue_text="上海音乐厅",
        raw_program_text="贝多芬第五交响曲", raw_page_content="",
    ), city="上海")
    assert ev.city == "上海"
    assert ev.data_status == DataStatus.VERIFIED


# --- R2: city-default pollution in the fingerprint ----------------------------

def test_omitted_city_is_none_and_cannot_pollute_dedup():
    """Same real event (venue 上海音乐厅): with the city fix, an omitted city
    yields city=None (NEEDS_CHECK), and the explicit-上海 copy keeps 上海.
    The None-copy no longer silently duplicates as Beijing and no longer
    VERIFIES with a wrong city tag."""
    omitted = build_event(RawCandidate(
        source="AUDIT", raw_title="贝多芬第五交响曲",
        raw_date_text="2026/09/16 19:30", raw_venue_text="上海音乐厅",
        raw_program_text="贝多芬第五交响曲", raw_page_content="",
    ))  # city omitted
    explicit = _cand("2026/09/16 19:30", city="上海")
    assert omitted.city is None
    assert explicit.city == "上海"
    assert omitted.data_status == DataStatus.NEEDS_CHECK
    assert explicit.data_status == DataStatus.VERIFIED


def test_city_is_part_of_the_fingerprint():
    """city participates in the fingerprint (dedup has no per-source city
    source), so identical date/time/venue/name but different city => distinct."""
    sh = _cand("2026/09/16 19:30", city="上海")
    bj = _cand("2026/09/16 19:30", city="北京")
    assert sh.event_id != bj.event_id
    assert not is_probable_duplicate(sh.to_dict(), bj.to_dict())


# --- R3: TBA 待公布 dead-path --------------------------------------------------

def test_normalize_time_accepts_tba_token():
    """normalize_time("待公布") returns the token itself (never guesses a time)."""
    assert normalize_time("待公布") == "待公布"


def test_build_event_never_produces_tba_start_time():
    """BUT no build_event path feeds a bare '待公布' into normalize_time: the
    full-date regex only extracts HH:MM, and the N月N日 branch passes None.
    So the §17 TBA case is currently unreachable -> start_time None, NEEDS_CHECK,
    and the token string is never stored."""
    via_full = build_event(RawCandidate(
        source="AUDIT", raw_title="x", raw_date_text="2026/09/16 待公布",
        raw_venue_text="v", raw_page_content="",
    ), city="上海")
    assert via_full.start_time is None
    assert via_full.data_status == DataStatus.NEEDS_CHECK


def test_tba_token_does_not_verify_if_it_were_reachable():
    """validate's `_is_present` now treats the TBA placeholder as non-present
    (aligned with dedup, which already excludes '待公布' as non-concrete). So IF
    a start_time ever held '待公布', it would NOT on its own satisfy the
    VERIFIED required-field gate — the hazard documented in R3 is closed."""
    from chordins_core.pipeline.validate import _is_present
    assert _is_present("待公布") is False
    assert _is_present("待核") is False      # same non-concrete placeholder class
    assert _is_present("19:30") is True      # a real time still counts


# --- R4: NCPA hall-token leak into generic splitting --------------------------

def test_shanghai_music_hall_kept_whole():
    venue, hall = split_venue("上海音乐厅")
    assert venue == "上海音乐厅" and hall is None


def test_dongfang_art_center_canonicalized():
    venue, hall = split_venue("东方艺术中心")
    assert venue == "上海东方艺术中心" and hall is None


# --- R5: venue_hall excluded from fingerprint (cross-hall mis-merge) ----------

def test_same_venue_different_halls_collapse():
    """Two genuinely different concerts in 音乐厅 vs 小剧场 of the same venue,
    same date/time, same title -> SAME event_id and flagged duplicate."""
    hall_music = build_event(RawCandidate(
        source="AUDIT", raw_title="某某交响音乐会",
        raw_date_text="2026/09/16 19:30", raw_venue_text="国家大剧院音乐厅",
        raw_program_text="贝多芬第五交响曲", raw_page_content="",
    ), city="北京")
    hall_small = build_event(RawCandidate(
        source="AUDIT", raw_title="某某交响音乐会",
        raw_date_text="2026/09/16 19:30", raw_venue_text="国家大剧院小剧场",
        raw_program_text="贝多芬第五交响曲", raw_page_content="",
    ), city="北京")
    assert hall_music.venue == hall_small.venue == "国家大剧院"
    assert hall_music.venue_hall == "音乐厅"
    assert hall_small.venue_hall == "小剧场"
    assert hall_music.event_id == hall_small.event_id  # venue_hall not in key
    assert is_probable_duplicate(hall_music.to_dict(), hall_small.to_dict())


# --- H3 (fixed): undated events are never deduped -----------------------------
# Regression contract for the P1-3 H3 fix.

def _audit_cand(date, title, venue="上海音乐厅", program=None, performers=None, city="上海"):
    return build_event(RawCandidate(
        source="H34", raw_title=title, raw_date_text=date, raw_venue_text=venue,
        raw_program_text=program, raw_performer_text=performers, raw_page_content="",
    ), city=city)


def test_h3_undated_vs_undated_not_duplicate():
    a = _audit_cand(None, "新年交响音乐会", program="新年交响音乐会")
    b = _audit_cand(None, "新年交响音乐会", program="新年交响音乐会")
    assert a.event_date is None and b.event_date is None
    assert not is_probable_duplicate(a.to_dict(), b.to_dict())


def test_h3_dated_vs_undated_not_duplicate():
    dated = _audit_cand("2026/12/31 19:30", "新年交响音乐会")
    undated = _audit_cand(None, "新年交响音乐会")
    assert not is_probable_duplicate(dated.to_dict(), undated.to_dict())
    assert not is_probable_duplicate(undated.to_dict(), dated.to_dict())


def test_h3_dated_same_slot_similar_title_is_duplicate():
    a = _audit_cand("2026/12/31 19:30", "新年交响音乐会")
    b = _audit_cand("2026/12/31 19:30", "新年交响音乐会")
    assert is_probable_duplicate(a.to_dict(), b.to_dict())


def test_h3_dated_different_date_not_duplicate():
    a = _audit_cand("2026/12/31 19:30", "新年交响音乐会")
    b = _audit_cand("2027/01/01 19:30", "新年交响音乐会")
    assert not is_probable_duplicate(a.to_dict(), b.to_dict())


# --- H4 (fixed): performers/program corroborate a fuzzy title -----------------
# Real case: same SSO Shanghai concert titled differently across sources, but
# with corroborating performers/program.

def test_h4_real_case_divergent_titles_are_duplicate():
    a = _audit_cand("2026/09/22 19:30", "20260922哈德利希小提琴独奏音乐会",
                    program="哈德利希小提琴独奏音乐会", performers="奥古斯丁·哈德利希")
    b = _audit_cand("2026/09/22 19:30", "哈德利希小提琴独奏音乐会丨上海交响乐团音乐季",
                    program="哈德利希小提琴独奏音乐会", performers="奥古斯丁·哈德利希")
    assert is_probable_duplicate(a.to_dict(), b.to_dict())


def test_h4_clearly_conflicting_auxiliary_blocks_merge():
    # Same title/slot but clearly different performers AND program -> different
    # real events -> must NOT merge despite the identical title.
    a = _audit_cand("2026/09/22 19:30", "小提琴独奏音乐会",
                    program="巴赫无伴奏大提琴组曲", performers="王健")
    b = _audit_cand("2026/09/22 19:30", "小提琴独奏音乐会",
                    program="勃拉姆斯小提琴协奏曲", performers="宁峰")
    assert a.event_name == b.event_name
    assert not is_probable_duplicate(a.to_dict(), b.to_dict())


def test_h4_missing_auxiliary_is_neutral_not_a_rejection():
    # Program present on one side, None on the other: the None is UNKNOWN, not a
    # conflict. Title is itself a strong match -> still a duplicate.
    a = _audit_cand("2026/09/22 19:30", "哈德利希小提琴独奏音乐会", program="哈德利希小提琴独奏音乐会")
    b = build_event(RawCandidate(
        source="H34", raw_title="哈德利希小提琴独奏音乐会",
        raw_date_text="2026/09/22 19:30", raw_venue_text="上海音乐厅",
        raw_page_content="",
    ), city="上海")  # program=None
    assert b.program is None
    assert is_probable_duplicate(a.to_dict(), b.to_dict())


def test_h4_different_dates_still_not_duplicate():
    a = _audit_cand("2026/09/22 19:30", "哈德利希小提琴独奏音乐会", program="哈德利希小提琴独奏音乐会")
    b = _audit_cand("2026/09/23 19:30", "哈德利希小提琴独奏音乐会", program="哈德利希小提琴独奏音乐会")
    assert not is_probable_duplicate(a.to_dict(), b.to_dict())


# --- R6: missing-date fingerprint collision -----------------------------------

def test_two_undated_events_with_same_name_collapse():
    """With event_date None -> '' in the KEY (make_event_id), two separate
    undated events that share name/venue/time get the SAME event_id — the id
    collision remains (make_event_id is intentionally not touched by this fix).
    But is_probable_duplicate (the merge gate, H3-fixed) now refuses to merge
    any undated event, so they no longer collapse into one Event."""
    a = _cand(None, title="新年交响音乐会")
    b = _cand(None, title="新年交响音乐会")
    assert a.event_date is None and b.event_date is None
    assert a.event_id == b.event_id      # fingerprint collision still exists
    assert not is_probable_duplicate(a.to_dict(), b.to_dict())  # but no merge


def test_undated_vs_dated_same_name_not_duplicate():
    """Dated vs undated copy of the same-name event are NOT merged (one has a
    date, the other ''), so an undated TBA event and its dated sibling coexist —
    a dedup blind spot rather than an over-merge in this direction."""
    undated = _cand(None, title="新年交响音乐会")
    dated = _cand("2026/12/31 19:30", title="新年交响音乐会")
    assert not is_probable_duplicate(undated.to_dict(), dated.to_dict())


# --- R7: dedup compares only event_name (漏合并 source) -----------------------

def test_dedup_ignores_program_and_performers_for_similarity():
    """is_probable_duplicate compares ONLY event_name for similarity. The module
    docstring says 'event_name / performers / program', but the implementation
    never reads those fields. Two sources about the SAME concert whose titles
    diverge (subtitle vs work name) are thus MISSED as duplicates even with
    identical program text."""
    ev_a = _cand("2026/09/16 19:30", title="柴可夫斯基第一钢琴协奏曲专场")
    ev_b = build_event(RawCandidate(
        source="AUDIT2", raw_title="老柴之夜 第一钢协",
        raw_date_text="2026/09/16 19:30", raw_venue_text="上海音乐厅",
        raw_program_text="柴可夫斯基第一钢琴协奏曲", raw_page_content="",
    ), city="上海")
    assert ev_a.event_id != ev_b.event_id  # name differs -> different key
    assert is_probable_duplicate(ev_a.to_dict(), ev_b.to_dict()) is False


def test_norm_drops_separators_only_from_venue_time_name():
    """_norm collapses separators (· - — spaces) — that is the whole dedup
    normalization; nothing else is normalized (no full-width/half-width, no
    trad/simp), so genuine partial-name differences remain."""
    assert _norm("上海·音乐厅") == _norm("上海音乐厅")
    assert _norm("上海音乐厅东厅") != _norm("上海音乐厅")


# --- R8: validate gate (what is / is not required) ----------------------------

def test_price_hall_source_not_required_for_verified():
    """program/performers/price/venue_hall/source are NOT in
    REQUIRED_FOR_VERIFIED, so an event missing all of them still VERIFIES as
    long as date/time/city/venue/name/scope are present."""
    ev = build_event(RawCandidate(
        source="AUDIT", raw_title="贝多芬第五交响曲",
        raw_date_text="2026/09/16 19:30", raw_venue_text="上海音乐厅",
        raw_page_content="",
    ), city="上海")
    assert ev.data_status == DataStatus.VERIFIED


def test_required_field_boundary_documented():
    """The exact required set: event_date / start_time / city / venue /
    event_name / music_scope. Everything else is optional for VERIFIED."""
    from chordins_core.pipeline.validate import REQUIRED_FOR_VERIFIED
    assert sorted(REQUIRED_FOR_VERIFIED) == sorted([
        "event_date", "start_time", "city", "venue", "event_name", "music_scope",
    ])


# --- M2 (fixed): SSO event_id now uses the shared canonical hash ---------------
# Regression contract for the P1-4 M2 fix.

def test_m2_sso_event_id_is_canonical_hash_not_program_id():
    """sources/sso.py now sets Event.event_id via make_event_id (the same
    canonical 16-hex hash every other adapter uses), instead of the raw SSO
    program_id. So SSO events share one id namespace with NCPA/SHOAC/anticket/
    leyou and can dedup across sources by event_id."""
    import json, os
    from chordins_core.sources.sso import build_events
    p = os.path.join(os.path.dirname(__file__), "..", "chordins_core", "fixtures", "sso")
    def load(n):
        with open(os.path.join(p, n), encoding="utf-8") as f:
            return json.load(f)
    e = build_events(load("detail_21756.json"), load("price_21756.json"),
                     load("schedule_21756.json"))[0]
    expected = make_event_id(e.city or "", e.event_date or "", e.start_time or "",
                             e.venue or "", e.event_name or "")
    assert e.event_id == expected          # matches the canonical implementation
    assert e.event_id != "21756"           # no longer the raw program_id
    assert _is_hex16(e.event_id)           # 16-hex digest, like the others


def test_m2_same_sso_program_different_sessions_have_distinct_ids():
    """The same SSO program (one program_id) exposed over multiple concrete
    date/time sessions must carry DIFFERENT canonical event_ids, because
    dedup granularity is one concrete session -> one Event."""
    import os
    from chordins_core.sources.sso import build_events
    p = os.path.join(os.path.dirname(__file__), "..", "chordins_core", "fixtures", "sso")
    def load(n):
        import json
        with open(os.path.join(p, n), encoding="utf-8") as f:
            return json.load(f)
    multi_schedule = {
        "code": "0",
        "data": [
            {"playDate": "2026-09-18", "playTime": "19:30", "venueName": "主厅",
             "available": 0, "availableNum": 0, "usedStatusMsg": "已约满",
             "usedStatusCode": "full", "allowBuy": "Y", "showStatus": "Y"},
            {"playDate": "2026-09-19", "playTime": "14:00", "venueName": "主厅",
             "available": 5, "availableNum": 5, "usedStatusMsg": "售票中",
             "usedStatusCode": "selling", "allowBuy": "Y", "showStatus": "Y"},
        ],
    }
    events = build_events(load("detail_21756.json"), None, multi_schedule)
    assert len(events) == 2
    assert {e.event_date for e in events} == {"2026-09-18", "2026-09-19"}
    assert len({e.event_id for e in events}) == 2  # distinct per concrete session


def test_m2_source_program_id_still_accessible_on_object():
    """The source-level program_id is preserved on the DiscoveredProgram passed
    into build_events (not stored into any Event business field, per the frozen
    20-column schema)."""
    import json, os
    from chordins_core.sources.sso import build_events, DiscoveredProgram
    p = os.path.join(os.path.dirname(__file__), "..", "chordins_core", "fixtures", "sso")
    def load(n):
        with open(os.path.join(p, n), encoding="utf-8") as f:
            return json.load(f)
    program = DiscoveredProgram(program_id="21756", title="x")
    e = build_events(load("detail_21756.json"), None, None, program)[0]
    assert program.program_id == "21756"
    assert e.event_id != "21756"
    assert any(getattr(e, f) != "21756" for f in
               ("program", "event_name", "venue", "venue_hall"))  # not polluted


def _is_hex16(value):
    return len(value) == 16 and all(c in "0123456789abcdef" for c in value)


# --- R10: normalize edge cases ------------------------------------------------

def test_normalize_date_invalid_month_day_returns_none():
    from chordins_core.pipeline.normalize import normalize_date
    assert normalize_date(13, 1, 2026) is None
    assert normalize_date(2, 30, 2026) is None
    assert normalize_date(2, 29, 2026) is None      # non-leap year
    assert normalize_date(2, 29, 2024) == "2024-02-29"  # leap year ok
    assert normalize_date(1, 1, None) is None       # no year hint -> None


def test_build_event_rejects_illegal_cn_month():
    """'13月40日' with a year_hint yields no date (and thus NEEDS_CHECK), from
    the N月N日 path — same guarantee as the full-YYYY/MM/DD invalid path."""
    ev = build_event(RawCandidate(
        source="AUDIT", raw_title="x", raw_date_text="13月40日",
        raw_venue_text="v", raw_page_content="",
    ), city="上海", year_hint=2026)
    assert ev.event_date is None
    assert ev.data_status == DataStatus.NEEDS_CHECK


# =============================================================================
# Batch 2A — Shanghai venue normalization + fingerprint consistency
# =============================================================================


def _vp(raw_venue):
    """split_venue over a Shanghai canonical raw venue."""
    return split_venue(raw_venue)


def _build(raw_venue, title="音乐会", date="2026/09/22 19:30", city="上海",
           program="哈德利希小提琴独奏音乐会"):
    return build_event(RawCandidate(
        source="2A", raw_title=title, raw_date_text=date, raw_venue_text=raw_venue,
        raw_program_text=program, raw_page_content="",
    ), city=city)


# --- Normalization: canonical venue rules ------------------------------------

def test_2a_dongfang_art_center_aliases_unify():
    assert _vp("上海东方艺术中心") == ("上海东方艺术中心", None)
    assert _vp("东方艺术中心") == ("上海东方艺术中心", None)


def test_2a_grand_theatre_distinct_from_grand_opera_house():
    assert _vp("上海大剧院")[0] != _vp("上海大歌剧院")[0]
    assert _vp("上海大剧院") == ("上海大剧院", None)
    assert _vp("上海大歌剧院") == ("上海大歌剧院", None)


def test_2a_music_hall_distinct_from_heluting():
    assert _vp("上海音乐厅")[0] != _vp("贺绿汀音乐厅")[0]
    assert _vp("贺绿汀音乐厅") == ("贺绿汀音乐厅", None)  # never split 贺绿汀+音乐厅


def test_2a_shanghai_conservatory_opera_house_kept_whole():
    assert _vp("上音歌剧院") == ("上音歌剧院", None)  # never 上音+歌剧院


def test_2a_jaguar_sso_symphony_hall_kept_whole():
    assert _vp("捷豹上海交响音乐厅") == ("捷豹上海交响音乐厅", None)  # never 捷豹上海交响+音乐厅


def test_2a_grand_opera_house_kept_whole():
    assert _vp("上海大歌剧院") == ("上海大歌剧院", None)  # never 上海大+歌剧院


def test_2a_cadillac_music_hall_maps_to_shanghai_music_hall():
    assert _vp("凯迪拉克·上海音乐厅") == ("上海音乐厅", None)


def test_2a_dongfang_music_hall_from_suffix():
    assert _vp("东方艺术中心-音乐厅") == ("上海东方艺术中心", "东方音乐厅")
    assert _vp("东方艺术中心-歌剧厅") == ("上海东方艺术中心", "东方歌剧厅")


def test_2a_jaguar_venue_hall_from_suffix():
    assert _vp("捷豹上海交响音乐厅-演艺厅") == ("捷豹上海交响音乐厅", "演艺厅")


def test_2a_cadillac_music_cube_from_suffix():
    assert _vp("凯迪拉克·上海音乐厅-音乐立方") == ("上海音乐厅", "音乐立方")


# --- Fingerprint consistency: event_id venue == final Event.venue -------------

def _id_venue(event):
    """The venue that went into the event_id (recompute the canonical hash)."""
    return event.venue


def test_2a_leyou_no_override_is_consistent():
    ev = _build("捷豹上海交响音乐厅")
    assert make_event_id(ev.city or "", ev.event_date or "", ev.start_time or "",
                         ev.venue or "", ev.event_name or "") == ev.event_id


def test_2a_anticket_override_is_consistent():
    import json, os
    from chordins_core.sources.anticket import (discover, parse_detail, parse_program_metadata,
                                  parse_sessions, sessions_to_events)
    p = os.path.join(os.path.dirname(__file__), "..", "chordins_core", "fixtures", "anticket")
    def load(n):
        with open(os.path.join(p, n), encoding="utf-8") as f:
            return json.load(f)
    program = parse_detail(load("anticket_detail.json"), discover(load("anticket_discovery.json"))[0])
    events = sessions_to_events(program, parse_sessions(load("anticket_schedule.json")),
                                parse_program_metadata(load("anticket_detail.json")))
    for ev in events:
        assert make_event_id(ev.city or "", ev.event_date or "", ev.start_time or "",
                             ev.venue or "", ev.event_name or "") == ev.event_id


def test_2a_shoac_override_is_consistent():
    import json, os
    from chordins_core.sources.shoac import parse_show_detail_to_events
    from chordins_core.sources.shoac import DiscoveredShow
    p = os.path.join(os.path.dirname(__file__), "..", "chordins_core", "fixtures")
    def load(n):
        with open(os.path.join(p, n), encoding="utf-8") as f:
            return json.load(f)
    events = parse_show_detail_to_events(load("shoac_detail_multi.json"), DiscoveredShow(
        project_id="1291426021638946816", product_id="9831900",
        title="2027新年音乐会·12月31日"))
    assert events  # >0 events
    for ev in events:
        assert make_event_id(ev.city or "", ev.event_date or "", ev.start_time or "",
                             ev.venue or "", ev.event_name or "") == ev.event_id


def test_2a_sso_venue_is_consistent():
    # SSO builds Event directly (Batch 1) and does not override venue; its
    # event_id venue already equals the final Event.venue.
    import json, os
    from chordins_core.sources.sso import build_events
    p = os.path.join(os.path.dirname(__file__), "..", "chordins_core", "fixtures", "sso")
    def load(n):
        with open(os.path.join(p, n), encoding="utf-8") as f:
            return json.load(f)
    ev = build_events(load("detail_21756.json"), load("price_21756.json"),
                      load("schedule_21756.json"))[0]
    assert make_event_id(ev.city or "", ev.event_date or "", ev.start_time or "",
                         ev.venue or "", ev.event_name or "") == ev.event_id


# --- Cross-source dedup via canonical venue ----------------------------------

def test_2a_sso_leyou_jaguar_cross_source_dedup():
    # SSO 捷豹上海交响音乐厅 and LeYou 捷豹上海交响音乐厅 must dedup now that
    # normalization keeps the 音乐厅 suffix whole (previously leyou got split
    # to 捷豹上海交响, breaking the match).
    sso = _build("捷豹上海交响音乐厅", title="哈德利希小提琴独奏音乐会")
    ly = _build("捷豹上海交响音乐厅", title="哈德利希小提琴独奏音乐会")
    assert sso.venue == ly.venue == "捷豹上海交响音乐厅"
    assert is_probable_duplicate(sso.to_dict(), ly.to_dict())


def test_2a_anticket_leyou_grand_opera_house_cross_source_dedup():
    # Anticket and LeYou both surface 上海大歌剧院; the fingerprint must use the
    # same canonical venue (not a wrongly-split 上海大/歌剧院) so they dedup.
    a = _build("上海大歌剧院", title="大歌剧之夜")
    b = _build("上海大歌剧院", title="大歌剧之夜")
    assert a.venue == b.venue == "上海大歌剧院"
    assert is_probable_duplicate(a.to_dict(), b.to_dict())


def test_2a_grand_opera_house_vs_grand_theatre_not_duplicate():
    # 上海大歌剧院 and 上海大剧院 are DIFFERENT venues -> never dedup.
    a = _build("上海大歌剧院", title="歌剧")
    b = _build("上海大剧院", title="歌剧")
    assert a.venue != b.venue
    assert not is_probable_duplicate(a.to_dict(), b.to_dict())


# --- batch 2A NCPA + hall policy regressions ---------------------------------

def test_2a_ncpa_hall_split_still_works():
    # NCPA venue handling is unchanged (Shanghai resolution happens first, then
    # the NCPA generic split for non-Shanghai venues).
    assert _vp("国家大剧院音乐厅") == ("国家大剧院", "音乐厅")
    assert _vp("国家大剧院小剧场") == ("国家大剧院", "小剧场")


def test_2a_unknown_shanghai_hall_suffix_is_not_split_by_ncpa_list():
    # A Shanghai canonical venue with a hall suffix that is NOT in the known map
    # falls through (returns raw, hall=None) rather than inventing a split.
    assert _vp("上海大歌剧院-新厅") == ("上海大歌剧院-新厅", None)


def test_2a_different_venue_hall_still_flagged_duplicate_policy():
    # H5 is explicitly deferred: venue_hall is NOT in the fingerprint, so two
    # events in different halls of the same canonical venue on the same
    # date/time/title/venue still dedup. This documents the deferred policy.
    hall_a = _build("上海大剧院-大剧场", title="某某演出")
    hall_b = _build("上海大剧院-小剧场", title="某某演出")
    assert hall_a.venue == hall_b.venue == "上海大剧院"
    assert hall_a.event_id == hall_b.event_id
    assert is_probable_duplicate(hall_a.to_dict(), hall_b.to_dict())
