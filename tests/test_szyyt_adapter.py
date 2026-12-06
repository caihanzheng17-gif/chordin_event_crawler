from datetime import date
from pathlib import Path

from chordins_core.models.event import DataStatus, EventStatus, MusicScope, TicketStatus
from chordins_core.pipeline.dedup import is_probable_duplicate
from chordins_core.sources import szyyt


ROOT = Path(__file__).parents[1]
FIXTURES = ROOT / "chordins_core" / "fixtures" / "szyyt"


def _fixture(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def _detail(name):
    url = f"https://www.szyyt.com/performance/{name}"
    return szyyt.parse_detail(_fixture(name), url)


def test_discovery_uses_real_ssr_cards_and_filters_past():
    shows = szyyt.discover(_fixture("homepage.html"), today=date(2026, 9, 21))
    assert len(shows) == 32
    assert shows[0].event_date == "2026-09-24"
    assert all(show.source_url.startswith("https://www.szyyt.com/performance/show_") for show in shows)
    assert len({show.show_id for show in shows}) == len(shows)


def test_discovery_does_not_emit_duplicate_homepage_rendering():
    shows = szyyt.discover(_fixture("homepage.html"), today=date(2026, 9, 21))
    assert [show.show_id for show in shows].count("100001012253485") == 1


def test_gerstein_detail_maps_real_fields():
    parsed = _detail("show_100001012253485.html")
    assert parsed.title.startswith("星辰与诗篇")
    assert parsed.event_date == "2026-09-26"
    assert parsed.start_time == "20:00"
    assert parsed.venue == "深圳音乐厅"
    assert parsed.venue_hall == "二楼演奏大厅"
    assert parsed.performers == "基里尔•格斯坦"
    assert "李斯特" in parsed.program
    assert parsed.ticket_price.startswith("480")
    assert parsed.ticket_status == TicketStatus.UNKNOWN
    assert parsed.buy_url.endswith("/9585")


def test_fazil_detail_preserves_promoter_and_price_without_guessing_status():
    parsed = _detail("show_100001034626716.html")
    assert parsed.event_date == "2026-10-28"
    assert parsed.start_time == "19:30"
    assert parsed.performers == "法佐•塞依"
    assert parsed.ticket_price.startswith("680")
    assert parsed.ticket_status == TicketStatus.UNKNOWN


def test_khatia_detail_is_a_distinct_real_session():
    parsed = _detail("show_100001043029457.html")
    assert parsed.event_date == "2026-11-13"
    assert parsed.start_time == "20:00"
    assert parsed.venue == "深圳音乐厅"
    assert parsed.buy_url.endswith("/10328")


def test_khatia_conditional_sale_notice_is_not_sold_out():
    """The original Khatia response contains a conditional pre-sale notice."""
    parsed = _detail("show_100001043029457.html")
    assert "售罄" in _fixture("show_100001043029457.html")
    assert parsed.ticket_status == TicketStatus.UNKNOWN


def test_role_credits_split_only_explicit_roles():
    performers, conductor, soloists = szyyt._credits(
        "指挥/金郁矿、钢琴/克劳迪娅·杨、深圳交响乐团"
    )
    assert performers == "深圳交响乐团"
    assert conductor == "金郁矿"
    assert soloists == "克劳迪娅·杨"


def test_event_identity_and_quality_are_stable():
    parsed = _detail("show_100001012253485.html")
    event_a = szyyt.build_event(parsed, fetched_at="2026-09-21T00:00:00+00:00")
    event_b = szyyt.build_event(parsed, fetched_at="2026-09-22T00:00:00+00:00")
    assert event_a.event_id == event_b.event_id
    assert event_a.city == "深圳"
    assert event_a.venue == "深圳音乐厅"
    assert event_a.music_scope == MusicScope.CLASSICAL
    assert event_a.data_status == DataStatus.VERIFIED
    assert event_a.event_status == EventStatus.NORMAL


def test_no_buy_button_does_not_become_on_sale():
    html = _fixture("show_100001012253485.html").replace("立即购票", "购票信息")
    parsed = szyyt.parse_detail(html, "https://www.szyyt.com/performance/show_100001012253485.html")
    assert parsed.buy_url is None
    assert parsed.ticket_status == TicketStatus.UNKNOWN


def test_explicit_ticket_status_only_when_source_says_so():
    html = _fixture("show_sold_out.html")
    parsed = szyyt.parse_detail(html, "https://www.szyyt.com/performance/show_100001099999999.html")
    assert parsed.ticket_status == TicketStatus.SOLD_OUT


def test_venue_identity_is_pinned_and_not_split():
    parsed = _detail("show_100001012253485.html")
    event = szyyt.build_event(parsed)
    assert event.city == "深圳"
    assert event.venue == "深圳音乐厅"
    assert event.venue_hall == "二楼演奏大厅"


def test_dedup_different_time_does_not_merge():
    parsed = _detail("show_100001012253485.html")
    a = szyyt.build_event(parsed).to_dict()
    b = dict(a, start_time="19:30")
    assert not is_probable_duplicate(a, b)


def test_dedup_different_program_does_not_merge():
    parsed = _detail("show_100001012253485.html")
    a = szyyt.build_event(parsed).to_dict()
    b = dict(a, program="柴科夫斯基：第四交响曲")
    assert not is_probable_duplicate(a, b)


def test_crawl_fixture_injection_keeps_network_out_of_tests():
    home = "".join(
        f'<a href="/performance/{name}"><div class="name">{title}</div>'
        f'<div class="time">演出时间：{when}</div></a>'
        for name, title, when in (
            ("show_100001012253485.html", "星辰与诗篇——基里尔•格斯坦演绎李斯特", "2026.09.26（星期六） 20:00"),
            ("show_100001034626716.html", "法佐•塞依钢琴独奏音乐会", "2026.10.28（星期三） 19:30"),
            ("show_100001043029457.html", "卡蒂雅•布尼亚季什维莉钢琴独奏音乐会", "2026.11.13（星期五） 20:00"),
        )
    )
    pages = {
        f"https://www.szyyt.com/performance/{name}": _fixture(name)
        for name in (
            "show_100001012253485.html",
            "show_100001034626716.html",
            "show_100001043029457.html",
        )
    }
    calls = []

    def fetcher(url):
        calls.append(url)
        return pages[url]

    events = szyyt.crawl(home_html=home, fetcher=fetcher, today=date(2026, 9, 21))
    assert len(events) == 3
    assert len(calls) == 3
    assert all(event.source == "szyyt" for event in events)
