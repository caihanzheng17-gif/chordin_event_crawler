"""中国交响乐团 (CNSO) program-Discovery adapter tests (Beijing V1)."""
import os
from datetime import date

from chordins_core.sources.cnso import (
    DEFAULT_CITY,
    _extract_conductor,
    _extract_program,
    _extract_soloists,
    articles_to_events,
    discover_article_urls,
    extract_concert,
    parse_article,
)

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "cnso")

SEASON_URL = "http://www.cnso.com.cn/zgjxyt/ychd/202609/2a3c5324745747e1ade2dbdab327b877.shtml"


def _article(name: str):
    with open(os.path.join(FIXTURE_DIR, f"{name}.html"), encoding="utf-8") as f:
        return f.read()


def test_parse_article_published_and_title():
    a = parse_article(_article("season_open"), SEASON_URL)
    assert a.published == "2026-09-07"
    assert "音乐季" in a.title
    assert a.prose


def test_extract_concert_located_and_dated():
    a = parse_article(_article("season_open"), SEASON_URL)
    cand = extract_concert(a)
    assert cand is not None
    assert cand.raw_venue_text == "国家大剧院音乐厅"
    assert cand.raw_date_text == "9月5日"
    assert cand.source_url == SEASON_URL


def test_extract_concert_requires_venue_and_date():
    from chordins_core.sources.cnso import DiscoveryArticle
    # venue but no date -> None
    a = DiscoveryArticle(url="x", title="t", prose="在国家大剧院音乐厅上演，好戏连台", published="2026-09-01")
    assert extract_concert(a) is None
    # date but no venue -> None
    b = DiscoveryArticle(url="x", title="t", prose="9月15日演出座无虚席", published="2026-09-01")
    assert extract_concert(b) is None


def test_extract_conductor_and_soloist_from_prose():
    a = parse_article(_article("season_open"), SEASON_URL)
    assert _extract_conductor(a.prose) == "水蓝"
    assert _extract_soloists(a.prose) == "丹尼尔·洛扎科维奇"


def test_conductor_rejects_descriptive_fragment():
    # "水蓝的指挥张弛有度" must not yield "张弛有度" (role not a label there).
    assert _extract_conductor("水蓝的指挥张弛有度，乐团配合默契") is None
    # "艺术指导水蓝、" yields 水蓝.
    assert _extract_conductor("国交艺术指导水蓝、小提琴家与乐团") == "水蓝"


def test_soloist_rejects_filler():
    assert _extract_soloists("小提琴家有很多非常个人化的速度") is None
    assert _extract_soloists("小提琴家丹尼尔·洛扎科维奇与中国交响乐团") == "丹尼尔·洛扎科维奇"


def test_extract_program_works():
    a = parse_article(_article("season_open"), SEASON_URL)
    prog = _extract_program(a.prose)
    assert prog and "塔拉斯·布尔巴" in prog and "唐璜" in prog


def test_articles_to_events_needs_check_program_layer():
    events = articles_to_events(_article("season_open"), SEASON_URL, today=date(2026, 8, 1))
    assert len(events) == 1
    e = events[0]
    assert e.event_date == "2026-09-05"
    assert e.start_time is None                 # no clock time -> not VERIFIED
    assert e.venue == "国家大剧院"
    assert e.venue_hall == "音乐厅"
    assert e.city == DEFAULT_CITY
    assert e.conductor == "水蓝"
    assert e.soloists == "丹尼尔·洛扎科维奇"
    assert e.data_status == "NEEDS_CHECK"       # programme-Discovery honesty
    assert e.event_status == "NORMAL"


def test_past_concerts_dropped():
    events = articles_to_events(_article("season_open"), SEASON_URL, today=date(2026, 11, 1))
    assert events == []


def test_cancel_marker_needs_check():
    # HR-3: a discovery-layer "取消" title flips to NEEDS_CHECK, never CANCELLED.
    html = (
        "<html><head><title>取消：国家队专场音乐会</title></head>"
        "<body><div class='main abmian'>"
        "<span>10月20日，音乐会在国家大剧院音乐厅举行，现将取消</span>"
        "</div></body></html>"
    )
    url = "http://www.cnso.com.cn/zgjxyt/ychd/202610/cancel.shtml"
    evs = articles_to_events(html, url, today=date(2026, 9, 1))
    assert len(evs) == 1
    assert evs[0].data_status == "NEEDS_CHECK"
    assert evs[0].event_status == "NORMAL"


def test_discover_article_urls():
    html = '<a href="/zgjxyt/ychd/202609/a8174406dc6440c6ba842508e9c98f93.shtml">x</a>'
    urls = list(discover_article_urls(html))
    assert urls == ["http://www.cnso.com.cn/zgjxyt/ychd/202609/a8174406dc6440c6ba842508e9c98f93.shtml"]
