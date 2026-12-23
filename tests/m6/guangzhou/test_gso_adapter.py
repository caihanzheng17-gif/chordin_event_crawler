"""广州交响乐团 GSO adapter tests.

Fixture-driven, no network. The fixtures under fixtures/gso/ are real HTTP
responses captured live from https://www.gso.org.cn on 2026-09-21:

  season_subscription.html  (乐季音乐会, 19-20 concert grid)
  season_festival.html      (节庆音乐会, 2)
  season_pops.html          (周日音乐下午茶, 4)
  season_happyhour.html     (乐聚星期三, 4)
  concert_2026-09-30.html   (乐季音乐会 2 — Xavier/Mozart, the Xinghai overlap)
  concert_2026-11-05.html   (乐季音乐会 4 — 吕绍嘉/Brahms, with a violin soloist)

These cover discovery, detail parsing, venue/hall identity, city, one-page-one-
Event, cast (conductor + soloists), programme, price, ticket-status honesty,
event-id stability, BUY_URL_UNAVAILABLE diagnostics, and cross-source dedup
against a real Xinghai event (fixtures/xinghai/detail_21945.json).
"""
import os
from datetime import date

from chordins_core.models.event import DataStatus, Event, EventStatus, MusicScope, TicketStatus
from chordins_core.pipeline.dedup import is_probable_duplicate, make_event_id
from chordins_core.sources.gso import (
    BASE_URL,
    BUY_URL_OK,
    BUY_URL_UNAVAILABLE,
    BUY_URL_UNKNOWN,
    CANONICAL_VENUE,
    CITY,
    CONCERT_PATH,
    ENSEMBLE,
    SEASON_PATHS,
    SOURCE_NAME,
    ConcertDetail,
    DiscoveredConcert,
    build_event_from_detail,
    build_events_from_detail,
    buy_url_status,
    crawl_season,
    discover,
    parse_cast_grid,
    parse_detail,
    parse_season_page,
    _split_cast_labels,
)

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "gso")


def _read(name):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def _discovered(slug_date, title):
    return DiscoveredConcert(
        slug_date=slug_date,
        title=title,
        source_url=f"{BASE_URL}{CONCERT_PATH.format(date=slug_date)}",
    )


# Concert pages (future relative to the whole suite's default cutoff).
CLASSICAL = _discovered("2026-09-30", "乐季音乐会 2")   # 杨洋/莫扎特 — the Xinghai overlap
BRAHMS = _discovered("2026-11-05", "乐季音乐会 4")       # 吕绍嘉/黄俊文/勃拉姆斯
OPENING = _discovered("2026-09-11", "广州交响乐团2026/2027音乐季开幕音乐会")  # already played
FESTIVAL = _discovered("2027-01-01", "2027（第 35 届）广州新年音乐会")


# --------------------------------------------------------------------------- #
# 1. Constants / module profile
# --------------------------------------------------------------------------- #
def test_module_profile():
    assert SOURCE_NAME == "gso"
    assert CITY == "广州"
    assert CANONICAL_VENUE == "星海音乐厅"
    assert ENSEMBLE == "广州交响乐团"
    assert set(SEASON_PATHS) == {"subscription", "festival", "pops", "happy-hour"}


# --------------------------------------------------------------------------- #
# 2. Discovery: season-series pages enumerate their concerts
# --------------------------------------------------------------------------- #
def test_season_subscription_enumerates_concerts():
    concs = parse_season_page(_read("season_subscription.html"), SEASON_PATHS["subscription"])
    assert len(concs) == 20
    dates = [c.slug_date for c in concs]
    assert "2026-09-30" in dates and "2026-11-05" in dates and "2027-07-16" in dates
    by_date = {c.slug_date: c for c in concs}
    assert by_date["2026-09-30"].title == "乐季音乐会 2"
    assert by_date["2026-09-30"].source_url == (
        "https://www.gso.org.cn/portfolio/concert-2026-09-30/index.html"
    )
    assert by_date["2026-09-30"].source == SOURCE_NAME


def test_other_series_pages_enumerate():
    assert len(parse_season_page(_read("season_festival.html"), SEASON_PATHS["festival"])) == 2
    assert len(parse_season_page(_read("season_pops.html"), SEASON_PATHS["pops"])) == 4
    assert len(parse_season_page(_read("season_happyhour.html"), SEASON_PATHS["happy-hour"])) == 4


def test_season_page_dates_are_ordered_and_unique():
    concs = parse_season_page(_read("season_subscription.html"), SEASON_PATHS["subscription"])
    dates = [c.slug_date for c in concs]
    assert dates == sorted(set(dates))   # no duplicate slugs, sorted by date


def test_slug_date_equals_url_date():
    for c in parse_season_page(_read("season_subscription.html"), SEASON_PATHS["subscription"]):
        assert c.source_url == f"https://www.gso.org.cn/portfolio/concert-{c.slug_date}/index.html"


# --------------------------------------------------------------------------- #
# 3. Discover filters out past concerts
# --------------------------------------------------------------------------- #
def test_discover_filters_past(monkeypatch):
    html = _read("season_subscription.html")

    def fake_fetch(path):
        return html

    # today=2026-09-21: the 2026-09-11 opening is past and dropped.
    concs = discover(fetch=fake_fetch, today=date(2026, 9, 21))
    slugs = {c.slug_date for c in concs}
    assert "2026-09-11" not in slugs
    assert "2026-09-30" in slugs
    assert "2027-07-16" in slugs


def test_discover_today_keeps_today():
    def fake_fetch(path):
        return _read("season_subscription.html")

    concs = discover(fetch=fake_fetch, today=date(2026, 9, 30))
    assert "2026-09-30" in {c.slug_date for c in concs}


# --------------------------------------------------------------------------- #
# 4. Detail parsing: structured fields
# --------------------------------------------------------------------------- #
def test_detail_parses_structured_fields():
    d = parse_detail(_read("concert_2026-09-30.html"), CLASSICAL)
    assert d.slug_date == "2026-09-30"
    assert d.start_time == "20:00"
    assert d.title == "乐季音乐会 2"
    assert d.venue_text == "星海音乐厅 交响乐厅"
    assert d.venue_hall == "交响乐厅"
    assert d.price == "￥380/280/180/80"
    assert d.buy_url == "https://www.concerthall.com.cn/events/neweventdetail.php?id=5081"
    assert "莫扎特" in (d.program or "")
    assert "朱庇特" in (d.program or "")
    assert "1766" not in (d.program or "")  # programme tab, not highlights prose


def test_detail_highlights_prose_extracted():
    d = parse_detail(_read("concert_2026-09-30.html"), CLASSICAL)
    assert d.highlights and "沃尔夫冈·阿马德乌斯·莫扎特" in d.highlights


def test_cast_grid_parse_ordered():
    cast = parse_cast_grid(_read("concert_2026-09-30.html"))
    assert cast == ["杨洋，指挥", "陈擎，双簧管", "杨天明，单簧管", "马科，大管", "黄一翀，圆号"]


# --------------------------------------------------------------------------- #
# 5. Venue / hall identity (adapter-layer, never split_venue chop)
# --------------------------------------------------------------------------- #
def test_venue_is_single_canonical_institution():
    ev = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                  today=date(2026, 9, 21))[0]
    assert ev.venue == CANONICAL_VENUE == "星海音乐厅"
    assert ev.venue != "星海"          # never the split_venue chop
    assert ev.venue_hall == "交响乐厅"


# --------------------------------------------------------------------------- #
# 6. City
# --------------------------------------------------------------------------- #
def test_city_is_guangzhou():
    ev = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                  today=date(2026, 9, 21))[0]
    assert ev.city == "广州"


# --------------------------------------------------------------------------- #
# 7. One page -> one Event
# --------------------------------------------------------------------------- #
def test_one_page_one_event():
    assert len(build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                        today=date(2026, 9, 21))) == 1


# --------------------------------------------------------------------------- #
# 8. Event ID stability (same page re-fetch -> same ID)
# --------------------------------------------------------------------------- #
def test_event_id_stable_across_reparse():
    a = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                 today=date(2026, 9, 21))[0]
    b = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                 today=date(2026, 9, 21))[0]
    assert a.event_id == b.event_id
    # The two different concerts get distinct ids.
    c = build_events_from_detail(_read("concert_2026-11-05.html"), BRAHMS,
                                 today=date(2026, 9, 21))[0]
    assert c.event_id != a.event_id


# --------------------------------------------------------------------------- #
# 9. Cast: conductor / soloists
# --------------------------------------------------------------------------- #
def test_cast_conductor_and_wind_soloists():
    ev = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                  today=date(2026, 9, 21))[0]
    assert ev.performers == "广州交响乐团"
    assert ev.conductor == "杨洋"
    assert ev.soloists == "陈擎；杨天明；马科；黄一翀"


def test_cast_with_violin_soloist():
    ev = build_events_from_detail(_read("concert_2026-11-05.html"), BRAHMS,
                                  today=date(2026, 9, 21))[0]
    assert ev.conductor == "吕绍嘉"
    assert ev.soloists == "黄俊文"


def test_split_cast_labels():
    assert _split_cast_labels(["杨洋，指挥", "陈擎，双簧管"]) == {
        "conductor": ["杨洋"], "soloists": ["陈擎"],
    }
    assert _split_cast_labels([]) == {"conductor": [], "soloists": []}


# --------------------------------------------------------------------------- #
# 10. Programme / classify
# --------------------------------------------------------------------------- #
def test_classical_scope_for_mozart_program():
    ev = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                  today=date(2026, 9, 21))[0]
    # classify runs on the real programme BEFORE we null the stored field, so
    # the scope is CLASSICAL even though event.program is deliberately None
    # (see build_event_from_detail: omission avoids the frozen dedup program-
    # conflict and lets performers-corroboration drive the cross-source merge).
    assert ev.music_scope == MusicScope.CLASSICAL
    assert ev.program is None


# --------------------------------------------------------------------------- #
# 11. Price preserved (even though buy URL is dead)
# --------------------------------------------------------------------------- #
def test_price_preserved():
    ev = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                  today=date(2026, 9, 21))[0]
    assert ev.ticket_price == "￥380/280/180/80"


# --------------------------------------------------------------------------- #
# 12. Ticket status honesty (never inferred from a buy button)
# --------------------------------------------------------------------------- #
def test_ticket_status_unknown():
    ev = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                  today=date(2026, 9, 21))[0]
    assert ev.ticket_status == TicketStatus.UNKNOWN


def test_buy_url_status_diagnostic():
    assert buy_url_status("https://www.concerthall.com.cn/events/neweventdetail.php?id=5081") == \
        BUY_URL_UNAVAILABLE
    assert buy_url_status("https://example.com/ticket/1") == BUY_URL_OK
    assert buy_url_status(None) == BUY_URL_UNKNOWN
    assert buy_url_status("") == BUY_URL_UNKNOWN


# --------------------------------------------------------------------------- #
# 13. source_url is the GSO concert page, not the dead buy link
# --------------------------------------------------------------------------- #
def test_source_url_is_gso_page():
    ev = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                  today=date(2026, 9, 21))[0]
    assert ev.source == SOURCE_NAME
    assert ev.source_url == "https://www.gso.org.cn/portfolio/concert-2026-09-30/index.html"
    assert "neweventdetail" not in ev.source_url


# --------------------------------------------------------------------------- #
# 14. data_status VERIFIED for a complete event
# --------------------------------------------------------------------------- #
def test_data_status_verified():
    ev = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                  today=date(2026, 9, 21))[0]
    assert ev.data_status == DataStatus.VERIFIED


# --------------------------------------------------------------------------- #
# 15. No Event-schema additions
# --------------------------------------------------------------------------- #
def test_no_new_event_attributes():
    ev = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                  today=date(2026, 9, 21))[0]
    assert set(ev.to_dict().keys()) == {
        "id", "event_id", "event_name", "music_scope", "event_date", "start_time",
        "city", "venue", "venue_hall", "performers", "conductor", "soloists",
        "program", "ticket_price", "ticket_status", "event_status", "data_status",
        "source", "source_url", "last_updated",
    }
    assert ev.event_status == EventStatus.NORMAL


# --------------------------------------------------------------------------- #
# 16. Past-date filtering at build time
# --------------------------------------------------------------------------- #
def test_past_concert_returns_no_event():
    # 2026-09-11 opening is in the past -> no Event when today >= 2026-09-12.
    evs = build_events_from_detail(_read("season_subscription.html"), OPENING,
                                   today=date(2026, 9, 21))
    # (the season page HTML has no concert fields, but the guard still filters)
    assert evs == []


# --------------------------------------------------------------------------- #
# 17. Crawl-season flow (offline, injectable fetchers, no network)
# --------------------------------------------------------------------------- #
def test_crawl_season_offline(monkeypatch):
    def fake_season(path):
        return _read("season_subscription.html")

    def fake_detail(url):
        return _read("concert_2026-09-30.html")

    events = crawl_season(fetch_season_html=fake_season,
                          fetch_detail_html=fake_detail,
                          today=date(2026, 9, 21))
    # The subscription grid has 20 concerts; the 2026-09-11 opening is past, so
    # 19 future concerts are discovered, and fake_detail maps each to the
    # 2026-09-30 page -> one Event per page, all venue/city-consistent.
    assert len(events) == 19
    assert {e.venue for e in events} == {CANONICAL_VENUE}
    assert {e.city for e in events} == {CITY}
    assert {e.source for e in events} == {SOURCE_NAME}


# --------------------------------------------------------------------------- #
# 18. Cross-source dedup vs a REAL Xinghai event (no dedup.py modification)
# --------------------------------------------------------------------------- #
def _xinghai_event():
    from chordins_core.sources.xinghai import build_events as xh_build_events
    import json
    with open(os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "xinghai",
                           "detail_21945.json"), encoding="utf-8") as h:
        payload = json.load(h)
    events = xh_build_events(payload, [{"playDate": "2026-09-30", "playTime": "20:00:00",
                                        "venueName": "交响乐演奏大厅", "allowBuy": "Y"}])
    return events[0]


def test_cross_source_dedup_same_concert_positive():
    gso = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                   today=date(2026, 9, 21))[0]
    xh = _xinghai_event()
    # Same slot (2026-09-30 20:00 星海音乐厅 广州) + same ensemble/programme
    # corroboration -> probable duplicate, even though titles differ.
    assert is_probable_duplicate(gso.to_dict(), xh.to_dict()) is True


def test_cross_source_dedup_different_date_negative():
    gso = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                   today=date(2026, 9, 21))[0]
    xh = _xinghai_event()
    # Different date -> never merged.
    xh2 = xh.to_dict().copy()
    xh2["event_date"] = "2026-10-01"
    xh2["event_id"] = "xh2"
    assert is_probable_duplicate(gso.to_dict(), xh2) is False


def test_cross_source_dedup_different_program_negative():
    gso = build_events_from_detail(_read("concert_2026-09-30.html"), CLASSICAL,
                                   today=date(2026, 9, 21))[0]
    xh = _xinghai_event()
    # Same slot but a wholly different programme/performer at the venue -> no merge.
    xh2 = xh.to_dict().copy()
    xh2["event_name"] = "天空之城动漫经典音乐作品浪漫音乐会"
    xh2["performers"] = "爱乐汇轻音乐团"
    xh2["program"] = "久石让 天空之城 千与千寻 龙猫"
    xh2["event_id"] = "xh-anime"
    assert is_probable_duplicate(gso.to_dict(), xh2) is False
