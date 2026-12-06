"""
V1.2 auxiliary edge-case & parametrized tests (evidence-gathering pass).

Pins boundary behavior of the EXISTING V1.2-enabling contracts without designing
new architecture or touching core logic:

  * F/P identity -> make_event_id: the "P->F promotion" boundary (a provisional
    event becomes canonical once its concrete fields land), the missing-key-field
    F/P matrix, and cross-source F-id consistency (same real event across sources
    must share one canonical F id, independent of source / source_url /
    venue_hall, and invariant to canonical-city spelling).
  * Lifecycle state-input coverage -> apply_lifecycle: which input carries which
    state transition, and that official/reconciliation signals never touch
    data_status/ticket_status they shouldn't.
  * Quality flag field coverage -> quality.check_event: the full per-field
    reason-key surface (None/blank variants + multi-defect exact-set).

This file ONLY adds tests. It must not alter any source/pipeline module.
"""
from datetime import date

import pytest

from chordins_core.models.event import (
    Event,
    DataStatus,
    EventStatus,
    MusicScope,
    TicketStatus,
)
from chordins_core.pipeline import event_lifecycle as elc
from chordins_core.pipeline import quality
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.event_diff import diff_events
from chordins_core.pipeline.lifecycle import apply_lifecycle


# ---------------------------------------------------------------------------
# F / P identity: the "P -> F promotion" boundary
# ---------------------------------------------------------------------------

def _id(city, date, time, venue, name, source=None, source_url=None):
    return make_event_id(city, date or "", time or "", venue, name,
                         source=source or "", source_url=source_url or "")


# NOTE: the P->F *promotion* transition itself (provisional event becomes
# canonical once its concrete fields land) is covered by
# test_v12_capabilities.py against pipeline/identity.promote. This suite only
# pins the FOUNDATION it depends on — the missing-key-field F/P matrix and the
# cross-source / canonical-city id invariants of the frozen make_event_id.


@pytest.mark.parametrize("field,missing_time,missing_date,missing_city,missing_venue,missing_name", [
    ("event_date", "18:30", "",          "上海", "捷豹上海交响音乐厅", "晚高峰音乐会1"),
    ("start_time", "",       "2026-09-29", "上海", "捷豹上海交响音乐厅", "晚高峰音乐会1"),
    ("city",       "18:30",  "2026-09-29", "",     "捷豹上海交响音乐厅", "晚高峰音乐会1"),
    ("venue",      "18:30",  "2026-09-29", "上海", "",                     "晚高峰音乐会1"),
    ("event_name", "18:30",  "2026-09-29", "上海", "捷豹上海交响音乐厅", ""),
])
def test_missing_any_key_field_is_provisional_p(field, missing_time, missing_date, missing_city, missing_venue, missing_name):
    """Every missing canonical key field individually forces a P (provisional)
    id, and the fully-populated counterpart of the same event is an F id."""
    p = _id(missing_city, missing_date, missing_time, missing_venue, missing_name, "SSO", "sso://1")
    f = _id("上海", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1")
    assert p != f


@pytest.mark.parametrize("time_val", ["待公布", "待核", "  ", ""])
def test_non_concrete_time_is_provisional_p(time_val):
    p = _id("上海", "2026-09-29", time_val, "捷豹上海交响音乐厅", "晚高峰音乐会1", "SSO", "sso://1")
    f = _id("上海", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1")
    assert p != f


# ---------------------------------------------------------------------------
# Cross-source F-id consistency (same event across sources)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("source", ["SSO", "LEYOU", "NCPA", "ANTICKET", "WUPROMOTION"])
def test_f_id_identical_across_sources(source):
    a = _id("上海", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1", source, f"{source}://1")
    b = _id("上海", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1")
    assert a == b                       # source / source_url excluded from F


def test_f_id_invariant_to_venue_hall_and_source():
    # Different venue_hall + different source must not change the canonical F id
    # (venue_hall / source are never part of the key).
    with_hall = _id("上海", "2026-09-29", "18:30", "上海东方艺术中心", "某音乐会", "SSO", "sso://1")
    base = _id("上海", "2026-09-29", "18:30", "上海东方艺术中心", "某音乐会")
    assert with_hall == base


def test_f_id_invariant_to_canonical_city_spelling():
    # "上海市" and "上海" fingerprint identically (canonical-city normalization).
    a = _id("上海市", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1")
    b = _id("上海", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1")
    assert a == b


def test_p_id_still_source_local():
    # Even when a date/time is present but a key field is missing, distinct
    # source_url keeps distinct P ids (no dangerous cross-source collapse).
    p1 = _id("", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1", "SSO", "sso://1")
    p2 = _id("", "2026-09-29", "18:30", "捷豹上海交响音乐厅", "晚高峰音乐会1", "LEYOU", "leyou://2")
    assert p1 != p2


# ---------------------------------------------------------------------------
# Lifecycle: state-input coverage
# ---------------------------------------------------------------------------

def _ev(data_status=DataStatus.VERIFIED, ticket_status=TicketStatus.ON_SALE,
        event_status=EventStatus.NORMAL, event_date="2026-09-16", start_time="19:30"):
    return Event(
        event_name="贝多芬第五交响曲音乐会", music_scope=MusicScope.CLASSICAL,
        event_date=event_date, start_time=start_time, city="上海", venue="上海音乐厅",
        ticket_status=ticket_status, event_status=event_status,
        data_status=data_status, source="SRC", source_url="https://example.test",
    )


def test_official_cancelled_does_not_touch_ticket_or_data_status():
    e = _ev(ticket_status=TicketStatus.ON_SALE, data_status=DataStatus.VERIFIED)
    apply_lifecycle(e, official=EventStatus.CANCELLED)
    assert e.event_status == EventStatus.CANCELLED
    assert e.ticket_status == TicketStatus.ON_SALE     # untouched
    assert e.data_status == DataStatus.VERIFIED        # untouched


def test_official_postponed_does_not_touch_data_status():
    e = _ev(data_status=DataStatus.VERIFIED)
    apply_lifecycle(e, official=EventStatus.POSTPONED)
    assert e.event_status == EventStatus.POSTPONED
    assert e.data_status == DataStatus.VERIFIED        # official signal alone is not a data downgrade


def test_official_wins_over_date_change():
    # official CANCELLED returns before the date-change branch -> date and
    # data_status are NOT rewritten.
    e = _ev(event_date="2026-09-16", start_time="19:30", data_status=DataStatus.VERIFIED)
    apply_lifecycle(e, official=EventStatus.CANCELLED, new_date="2026-09-20", new_time="20:00")
    assert e.event_status == EventStatus.CANCELLED
    assert e.event_date == "2026-09-16"                # new_date ignored
    assert e.data_status == DataStatus.VERIFIED        # not NEEDS_CHECK


def test_official_wins_over_discovery_cancel():
    e = _ev(data_status=DataStatus.VERIFIED)
    apply_lifecycle(e, official=EventStatus.CANCELLED, discovery_title="取消 某音乐会")
    assert e.event_status == EventStatus.CANCELLED     # official not downgraded
    assert e.data_status == DataStatus.VERIFIED


def test_discovery_cancel_downgrades_verified_to_needs_check():
    e = _ev(data_status=DataStatus.VERIFIED)
    apply_lifecycle(e, discovery_title="已取消 未来大师：钢琴独奏音乐会")
    assert e.data_status == DataStatus.NEEDS_CHECK
    assert e.event_status == EventStatus.NORMAL        # never CANCELLED


def test_empty_discovery_title_is_no_op():
    e = _ev(data_status=DataStatus.VERIFIED)
    snapshot = e.to_dict()
    apply_lifecycle(e, discovery_title="")
    assert e.data_status == DataStatus.VERIFIED
    assert e.to_dict() == snapshot


@pytest.mark.parametrize("new_date,new_time,expect_date,expect_time", [
    ("2026-09-20", None, "2026-09-20", "19:30"),   # date-only change
    (None, "20:00", "2026-09-16", "20:00"),        # time-only change
    ("2026-09-20", "20:00", "2026-09-20", "20:00"),  # both
])
def test_date_time_change_updates_fields_normal_needs_check(new_date, new_time, expect_date, expect_time):
    e = _ev(data_status=DataStatus.VERIFIED)
    apply_lifecycle(e, new_date=new_date, new_time=new_time)
    assert e.event_date == expect_date
    assert e.start_time == expect_time
    assert e.event_status == EventStatus.NORMAL
    assert e.data_status == DataStatus.NEEDS_CHECK


def test_sold_out_never_derives_cancelled():
    e = _ev(ticket_status=TicketStatus.SOLD_OUT, data_status=DataStatus.NEEDS_CHECK)
    apply_lifecycle(e)
    assert e.event_status == EventStatus.NORMAL
    apply_lifecycle(e, discovery_title="取消 某音乐会")
    assert e.event_status == EventStatus.NORMAL      # still never CANCELLED


# ---------------------------------------------------------------------------
# Quality: field-coverage sweep
# ---------------------------------------------------------------------------

def _q_event(**overrides) -> Event:
    base = dict(
        event_name="贝多芬第五交响曲音乐会", music_scope=MusicScope.CLASSICAL,
        event_date="2026-09-16", start_time="19:30", city="上海", venue="上海音乐厅",
        ticket_status=TicketStatus.ON_SALE, event_status=EventStatus.NORMAL,
        data_status=DataStatus.VERIFIED, source="SRC", source_url="https://example.test",
    )
    base.update(overrides)
    return Event(**base)


@pytest.mark.parametrize("field,bad,good,flag", [
    ("event_date", None, "2026-09-16", "missing_date"),
    ("start_time", None, "19:30", "missing_time"),
    ("city", None, "上海", "missing_city"),
    ("venue", None, "上海音乐厅", "missing_venue"),
    ("event_name", None, "贝多芬第五交响曲音乐会", "missing_title"),
    ("music_scope", None, MusicScope.CLASSICAL, "music_scope_undetermined"),
    ("source", None, "SRC", "missing_source"),
    ("source_url", None, "https://example.test", "missing_source_url"),
])
def test_quality_single_field_blank_flags(field, bad, good, flag):
    """For each field, its single omission produces exactly that one flag and
    nothing else (no spurious flags on an otherwise-complete event); restoring
    the good value clears it."""
    kw = {field: bad}
    assert set(quality.check_event(_q_event(**kw))) == {flag}
    assert quality.check_event(_q_event(**{field: good})) == []


@pytest.mark.parametrize("field,blank", [
    ("start_time", ""),
    ("start_time", "   "),
    ("city", ""),
    ("city", "  "),
    ("event_name", ""),
    ("source", "   "),
    ("source_url", ""),
])
def test_quality_blank_variant_maps_to_missing_flag(field, blank):
    """Non-None blank/whitespace values are treated as missing for the same
    quality flags."""
    flag_map = {
        "start_time": "missing_time",
        "city": "missing_city",
        "event_name": "missing_title",
        "source": "missing_source",
        "source_url": "missing_source_url",
    }
    assert flag_map[field] in quality.check_event(_q_event(**{field: blank}))


def test_quality_multi_defect_exact_flag_set():
    """A maximally-defective event reports the FULL expected set, no more, no
    less — including the cancelled+verified combination risk."""
    e = _q_event(
        event_date=None, start_time=None, city=None, venue=None, event_name=None,
        music_scope=None, ticket_status=TicketStatus.UNKNOWN,
        event_status=EventStatus.CANCELLED, data_status=DataStatus.VERIFIED,
        source=None, source_url=None,
    )
    assert set(quality.check_event(e)) == {
        "missing_date",
        "missing_time",
        "missing_city",
        "missing_venue",
        "missing_title",
        "music_scope_undetermined",
        "ticket_unknown",
        "missing_source",
        "missing_source_url",
        # ticket is UNKNOWN (not ON_SALE) so the ON_SALE combo does NOT fire;
        # but CANCELLED + VERIFIED is a risk.
        "cancelled_but_verified",
    }


# ---------------------------------------------------------------------------
# Event Diff: field-change isolation (each named flag fired alone)
# ---------------------------------------------------------------------------
# test_v12_capabilities.py checks all recognised fields at once; this sweeps each
# flag in isolation so a change to ONE field never leaks spurious neighbours.

def _d_event(**over) -> Event:
    base = dict(
        event_name="新年音乐会", event_date="2026-12-31", start_time="19:30",
        city="上海", venue="上海音乐厅",
        program="贝多芬第九交响曲", performers="上海爱乐乐团",
        ticket_price="80-580", ticket_status=TicketStatus.NOT_ON_SALE,
        event_status=EventStatus.NORMAL, data_status=DataStatus.NEEDS_CHECK,
        source="test", source_url="https://example.test/show",
    )
    base.update(over)
    return Event(**{k: v for k, v in base.items() if v is not None})


@pytest.mark.parametrize("field,new,assert_attr", [
    ("start_time", "20:00", "time_changed"),
    ("venue", "上海大剧院", "venue_changed"),
    ("event_name", "新年交响音乐会", "name_changed"),
    ("program", "德沃夏克第九交响曲", "program_changed"),
    ("performers", "中国爱乐乐团", "performer_changed"),
    ("ticket_price", "120-880", "price_changed"),
    ("ticket_status", TicketStatus.ON_SALE, "status_changed"),
    ("event_status", EventStatus.CANCELLED, "status_changed"),
    ("source_url", "https://example.test/show2", "ticket_url_changed"),
])
def test_diff_flags_each_field_in_isolation(field, new, assert_attr):
    """A change to one field reports UPDATED with exactly that flag set; no
    other change flag leaks."""
    a = _d_event()
    b = _d_event(**{field: new})
    d = diff_events(a.to_dict(), b.to_dict())
    assert d.kind == "UPDATED"
    for attr in ("time_changed", "venue_changed", "name_changed", "program_changed",
                 "performer_changed", "price_changed", "status_changed", "ticket_url_changed"):
        assert getattr(d.fields, attr) is (attr == assert_attr)


def test_diff_event_date_change_is_not_flag_but_no_false_positive():
    """event_date is NOT a tracked diff field: changing it yields UNCHANGED (a
    date change is a lifecycle/FINISHED concern, not a diff-level field change)."""
    a = _d_event(event_date="2026-12-31")
    b = _d_event(event_date="2027-01-02")
    d = diff_events(a.to_dict(), b.to_dict())
    assert d.kind == "UNCHANGED"
    assert not d.fields.any()


def test_diff_last_updated_change_is_not_flag():
    a = _d_event(last_updated="2026-09-16T00:00:00+00:00")
    b = _d_event(last_updated="2026-09-17T00:00:00+00:00")
    assert diff_events(a.to_dict(), b.to_dict()).kind == "UNCHANGED"


def test_diff_missing_kind_is_never_cancelled():
    d = diff_events(_d_event().to_dict(), None)
    assert d.kind == "MISSING"
    assert not d.fields.any()


# ---------------------------------------------------------------------------
# Lifecycle view: state-input coverage for every 7-state projection
# ---------------------------------------------------------------------------

def _l_event(**over) -> Event:
    base = dict(
        event_name="新年音乐会", event_date="2026-12-31", start_time="19:30",
        city="上海", venue="上海音乐厅",
        ticket_status=TicketStatus.UNKNOWN, event_status=EventStatus.NORMAL,
        data_status=DataStatus.NEEDS_CHECK, source="test",
        source_url="https://example.test/show",
    )
    base.update(over)
    return Event(**{k: v for k, v in base.items() if v is not None})


@pytest.mark.parametrize("kwargs,expect", [
    (dict(event_status=EventStatus.CANCELLED), elc.CANCELLED),
    (dict(event_status=EventStatus.POSTPONED), elc.POSTPONED),
    (dict(ticket_status=TicketStatus.ON_SALE), elc.ON_SALE),
    (dict(ticket_status=TicketStatus.SOLD_OUT), elc.SOLD_OUT),
    (dict(ticket_status=TicketStatus.NOT_ON_SALE), elc.ANNOUNCED),
    (dict(ticket_status=TicketStatus.FREE_RESERVATION), elc.ANNOUNCED),
    (dict(event_date="2026-09-01", ticket_status=TicketStatus.UNKNOWN), elc.FINISHED),
    (dict(ticket_status=TicketStatus.UNKNOWN, event_date="2026-12-31"), elc.UNKNOWN),
])
def test_lifecycle_state_input_projection(kwargs, expect):
    ev = _l_event(**kwargs)
    assert elc.derive_lifecycle(ev, today=date(2026, 9, 16)) == expect


def test_lifecycle_closed_ticket_is_unknown_not_finished():
    # CLOSED is not ON_SALE/SOLD_OUT/ANNOUNCED; with a future date it is UNKNOWN.
    assert elc.derive_lifecycle(_l_event(ticket_status=TicketStatus.CLOSED,
                                         event_date="2026-12-31"),
                                today=date(2026, 9, 16)) == elc.UNKNOWN


def test_lifecycle_finished_requires_strictly_past_date():
    # date == today is NOT finished; only strictly-before-today is.
    today = date(2026, 9, 16)
    same = _l_event(event_date="2026-09-16", ticket_status=TicketStatus.UNKNOWN)
    assert elc.derive_lifecycle(same, today=today) != elc.FINISHED
    yesterday = _l_event(event_date="2026-09-15", ticket_status=TicketStatus.UNKNOWN)
    assert elc.derive_lifecycle(yesterday, today=today) == elc.FINISHED


def test_lifecycle_missing_date_never_finished():
    assert elc.derive_lifecycle(_l_event(event_date=None),
                                today=date(2026, 9, 16)) != elc.FINISHED

