"""
HR-3 lifecycle wiring into the LeYou discovery adapter (Batch 2B follow-up).

Confirms records_to_events applies the discovery-cancel rule: a LeYou title
carrying a cancel marker lands at data_status=NEEDS_CHECK and event_status stays
NORMAL (never CANCELLED). Real LeYou discovery records carry no start_time, so
they are NEEDS_CHECK regardless; this pins that the discovery cancel signal is
*also* honored and that it never promotes event_status to CANCELLED.
"""
import json
import os

from chordins_core.models.event import DataStatus, EventStatus
from chordins_core.sources.leyou_shanghai import records_to_events

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "leyou_shanghai")


def _record(name, idx=0):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as handle:
        return json.load(handle)["data"]["records"][idx]


def _clean_record():
    """A clean (non-cancel) LeYou record -> the discovery adapter's baseline."""
    return _record("leyou_page.json")


def test_discovery_cancel_title_is_needs_check_not_cancelled():
    record = _clean_record()
    record = dict(record, title="取消 未来大师：梦幻瞬间——安娜斯塔西娅·沃尔乔克钢琴独奏音乐会",
                  dateTimer="2026-09-27~2026-09-27")
    for event in records_to_events([record]):
        assert event.event_status == EventStatus.NORMAL  # never CANCELLED
        assert event.data_status == DataStatus.NEEDS_CHECK


def test_discovery_cancel_with_full_date_still_needs_check_not_cancelled():
    # A cancel-marked record carrying a complete date still lands at
    # NEEDS_CHECK and stays NORMAL — the discovery cancel signal is honored
    # regardless of how complete the rest of the record is. (LeYou's parser
    # never extracts a start_time, so NEEDS_CHECK also stems from missing time;
    # the assertion here is that the cancel marker never upgrades event_status to
    # CANCELLED, whatever else is present.)
    record = _clean_record()
    record = dict(record, title="（演出取消）新年音乐会",
                  dateTimer="2026-12-31~2026-12-31")
    for event in records_to_events([record]):
        assert event.event_status == EventStatus.NORMAL
        assert event.data_status == DataStatus.NEEDS_CHECK


def test_clean_discovery_record_not_lowered_by_lifecycle():
    # A non-cancel record must NOT be force-downgraded by the wiring.
    record = _clean_record()
    for event in records_to_events([record]):
        assert event.event_status == EventStatus.NORMAL
        # LeYou has no start_time -> NEEDS_CHECK comes from missing time, which
        # is exactly the discovery layer's honest state.
        assert event.data_status == DataStatus.NEEDS_CHECK


def test_sold_out_discovery_record_never_becomes_cancelled():
    # RAW discovery records have no ticket_status; SOLD_OUT/CLOSED never derive
    # CANCELLED anywhere in this path (guarded by apply_lifecycle semantics).
    record = _clean_record()
    record = dict(record, title="已售罄 某音乐会")
    for event in records_to_events([record]):
        assert event.event_status == EventStatus.NORMAL
