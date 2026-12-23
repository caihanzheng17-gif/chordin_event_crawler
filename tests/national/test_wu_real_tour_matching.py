"""M7 — Wu Promotion real-tour window matching regression.

Reproduces the real in-window China tours now on the live homepage Tour slider
(2026-11-27) and proves ``match_tour_window`` binds each current tour article to
its correct window after the direction-tolerated token-subset fix:

  * Jan Vogler  (news 1447, real article: "Cellist Jan Vogler's First
                 Large-Scale Solo Recital China Tour!") -> Jan Vogler China Tour
  * Jan Lisiecki (wordy + simple title forms)          -> Jan Lisiecki China Tour
  * Eifman Ballet of St. Petersburg                      -> Eifman ... 2026 China Tour

Also locks the mis-match boundaries (no wrong artist; no shared-first-name
cross-match) and the pre-existing simple-form matches (no regression).

The tour_windows fixture (tour_slider.html) already carries all three window
titles, and news_1447.html is the real Jan Vogler article captured live.
"""
from datetime import date
import os

from chordins_core.sources.wu_promotion import (
    TourWindow,
    _group_from_title,
    build_events_from_article,
    match_tour_window,
    parse_article,
    parse_homepage_windows,
)

_FIX = os.path.join(os.path.dirname(__file__), "..", "..", "chordins_core", "fixtures", "wu_promotion")
_TODAY = date(2026, 11, 27)


def _slider_windows():
    with open(os.path.join(_FIX, "tour_slider.html"), encoding="utf-8") as handle:
        return parse_homepage_windows(handle.read())


def _news(name):
    with open(os.path.join(_FIX, name), encoding="utf-8") as handle:
        return handle.read()


# --- the three real cases match their correct window -------------------------

def test_jan_vogler_real_article_matches_jan_vogler_window():
    """The real news 1447 title — wordy with the tour descriptors the slider
    omits — must bind 'Jan Vogler China Tour' (2026-12, Dec 3-14)."""
    windows = _slider_windows()
    group = _group_from_title(
        "Cellist Jan Vogler’s First Large-Scale Solo Recital China Tour!")
    assert group == "Cellist Jan Vogler’s First Large-Scale Solo Recital"
    win_title, win = match_tour_window(group, windows)
    assert win_title == "Jan Vogler China Tour"
    assert (win.year, win.month) == (2026, 12)
    assert win.start_day == 3 and win.end_day == 14


def test_jan_lisiecki_wordy_title_matches_jan_lisiecki_window():
    windows = _slider_windows()
    win_title, win = match_tour_window(
        _group_from_title("Pianist Jan Lisiecki is Going to Start His FIRST China Tour!"),
        windows,
    )
    assert win_title == "Jan Lisiecki China Tour"
    assert (win.year, win.month) == (2026, 12)
    assert win.start_day == 5 and win.end_day == 16


def test_jan_lisiecki_simple_title_matches_jan_lisiecki_window():
    windows = _slider_windows()
    win_title, win = match_tour_window(_group_from_title("Jan Lisiecki China Tour!"), windows)
    assert win_title == "Jan Lisiecki China Tour"
    assert (win.year, win.month) == (2026, 12)


def test_eifman_wordy_title_matches_eifman_window():
    windows = _slider_windows()
    win_title, win = match_tour_window(
        _group_from_title("Eifman Ballet of St. Petersburg is Going to Start its 2026 China Tour"),
        windows,
    )
    assert win_title == "Eifman Ballet of St. Petersburg 2026 China Tour"
    assert (win.year, win.month) == (2026, 11)
    assert win.start_day == 29


def test_eifman_the_x_title_matches_eifman_window():
    windows = _slider_windows()
    win_title, win = match_tour_window(
        _group_from_title("The Eifman Ballet of St. Petersburg 2026 China Tour"),
        windows,
    )
    assert win_title == "Eifman Ballet of St. Petersburg 2026 China Tour"


# --- mis-match boundaries (no wrong artist, no shared-first-name cross) ------

def test_shared_first_name_never_cross_matches_vogler_lisiecki():
    """Both real windows start with the first name 'Jan'. Neither a Vogler news
    title nor a Lisiecki news title may ever bind to the OTHER's window."""
    windows = _slider_windows()
    vo = match_tour_window(_group_from_title("Jan Vogler China Tour!"), windows)
    li = match_tour_window(_group_from_title("Jan Lisiecki China Tour!"), windows)
    assert vo[0] == "Jan Vogler China Tour"
    assert li[0] == "Jan Lisiecki China Tour"
    # Vogler identity must never bind the Lisiecki window and vice versa.
    vogler_tokens = set("jan vogler".split())
    lisiecki_tokens = set("jan lisiecki".split())
    assert not vogler_tokens.issubset(lisiecki_tokens)
    assert not lisiecki_tokens.issubset(vogler_tokens)


def test_artist_not_on_slider_returns_none():
    windows = _slider_windows()
    win_title, win = match_tour_window("Martha Argerich", windows)
    assert win_title is None and win is None


def test_jan_vogler_build_honest_zero_range_and_city_list_only():
    """/en/news/1447 (real) announces the tour as a DATE RANGE + CITY LIST ("Dec
    3rd to 14th, visiting Shanghai, Nanjing, Wuhan, Guangzhou, Shenzhen, Xi'an")
    with ticket links but NO per-stop day-of-month / "City | time on Month Dth"
    anchors. The fix makes the window bind; the conservative stop-extractors
    (form A/B/narrative) then correctly emit ZERO concrete Events because a
    date-range + city-list is never expanded into per-day, per-venue slots (the
    documented no-fabrication guard). This locks BOTH behaviours: matching is
    fixed, and no city-day Event is invented from an unscheduled range."""
    windows = _slider_windows()
    html = _news("news_1447.html")
    art = parse_article(html, "1447")
    win_title, win = match_tour_window(_group_from_title(art.title), windows)
    # The REAL understanding: the tour DOES bind its window (matching fixed)…
    assert win_title == "Jan Vogler China Tour"
    assert (win.year, win.month, win.start_day, win.end_day) == (2026, 12, 3, 14)
    # …but the article only states a range + city list (no per-stop day/venue).
    assert "Dec 3rd to 14th" in art.prose or "Dec 3rd" in art.prose
    assert "Guangzhou" in art.prose and "Shenzhen" in art.prose and "Shanghai" in art.prose
    events = build_events_from_article(html, "1447", win, today=_TODAY,
                                       cities=("上海", "广州", "深圳"))
    assert events == [], "range+city-list must NOT be expanded into fabricated per-day events"


# --- no regression for the pre-existing simple-form matches ------------------

def test_no_regression_existing_simple_matches():
    windows = _slider_windows()
    assert match_tour_window("Fazil Say", windows)[0] == "Fazil Say China Tour"
    assert match_tour_window("Kirill Gerstein", windows)[0] == "Kirill Gerstein China Tour"
    assert match_tour_window(
        "The 12 Cellists of the Berliner Philharmoniker", windows
    )[0] == "The 12 Cellists of the Berliner Philharmoniker China Tour"
