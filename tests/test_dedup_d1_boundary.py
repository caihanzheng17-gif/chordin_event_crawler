"""
P1.1 / D1 — Shanghai cross-source dedup boundary regressions.

Targets the real D1 defect: a SHOAC event and a Le You event that are the SAME
real show but were kept as two records because
  1. the H3 city gate compared raw "上海市" vs "上海" (not canonicalized), and
  2. H5's missing-time branch required performer/program corroboration even for
     byte-identical cleaned titles.

The P1.1 patch fixes both minimally:
  - normalize_city() canonicalizes 上海市->上海 (also 北京市/广州市/深圳市) for
    the dedup city gate and the make_event_id fingerprint.
  - clean_title() strips a trailing separator-prefixed "M月D日" date form
    (e.g. "…音乐会·12月31日"), so the same show's cleaned titles become equal.
  - H5 gains a NARROW exact-title exception: clean_title similarity == 1.0 with
    same canonical city/date/venue and at least one side missing start_time
    merges even without auxiliary corroboration.

The guards below assert that ONLY this narrow capability was added — every other
dedup protection (different time / different date / different venue / missing
date / conflicting aux) is unchanged.
"""
import pytest

from chordins_core.pipeline.dedup import is_probable_duplicate, clean_title
from chordins_core.pipeline.normalize import normalize_city


def _ev(date, time, title, city="上海", venue="上海东方艺术中心",
        prog=None, perf=None):
    return {
        "event_date": date, "start_time": time, "city": city, "venue": venue,
        "event_name": title, "program": prog, "performers": perf,
    }


# --- Test 1: 上海市 vs 上海, exact clean title, one side missing time -> True ---

def test_1_city_variant_exact_title_one_missing_time_merges():
    # Real D1 shape: SHOAC writes 上海市 with a time; Le You writes 上海 without.
    shoac = _ev("2026-12-31", "22:30", "【跨年专场】2027新年音乐会", city="上海市")
    leyou = _ev("2026-12-31", None, "【跨年专场】2027新年音乐会·12月31日", city="上海")
    assert is_probable_duplicate(shoac, leyou)
    assert is_probable_duplicate(leyou, shoac)  # symmetric


# --- Test 2: same city, exact clean title, BOTH times missing -> True ---------

def test_2_both_times_missing_exact_title_merges():
    a = _ev("2026-12-31", None, "【跨年专场】2027新年音乐会", city="上海")
    b = _ev("2026-12-31", None, "【跨年专场】2027新年音乐会·12月31日", city="上海")
    assert is_probable_duplicate(a, b)


# --- Test 3: title similarity 0.8~0.9, no aux -> False ------------------------

def test_3_sub_1_0_title_no_aux_does_not_merge():
    # Clean titles differ (not exactly equal) -> precision-first, no aux -> no.
    a = _ev("2026-09-29", None, "时间里的莫扎特专场", venue="捷豹上海交响音乐厅")
    b = _ev("2026-09-29", "18:30", "晚高峰音乐会1：时间里的莫扎特丨上海交响乐团/音乐季",
            venue="捷豹上海交响音乐厅")
    # sanity: cleaned titles are genuinely sub-1.0 (the exception must NOT fire)
    assert clean_title(a["event_name"]) != clean_title(b["event_name"])
    assert not is_probable_duplicate(a, b)


# --- Test 4: same date/venue/title but explicit 19:00 vs 20:00 -> False --------

def test_4_different_explicit_times_never_merge():
    a = _ev("2026-09-29", "19:00", "某音乐会", prog="p")
    b = _ev("2026-09-29", "20:00", "某音乐会", prog="p")
    assert not is_probable_duplicate(a, b)


# --- Test 5: different date, same venue/title -> False -------------------------

def test_5_different_date_never_merges():
    a = _ev("2026-09-29", None, "某音乐会")
    b = _ev("2026-09-30", None, "某音乐会")
    assert not is_probable_duplicate(a, b)


# --- Test 6: same date, different venue, same title -> False ------------------

def test_6_different_venue_never_merges():
    a = _ev("2026-09-29", None, "某音乐会", venue="上海东方艺术中心")
    b = _ev("2026-09-29", None, "某音乐会", venue="上海音乐厅")
    assert not is_probable_duplicate(a, b)


# --- Test 7: missing date (H3 preserved) -> False -----------------------------

def test_7_missing_date_never_merges():
    undated = _ev(None, None, "某音乐会")
    dated = _ev("2026-09-29", None, "某音乐会")
    assert not is_probable_duplicate(undated, dated)
    assert not is_probable_duplicate(dated, undated)


# --- Test 8: city canonicalization ---------------------------------------------

def test_8_city_canonicalization():
    assert normalize_city("上海市") == normalize_city("上海")
    assert normalize_city("北京市") == normalize_city("北京")
    assert normalize_city("广州市") == normalize_city("广州")
    assert normalize_city("深圳市") == normalize_city("深圳")
    # R1 (2026-12-09, owner 决策): 南京 suffixed/ bare forms unify for dedup.
    assert normalize_city("南京市") == normalize_city("南京")
    # R1-E (2026-12-09, owner 决策): 天津 suffixed/ bare forms unify for dedup.
    assert normalize_city("天津市") == normalize_city("天津")
    # ZJSO (2026-12-15, owner 决策): 杭州 suffixed/ bare forms unify for dedup.
    assert normalize_city("杭州市") == normalize_city("杭州")
    # Unknown cities pass through unchanged (never invent data)
    assert normalize_city("桂林市") == "桂林市"
    assert normalize_city(None) is None
    # Canonical city makes the city gate pass for the 上海市/上海 pair specifically
    assert is_probable_duplicate(
        _ev("2026-12-31", None, "相同音乐会", city="上海市"),
        _ev("2026-12-31", None, "相同音乐会", city="上海"),
    )
    # R1: same for the 南京市/南京 pair.
    assert is_probable_duplicate(
        _ev("2026-12-31", None, "相同音乐会", city="南京市"),
        _ev("2026-12-31", None, "相同音乐会", city="南京"),
    )


# --- Test 9: existing H4 (explicit equal times + corroboration) unchanged -----

def test_9_h4_explicit_equal_time_behavior_unchanged():
    # Both sides have the same explicit time -> H4 path (no clean_title needed).
    a = _ev("2026/09/22", "19:30", "20260922哈德利希小提琴独奏音乐会",
            venue="捷豹上海交响音乐厅", prog="哈德利希", perf="哈德利希")
    b = _ev("2026/09/22", "19:30", "哈德利希小提琴独奏音乐会丨上海交响乐团音乐季",
            venue="捷豹上海交响音乐厅", prog="哈德利希", perf="哈德利希")
    assert is_probable_duplicate(a, b)


# --- Test 10: other dedup guards preserved -------------------------------------

def test_10_conflicting_aux_blocks_exact_title():
    # P1.1's exact-title exception must NOT bypass a clearly-conflicting aux
    # field: same exact title but conflicting programs -> NOT a duplicate.
    a = _ev("2026-09-29", None, "小提琴独奏音乐会", venue="捷豹上海交响音乐厅", prog="巴赫无伴奏大提琴组曲")
    b = _ev("2026-09-29", None, "小提琴独奏音乐会", venue="捷豹上海交响音乐厅", prog="勃拉姆斯小提琴协奏曲")
    assert not is_probable_duplicate(a, b)


def test_10b_undated_vs_undated_never_merges():
    # H3 also covers undated-vs-undated: two events with no date never merge
    # even with identical titles — same as before the patch.
    a = _ev(None, None, "某音乐会")
    b = _ev(None, None, "某音乐会")
    assert not is_probable_duplicate(a, b)
