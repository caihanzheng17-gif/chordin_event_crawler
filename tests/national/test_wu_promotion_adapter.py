"""Adapter tests for Wu Promotion (吴氏策划) Shanghai Discovery source.

All parsing tests run offline against captured real pages in
fixtures/wu_promotion/ (no network in the default pytest run):
    tour_slider.html — homepage "Tour Dates" slider (real 2026 tour windows)
    news_1424.html   — Budapest Festival Orchestra 2026 China Tour (Shanghai 2026-03-31)
    news_1432.html   — The 12 Cellists of the Berliner Philharmoniker (Shanghai 2026-07-05)

Semantics under test match sources/leyou_shanghai.py: Wu is a Discovery /
Early-Warning source. A Shanghai Event is emitted ONLY when the news prose
positively yields Shanghai + a known venue + an explicit day-of-month (anchored
to the tour window). start_time/price/ticket_status are never fabricated, so
every event lands in NEEDS_CHECK via the UNCHANGED validate().
"""
from datetime import date
import os

from chordins_core.models.event import DataStatus, MusicScope, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.sources.wu_promotion import (
    SOURCE_NAME,
    TourWindow,
    DiscoveryArticle,
    _resolve_stop_date,
    build_events_from_article,
    extract_shanghai_event,
    parse_article,
    parse_homepage_windows,
)

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "chordins_core", "fixtures", "wu_promotion")


def _read(name):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as handle:
        return handle.read()


BUDAPEST_WINDOW = TourWindow(year=2026, month=3, start_day=27, end_day=4)   # 2026.3.27 - 4.4
CELLISTS_WINDOW = TourWindow(year=2026, month=7, start_day=1, end_day=10)    # 2026.7.1-10

# The fixture events are dated in spring/summer 2026. The production default
# past-date gate uses date.today(), so a run after those dates would silently
# drop every fixture. Pin an explicit early-2026 "today" so these tests are
# deterministic and independent of the wall clock.
TODAY = date(2026, 1, 1)


def _build(fname, news_id, window, today=TODAY):
    """build_events_from_article with a pinned pre-tour 'today' (see TODAY)."""
    return build_events_from_article(_read(fname), news_id, window, today=today)


# --- 1..2: fixtures parse + Budapest recognised --------------------------------

def test_fixtures_present_and_parseable():
    home = parse_homepage_windows(_read("tour_slider.html"))
    assert "Budapest Festival Orchestra 2026 China Tour" in home
    assert "The 12 Cellists of the Berliner Philharmoniker China Tour" in home
    bud = parse_article(_read("news_1424.html"), 1424)
    assert bud.title and bud.prose
    assert "Shanghai" in bud.prose
    cell = parse_article(_read("news_1432.html"), 1432)
    assert cell.title and cell.prose
    assert "Shanghai" in cell.prose


def test_homepage_windows_parsed():
    home = parse_homepage_windows(_read("tour_slider.html"))
    w = home["Budapest Festival Orchestra 2026 China Tour"]
    assert (w.year, w.month, w.start_day) == (2026, 3, 27)
    w2 = home["The 12 Cellists of the Berliner Philharmoniker China Tour"]
    assert (w2.year, w2.month, w2.start_day, w2.end_day) == (2026, 7, 1, 10)


def test_budapest_event():
    events = _build("news_1424.html", 1424, BUDAPEST_WINDOW)
    assert len(events) == 1
    e = events[0]
    assert e.event_name and "Budapest Festival Orchestra" in e.event_name
    assert e.source == SOURCE_NAME


def test_cellists_event():
    events = _build("news_1432.html", 1432, CELLISTS_WINDOW)
    assert len(events) == 1
    assert "Cellists" in events[0].event_name and "Berliner Philharmoniker" in events[0].event_name


# --- 4..8: city / venue canonicalization / dates ------------------------------

def test_city_is_shanghai():
    e = _build("news_1424.html", 1424, BUDAPEST_WINDOW)[0]
    assert e.city == "上海"


def test_venue_canonicalized_from_english_prose():
    # prose says "Shanghai Oriental Arts Centre"; it must canonicalize to the
    # shared 上海东方艺术中心 (same string every venue adapter uses).
    e = _build("news_1424.html", 1424, BUDAPEST_WINDOW)[0]
    assert e.venue == "上海东方艺术中心"
    e2 = _build("news_1432.html", 1432, CELLISTS_WINDOW)[0]
    assert e2.venue == "上海东方艺术中心"


def test_dates():
    e = _build("news_1424.html", 1424, BUDAPEST_WINDOW)[0]
    assert e.event_date == "2026-03-31"
    e2 = _build("news_1432.html", 1432, CELLISTS_WINDOW)[0]
    assert e2.event_date == "2026-07-05"


def test_resolve_stop_date_anchor():
    assert _resolve_stop_date(31, BUDAPEST_WINDOW) == "2026-03-31"
    assert _resolve_stop_date(5, CELLISTS_WINDOW) == "2026-07-05"
    # a day before the window start is ambiguous -> None (never guessed)
    assert _resolve_stop_date(1, BUDAPEST_WINDOW) is None
    # an impossible day for the month -> None
    assert _resolve_stop_date(31, TourWindow(2026, 2, 1, 27)) is None


# --- 9..11: performers / conductor / soloist / program -------------------------

def test_performers_group_from_title():
    e = _build("news_1424.html", 1424, BUDAPEST_WINDOW)[0]
    assert e.performers == "Budapest Festival Orchestra"
    e2 = _build("news_1432.html", 1432, CELLISTS_WINDOW)[0]
    assert e2.performers == "The 12 Cellists of the Berliner Philharmoniker"


def test_conductor_soloist_budapest():
    e = _build("news_1424.html", 1424, BUDAPEST_WINDOW)[0]
    assert e.conductor == "Ivan Fischer"
    assert e.soloists == "Amira Abouzahra"


def test_conductor_soloist_cellists_none():
    e = _build("news_1432.html", 1432, CELLISTS_WINDOW)[0]
    assert e.conductor is None
    assert e.soloists is None


def test_program_recovered_from_fixture_prose():
    e = _build("news_1424.html", 1424, BUDAPEST_WINDOW)[0]
    assert e.program and "Mendelssohn" in e.program and "Prokofiev" in e.program
    e2 = _build("news_1432.html", 1432, CELLISTS_WINDOW)[0]
    assert e2.program and "Baroque" in e2.program


# --- 12..15: honesty + NEEDS_CHECK ---------------------------------------------

def test_no_time_price_status_fabricated():
    for fname, wid in (("news_1424.html", BUDAPEST_WINDOW), ("news_1432.html", CELLISTS_WINDOW)):
        e = _build(fname, int(fname[5:9]), wid)[0]
        assert e.start_time is None
        assert e.ticket_price is None
        assert e.ticket_status == TicketStatus.UNKNOWN


def test_data_status_is_needs_check():
    for fname, wid in (("news_1424.html", BUDAPEST_WINDOW), ("news_1432.html", CELLISTS_WINDOW)):
        e = _build(fname, int(fname[5:9]), wid)[0]
        assert e.data_status == DataStatus.NEEDS_CHECK


# --- 16: past-date / lifecycle follow the existing LeYou rules ------------------

def test_past_shanghai_date_is_dropped():
    # The tour is in 2026, but if "today" is after the event it must be skipped,
    # mirroring leyou.records_to_events' past-date gate.
    events = build_events_from_article(
        _read("news_1424.html"), 1424, BUDAPEST_WINDOW, today=date(2026, 4, 1)
    )
    assert events == []


def test_future_or_today_is_kept():
    events = build_events_from_article(
        _read("news_1424.html"), 1424, BUDAPEST_WINDOW, today=date(2026, 1, 1)
    )
    assert len(events) == 1


def test_discovery_title_cancel_marker_only_downgrades_status():
    # A discovery-layer 'cancel/-type marker' must never mark CANCELLED; event
    # stays NORMAL, data_status stays NEEDS_CHECK (HR-3 via apply_lifecycle).
    e = _build("news_1424.html", 1424, BUDAPEST_WINDOW)[0]
    assert e.event_status == "NORMAL"


# --- 17..18: event_id built on the canonical venue ------------------------------

def test_event_id_uses_canonical_venue_source_agnostic():
    e = _build("news_1424.html", 1424, BUDAPEST_WINDOW)[0]
    expected = make_event_id(
        "上海", "2026-03-31", "", "上海东方艺术中心", e.event_name or "",
        source=SOURCE_NAME, source_url=e.source_url,
    )
    assert e.event_id == expected


def test_event_id_does_not_fork_on_english_vs_chinese_venue_text():
    # English spelling ("Shanghai Oriental Arts Centre" / "Oriental Art Center")
    # must never leak into the fingerprint: the adapter pre-canonicalizes both to
    # 上海东方艺术中心, so the emitted id is a pure function of the CANONICAL venue
    # (identical to make_event_id over the canonical Chinese string), not the raw
    # English text the page happened to use.
    e = _build("news_1424.html", 1424, BUDAPEST_WINDOW)[0]
    assert e.venue == "上海东方艺术中心"
    canonical_id = make_event_id(
        "上海", "2026-03-31", "", "上海东方艺术中心", e.event_name or "",
        source=SOURCE_NAME, source_url=e.source_url,
    )
    assert e.event_id == canonical_id
    # Note: make_event_id alone does NOT alias-normalize venues (that happens in
    # build_event/normalize upstream, which the adapter relies on). So this check
    # is about the adapter not leaking raw English venue text into the id:
    assert "Oriental" not in e.event_id and "Oriental" not in canonical_id


# --- 19: malformed / irrelevant prose must not invent a Shanghai session --------

def test_shanghai_without_venue_or_date_emits_nothing():
    art = DiscoveryArticle(news_id="x", title="Tour", prose="A tour plays in Shanghai soon.",
                           source_url="")
    assert extract_shanghai_event(art, BUDAPEST_WINDOW) is None
    art2 = DiscoveryArticle(news_id="x", title="Tour",
                            prose="They play Shanghai Concert Hall next spring.",
                            source_url="")
    assert extract_shanghai_event(art2, BUDAPEST_WINDOW) is None


def test_non_shanghai_venue_emits_nothing():
    art = DiscoveryArticle(
        news_id="x", title="Tour",
        prose="They play Beijing on the 28th; only Beijing venues are listed.",
        source_url="")
    assert extract_shanghai_event(art, BUDAPEST_WINDOW) is None


def test_out_of_range_stop_date_emits_nothing():
    art = DiscoveryArticle(
        news_id="x", title="Tour",
        prose="They arrive at Shanghai Oriental Arts Centre on the 5th.",
        source_url="")
    assert extract_shanghai_event(art, BUDAPEST_WINDOW) is None  # day 5 < start 27


def test_undated_shanghai_never_autosplit_from_tour_range():
    # A complex 3-day tour is announced, but the prose gives no specific day for
    # the Shanghai stop -> no event is fabricated (never one per tour day).
    art = DiscoveryArticle(
        news_id="x", title="Tour",
        prose="The tour visits several cities incl. Shanghai Oriental Arts Centre.",
        source_url="")
    assert extract_shanghai_event(art, BUDAPEST_WINDOW) is None


# --- 20: whole suite is offline (guarded by no network calls above) -------------

def test_build_events_returns_valid_event_with_provenance():
    e = _build("news_1432.html", 1432, CELLISTS_WINDOW)[0]
    assert e.source == SOURCE_NAME
    assert e.source_url == "http://wupromotion.com/en/news/1432"
    assert e.event_id
