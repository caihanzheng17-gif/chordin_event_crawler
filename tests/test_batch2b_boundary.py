"""
Batch 2B boundary regression tests (2026-09).

Covers the final production implementation of:
  2B-1  identity: F (canonical) vs P (provisional) event_id, no schema change.
  H5    cross-source dedup when one side lacks an explicit start_time.
  clean_title  — comparison-only title cleaning for the time-missing branch.
  HR-2  split_venue trailing "-" pollution ("九棵树未来艺术中心-"
        -> "九棵树未来艺术中心").
  HR-3  lifecycle signals (official cancel/postpone/date-change; discovery-layer
        "取消" -> NEEDS_CHECK only; SOLD_OUT/CLOSED never -> CANCELLED).
"""
import pytest

from chordins_core.models.event import DataStatus, Event, EventStatus, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import clean_title, is_probable_duplicate, make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.normalize import split_venue


# --- 2B-1: F / P identity -----------------------------------------------------

def _id(city, date, time, venue, name, source=None, source_url=None):
    return make_event_id(city, date or "", time or "", venue, name,
                         source=source or "", source_url=source_url or "")


def test_complete_date_and_time_is_final_f_identity():
    """All canonical fields present -> F. F is source-agnostic: same real event
    across sources shares one id; source/source_url must not enter the key."""
    a = _id("上海", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1", "SSO", "sso://1")
    b = _id("上海", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1", "LEYOU", "leyou://1")
    c = _id("上海", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1")
    assert a == b == c          # cross-source canonical F id, source ignored


def test_missing_date_is_provisional_p():
    """Missing date -> P. P is source-local: distinct source_url -> distinct id
    even when venue/title are identical; same record is stable."""
    p_a = _id("上海", "", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1", "LEYOU", "leyou://a")
    p_b = _id("上海", "", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1", "LEYOU", "leyou://b")
    assert p_a != p_b
    assert p_a == _id("上海", "", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1", "LEYOU", "leyou://a")


def test_missing_time_is_provisional_p():
    """Missing start_time -> P, and distinct source_url stays distinct."""
    p_a = _id("上海", "2026-09-29", "", "捷豹上海交响音乐厅", "晚高峰音乐会1", "LEYOU", "leyou://a")
    p_b = _id("上海", "2026-09-29", "", "捷豹上海交响音乐厅", "晚高峰音乐会1", "LEYOU", "leyou://b")
    assert p_a != p_b


def test_tba_time_is_provisional_p():
    """A '待公布' (TBA) time is not a concrete time -> P, not F."""
    f = _id("上海", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "x")
    p = _id("上海", "2026-09-29", "待公布", "捷豹上海交响音乐厅", "x")
    assert p != f


def test_same_source_incomplete_identity_does_not_dangerously_collide():
    """Same source, same venue, same title, missing date, but DISTINCT records
    (different source_url) must NOT share one dangerous P id."""
    r1 = _id("上海", "", "", "捷豹上海交响音乐厅", "晚高峰音乐会1", "LEYOU", "https://www.meet-in-shanghai.net/cn/subj-a/slug-1")
    r2 = _id("上海", "", "", "捷豹上海交响音乐厅", "晚高峰音乐会1", "LEYOU", "https://www.meet-in-shanghai.net/cn/subj-b/slug-2")
    assert r1 != r2


def test_same_registered_label_repeated_produces_stable_p():
    """The same (source, source_url) repeated is the SAME record and must yield
    the SAME P id (compat with the audit 'fingerprint collision still exists'
    contract — no dangerous *new* collision on distinct records)."""
    a = _id("上海", "", "", "捷豹上海交响音乐厅", "晚高峰音乐会1", "LEYOU", "leyou://same")
    b = _id("上海", "", "", "捷豹上海交响音乐厅", "晚高峰音乐会1", "LEYOU", "leyou://same")
    assert a == b


def test_f_and_p_namespaces_never_collide():
    """F and P live in separate namespaces; an F id never equals a P id even
    for otherwise-identical field values."""
    f = _id("上海", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "x", "SSO", "sso://1")
    p = _id("上海", "2026-09-29", "", "捷豹上海交响音乐厅", "x", "SSO", "sso://1")
    assert f != p


def test_different_sources_complete_identity_share_f():
    """Two sources with a complete concrete slot -> identical F id (dedup
    friendliness preserved from M2 / Batch 1)."""
    a = _id("上海", "2026-09-29", "18:30", "上海大歌剧院", "大歌剧之夜", "ANTICKET", "a://1")
    b = _id("上海", "2026-09-29", "18:30", "上海大歌剧院", "大歌剧之夜", "LEYOU", "b://1")
    assert a == b


def test_complete_identity_still_canonical_16hex():
    a = _id("北京", "2026-09-16", "19:30", "国家大剧院", "某音乐会")
    assert len(a) == 16 and all(c in "0123456789abcdef" for c in a)


def test_venue_hall_never_enters_f():
    """venue_hall is not a make_event_id parameter -> cannot influence F by
    construction (R5 preserved)."""
    base = make_event_id("北京", "2026-09-16", "19:30", "国家大剧院", "某音乐会")
    assert base == make_event_id("北京", "2026-09-16", "19:30", "国家大剧院", "某音乐会")


# --- H5: cross-source dedup when a side lacks start_time ----------------------

def _ev(date, time, title, prog=None, perf=None, venue="捷豹上海交响音乐厅"):
    return {
        "event_date": date, "start_time": time, "city": "上海", "venue": venue,
        "event_name": title, "program": prog, "performers": perf,
    }


def test_h5_same_date_one_missing_time_strong_title_plus_confirm_merges():
    """SSO/LeYou-style: same date, SSO has a time + program, LeYou lacks time;
    strong clean title AND program corroboration -> probable duplicate."""
    a = _ev("2026-09-29", "", "晚高峰音乐会1：时间里的莫扎特", prog="时间里的莫扎特")
    b = _ev("2026-09-29", "18:30", "晚高峰音乐会1：时间里的莫扎特", prog="时间里的莫扎特")
    assert is_probable_duplicate(a, b)


def test_h5_same_date_one_missing_time_exact_title_merges():
    """P1.1 / D1: strong title that is EXACT after cleaning (clean_title
    similarity == 1.0), same date + venue, at least one side missing start_time,
    no performer/program corroboration -> now merges (the narrow exact-title
    exception). This replaces the old precision-first "title-only does not
    merge" behavior for the exact-title case only; titles below 1.0 still
    require corroboration (see the middle-title test below)."""
    a = _ev("2026-09-29", "", "晚高峰音乐会1：时间里的莫扎特", prog=None)
    b = _ev("2026-09-29", "18:30", "晚高峰音乐会1：时间里的莫扎特", prog="时间里的莫扎特")
    assert is_probable_duplicate(a, b)


def test_h5_same_date_one_missing_time_middle_title_no_merge():
    """Middle clean-title similarity (< 0.8) without a strong corroboration ->
    history: not merged."""
    a = _ev("2026-09-29", "", "时间里的莫扎特专场", prog="时间里的莫扎特")
    b = _ev("2026-09-29", "18:30", "晚高峰音乐会1：时间里的莫扎特丨上海交响音乐团/音乐季", prog="时间里的莫扎特")
    assert not is_probable_duplicate(a, b)


def test_h5_same_date_different_explicit_times_never_merge():
    """Both sides have explicit but DIFFERENT times -> never merged despite
    identical titles (existing time-conflict protection preserved)."""
    a = _ev("2026-09-29", "19:30", "某音乐会", prog="p")
    b = _ev("2026-09-29", "19:15", "某音乐会", prog="p")
    assert not is_probable_duplicate(a, b)


def test_h5_missing_date_never_merges():
    """H3 is NOT relaxed: any missing event_date still never merges, even in the
    time-missing branch."""
    undated = _ev(None, "", "晚高峰音乐会1", prog="p")
    dated = _ev("2026-09-29", "18:30", "晚高峰音乐会1", prog="p")
    assert not is_probable_duplicate(undated, dated)
    assert not is_probable_duplicate(dated, undated)


def test_h5_conflicting_aux_blocks_even_strong_title():
    """Clearly conflicting program on both sides blocks a strong title in the
    time-missing branch too."""
    a = _ev("2026-09-29", "", "小提琴独奏音乐会", prog="巴赫无伴奏大提琴组曲")
    b = _ev("2026-09-29", "", "小提琴独奏音乐会", prog="勃拉姆斯小提琴协奏曲")
    assert not is_probable_duplicate(a, b)


def test_h5_explicit_equal_times_still_h4_behavior():
    """Both explicit equal times still run the plain H4 path (no clean_title
    involvement) — unchanged behavior."""
    a = _ev("2026/09/22", "19:30", "20260922哈德利希小提琴独奏音乐会", prog="哈德利希", perf="哈德利希")
    b = _ev("2026/09/22", "19:30", "哈德利希小提琴独奏音乐会丨上海交响乐团音乐季", prog="哈德利希", perf="哈德利希")
    assert is_probable_duplicate(a, b)


# --- clean_title --------------------------------------------------------------

def test_clean_title_real_noise_cases():
    # 丨-series/promo tail (SSO vs Le You real case)
    assert clean_title("晚高峰音乐会1：时间里的莫扎特丨上海交响音乐团/音乐季") == \
        "晚高峰音乐会1：时间里的莫扎特"
    # （取消）+ date stamp; the glued title year is left intact (conservative)
    assert clean_title("（取消）20260307 2026唯美经典名曲音乐会《梁祝》") == \
        "2026唯美经典名曲音乐会《梁祝》"
    # leading cancel word
    assert clean_title("取消  未来大师：梦幻瞬间——安娜斯塔西娅·沃尔乔克钢琴独奏音乐会") == \
        "未来大师：梦幻瞬间——安娜斯塔西娅·沃尔乔克钢琴独奏音乐会"
    # 已取消
    assert clean_title("已取消 孙楚泊音乐会") == "孙楚泊音乐会"
    # trailing （演出取消）
    assert clean_title("2026土库曼斯坦国家交响乐团新年音乐会（演出取消）") == \
        "2026土库曼斯坦国家交响乐团新年音乐会"


def test_clean_title_does_not_mutate_input():
    original = "晚高峰音乐会1：时间里的莫扎特丨上海交响音乐团/音乐季"
    clean_title(original)
    assert original == "晚高峰音乐会1：时间里的莫扎特丨上海交响音乐团/音乐季"


def test_clean_title_leaves_normal_title_untouched():
    assert clean_title("贝多芬第五交响曲") == "贝多芬第五交响曲"


# --- HR-2: split_venue trailing "-" -------------------------------------------

def test_split_venue_strips_trailing_dash_after_hall_split():
    venue, hall = split_venue("九棵树未来艺术中心-小剧场")
    assert venue == "九棵树未来艺术中心"
    assert hall == "小剧场"


def test_split_venue_cleans_bare_trailing_dash():
    venue, hall = split_venue("九棵树未来艺术中心-")
    assert venue == "九棵树未来艺术中心"
    assert hall is None


def test_split_venue_no_dash_still_unchanged():
    venue, hall = split_venue("九棵树未来艺术中心")
    assert venue == "九棵树未来艺术中心"
    assert hall is None


def test_split_venue_no_alias_invented():
    # HR-2 forbids adding an unverified alias like 九棵树（上海）未来艺术中心.
    from chordins_core.pipeline.normalize import _SHANGHAI_VENUE_BY_BASE
    assert not any("九棵树" in base for base, _ in _SHANGHAI_VENUE_BY_BASE)


def test_split_venue_existing_shanghai_rules_unchanged():
    assert split_venue("东方艺术中心-音乐厅") == ("上海东方艺术中心", "东方音乐厅")
    assert split_venue("上海大歌剧院") == ("上海大歌剧院", None)


def test_split_venue_beijing_music_hall_is_not_split():
    """北京音乐厅 (Beijing Concert Hall) is a standalone canonical venue — its
    '音乐厅' is part of the proper name, NOT a hall suffix. It must stay whole
    and never collapse to venue='北京' + hall='音乐厅' (regression: the generic
    NCPA hall split was chopping it in half, so beijing_tourism emitted events
    with the city name '北京' as venue)."""
    assert split_venue("北京音乐厅") == ("北京音乐厅", None)
    # The genuine NCPA base+hall case is unaffected.
    assert split_venue("国家大剧院音乐厅") == ("国家大剧院", "音乐厅")


# --- HR-3: lifecycle ----------------------------------------------------------

def test_official_cancelled_sets_cancelled():
    e = Event()
    apply_lifecycle(e, official=EventStatus.CANCELLED)
    assert e.event_status == EventStatus.CANCELLED


def test_official_postponed_sets_postponed():
    e = Event()
    apply_lifecycle(e, official=EventStatus.POSTPONED)
    assert e.event_status == EventStatus.POSTPONED


def test_official_date_time_change_updates_and_needs_check():
    e = Event(event_date="2026-09-01", start_time="19:30", event_status=EventStatus.NORMAL)
    apply_lifecycle(e, new_date="2026-09-02", new_time="20:00")
    assert e.event_date == "2026-09-02"
    assert e.start_time == "20:00"
    assert e.event_status == EventStatus.NORMAL
    assert e.data_status == DataStatus.NEEDS_CHECK


def test_discovery_title_cancel_is_needs_check_not_cancelled():
    e = Event(event_status=EventStatus.NORMAL, data_status=DataStatus.VERIFIED)
    apply_lifecycle(e, discovery_title="取消 未来大师：梦幻瞬间——钢琴独奏音乐会")
    assert e.event_status == EventStatus.NORMAL       # never CANCELLED
    assert e.data_status == DataStatus.NEEDS_CHECK


def test_discovery_cancel_word_forms_covered():
    for title in ("已取消 孙楚泊音乐会", "2026新年音乐会（演出取消）", "（取消）20260307 梁祝"):
        e = Event(event_status=EventStatus.NORMAL, data_status=DataStatus.VERIFIED)
        apply_lifecycle(e, discovery_title=title)
        assert e.event_status == EventStatus.NORMAL
        assert e.data_status == DataStatus.NEEDS_CHECK


def test_sold_out_ticket_never_becomes_cancelled():
    e = Event(ticket_status=TicketStatus.SOLD_OUT, event_status=EventStatus.NORMAL)
    apply_lifecycle(e)
    assert e.event_status == EventStatus.NORMAL
    apply_lifecycle(e, discovery_title="取消 某音乐会")
    assert e.event_status == EventStatus.NORMAL


def test_closed_ticket_never_becomes_cancelled():
    e = Event(ticket_status=TicketStatus.CLOSED, event_status=EventStatus.NORMAL)
    apply_lifecycle(e)
    assert e.event_status == EventStatus.NORMAL
    apply_lifecycle(e, discovery_title="取消 某音乐会")
    assert e.event_status == EventStatus.NORMAL


def test_no_signal_leaves_event_unchanged():
    e = Event(event_status=EventStatus.NORMAL, data_status=DataStatus.VERIFIED)
    apply_lifecycle(e)
    assert e.event_status == EventStatus.NORMAL
    assert e.data_status == DataStatus.VERIFIED
