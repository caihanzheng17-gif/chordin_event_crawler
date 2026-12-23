from datetime import date
from dataclasses import replace
from pathlib import Path

from chordins_core.sources import cnso
from scripts.m6.beijing import run_cnso


FIXTURES = Path(__file__).parents[3] / "chordins_core" / "fixtures" / "cnso"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_schedule_pages_expose_three_official_sessions():
    page1 = _fixture("schedule_page_1.html")
    page8 = _fixture("schedule_page_8.html")
    p1 = cnso.parse_schedule_page(page1)
    p8 = cnso.parse_schedule_page(page8)
    by_date = {item.event_date: item for item in [*p1, *p8]}

    assert by_date["2026-12-10"].title.startswith("星隅和鸣")
    assert by_date["2026-12-10"].venue == "北京音乐厅"
    assert by_date["2026-12-10"].performers == "回声三重奏"
    assert by_date["2026-12-10"].detail_url.endswith("2022a53cd873473e8e9aee3304db6586.shtml")
    assert by_date["2027-01-23"].title.startswith("“弦续红楼 乐聆马勒”")
    assert by_date["2027-02-21"].title.startswith("柴科夫斯基经典作品音乐会")
    assert by_date["2027-01-23"].venue == "Beijing Concert Hall"
    assert by_date["2027-02-21"].venue == "Beijing Concert Hall"


def test_schedule_page_scan_is_bounded_by_configured_page_limit():
    paths = cnso.schedule_page_paths(_fixture("schedule_page_1.html"), max_pages=8)
    assert len(paths) == 8
    assert paths[0] == cnso.SCHEDULE_PATH
    assert paths[-1].endswith("ycrc_8.shtml")
    assert len(cnso.schedule_page_paths(_fixture("schedule_page_1.html"), max_pages=2)) == 2


def test_detail_parser_only_adds_fields_explicitly_present_on_each_page():
    dec = cnso.parse_schedule_detail(_fixture("detail_20261210.html"))
    jan = cnso.parse_schedule_detail(_fixture("detail_20270123.html"))
    feb = cnso.parse_schedule_detail(_fixture("detail_20270221.html"))

    assert dec.event_date == "2026-12-10"
    assert dec.start_time == "19:30"
    assert dec.performers and "冯丹" in dec.performers and "尹波" in dec.performers
    assert dec.program and "莫扎特" in dec.program and "K. 254" in dec.program
    assert jan.event_date == "2027-01-23" and jan.start_time is None and jan.program is None
    assert feb.event_date == "2027-02-21" and feb.start_time is None and feb.program is None

    dec18 = cnso.parse_schedule_detail(_fixture("detail_20261218.html"))
    assert dec18.event_date == "2026-12-18" and dec18.start_time == "19:30"
    assert dec18.program and "Scheherazade" in dec18.program
    assert "首页" not in dec18.program


def test_detail_performers_exclude_bilingual_and_lecturer_text():
    # Regression: the 2026-12-10 detail page pairs every role line with an
    # English translation (Echo Trio / Guest Clarinet / Guest Viola) and adds a
    # separate 导赏/Lecturer line. performers must keep only the explicitly
    # labelled Chinese cast — never the bilingual explanation tail and never
    # the lecturer. This is the fix verified by the real Runtime re-run.
    dec = cnso.parse_schedule_detail(_fixture("detail_20261210.html"))
    assert dec.performers is not None
    # All three labelled cast members survive.
    for name in ("冯丹", "姚亮", "李成", "尹波", "马艳春"):
        assert name in dec.performers, name
    # English bilingual tail is stripped.
    for token in ("Echo", "Trio", "Feng", "Yao", "Li Chen", "Guest", "Clarinet",
                  "Viola", "Yin Bo", "Ma Yanchun", "Lecturer"):
        assert token not in dec.performers, token
    # Lecturer line is deliberately excluded from Event performers.
    assert "导赏" not in dec.performers
    assert "王纪宴" not in dec.performers


def test_schedule_events_keep_calendar_identity_and_unknown_fields():
    items = cnso.parse_schedule_page(_fixture("schedule_page_1.html"))
    item = next(x for x in items if x.event_date == "2026-12-10")
    event = cnso.schedule_item_to_event(item, _fixture("detail_20261210.html"), today=date(2026, 11, 29))
    assert event is not None
    assert event.source == "cnso"
    assert event.event_name == item.title
    assert event.event_date == item.event_date
    assert event.start_time == "19:30"
    assert event.venue == "北京音乐厅"
    assert event.source_url == item.detail_url
    assert "K. 254" in event.program
    assert "冯丹" in event.performers
    assert event.ticket_price is None
    assert event.ticket_status == "UNKNOWN"

    mismatched = cnso.schedule_item_to_event(
        replace(item, event_date="2026-12-11"),
        _fixture("detail_20261210.html"),
        today=date(2026, 11, 29),
    )
    assert mismatched is not None
    assert mismatched.event_date == "2026-12-11"
    assert mismatched.start_time is None and mismatched.program is None

    page8 = cnso.parse_schedule_page(_fixture("schedule_page_8.html"))
    jan_item = next(x for x in page8 if x.event_date == "2027-01-23")
    jan_event = cnso.schedule_item_to_event(jan_item, _fixture("detail_20270123.html"), today=date(2026, 11, 29))
    assert jan_event is not None
    assert jan_event.event_date == "2027-01-23"
    assert jan_event.start_time is None
    assert jan_event.program is None
    assert jan_event.venue == "北京音乐厅"


class _FixtureFetch:
    def fetch_page(self, path: str) -> str:
        if path == cnso.SCHEDULE_PATH:
            return _fixture("schedule_page_1.html")
        if path.endswith("/ycrc_8.shtml"):
            return _fixture("schedule_page_8.html")
        return ""

    def fetch_detail(self, url: str) -> str:
        page_by_suffix = {
            "2022a53cd873473e8e9aee3304db6586.shtml": "detail_20261210.html",
            "8098c6b81a1f4065befb344db2ea2722.shtml": "detail_20261218.html",
            "30503588ca8c49719f2be3157e4d4b76.shtml": "detail_20270123.html",
            "2b0377e30ed749b5bfcc5be22695ccf1.shtml": "detail_20270221.html",
        }
        name = page_by_suffix.get(url.rsplit("/", 1)[-1])
        return _fixture(name) if name else ""


def test_runtime_discovery_builds_the_three_acceptance_events_without_merging():
    events, failures, pages_scanned = run_cnso._collect_events(
        _FixtureFetch(), today=date(2026, 11, 29), max_pages=8,
    )
    by_date = {event.event_date: event for event in events}
    assert pages_scanned == 8
    assert not failures
    for day in ("2026-12-10", "2027-01-23", "2027-02-21"):
        assert day in by_date
        assert by_date[day].source == "cnso"
    assert by_date["2026-12-10"].start_time == "19:30"
    assert by_date["2027-01-23"].start_time is None
    assert by_date["2027-02-21"].start_time is None
