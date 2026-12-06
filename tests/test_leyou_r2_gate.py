"""
R2 (Batch 3) — LeYou past-date gate tests.

LeYou is discovery-only and its dates are unreliable, so the gate must be
surgical: only an explicit, parseable event_date strictly before ``today`` is
skipped. today / future / undated / unparseable events are always retained.

The gate lives in sources/leyou_shanghai.records_to_events, isolated to the
LeYou adapter (never SSO/Anticket/SHOAC/global build_event), and the comparison
date is injectable via ``today`` (mirroring sso.discover(today=...)) so these
tests are deterministic.
"""
from datetime import date

from chordins_core.sources.leyou_shanghai import records_to_events

FIXED_TODAY = date(2026, 9, 30)


def _record(dateTimer, title="未来大师音乐会"):
    return {"title": title, "dateTimer": dateTimer,
            "translatorFile": "concert/slug-1", "venueName": "某音乐厅",
            "address": "上海市", "district": "浦东新区"}


def test_past_date_is_skipped():
    # 2026-09-29 is strictly before today (2026-09-30) -> skipped.
    events = records_to_events([_record("2026-09-29~2026-09-29")], today=FIXED_TODAY)
    assert events == []


def test_yesterday_is_skipped():
    events = records_to_events([_record("2026-09-29")], today=FIXED_TODAY)
    assert events == []


def test_today_is_kept():
    events = records_to_events([_record("2026-09-30~2026-09-30")], today=FIXED_TODAY)
    assert len(events) == 1


def test_future_is_kept():
    events = records_to_events([_record("2026-10-15~2026-10-15")], today=FIXED_TODAY)
    assert len(events) == 1
    assert events[0].event_date == "2026-10-15"


def test_missing_date_is_kept():
    # LeYou carries many undated records; they must never be dropped.
    events = records_to_events([_record(None)], today=FIXED_TODAY)
    assert len(events) == 1
    assert events[0].event_date is None


def test_empty_date_timer_is_kept():
    events = records_to_events([_record("")], today=FIXED_TODAY)
    assert len(events) == 1


def test_unparseable_date_text_is_kept():
    # "6月12日 19:30-21:00" has no YYYY-MM-DD, so no event_date is parsed and
    # the event must be retained, never mis-dropped.
    events = records_to_events([_record("6月12日 19:30-21:00")], today=FIXED_TODAY)
    assert len(events) == 1
    assert events[0].event_date is None


def test_invalid_date_not_dropped():
    # A malformed date string that parse_date_timer leaves undated -> kept.
    events = records_to_events([_record("not-a-real-date")], today=FIXED_TODAY)
    assert len(events) == 1


def test_mixed_past_and_future_keeps_only_future():
    events = records_to_events(
        [_record("2026-09-01~2026-09-01"),
         _record("2026-10-20~2026-10-20")],
        today=FIXED_TODAY,
    )
    assert [e.event_date for e in events] == ["2026-10-20"]


def test_default_today_uses_real_date():
    # Without an injected today, the real date is used and the past-dated
    # 2001 event (long ago) is skipped deterministically.
    events = records_to_events([_record("2001-01-01~2001-01-01")])
    assert events == []
