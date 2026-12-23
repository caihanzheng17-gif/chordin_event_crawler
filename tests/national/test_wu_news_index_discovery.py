"""M7 — Wu Promotion official /en/news index discovery (Case D).

Locks the new dynamic article-discovery path:

  * ``sources.wu_promotion.parse_news_index`` reads the official /en/news index
    into de-duplicated (news_id, title, url) entries — the fixture
    ``news_index.html`` is the real captured page, so the test proves the real
    index yields news 1447 (Jan Vogler) etc.
  * invalid / duplicate / non-news links never corrupt the result.
  * a discovered article (real Jan Vogler, news 1447) flows through the existing
    ``match_tour_window`` -> ``build_events_from_article`` chain.
  * ``run_wu_promotion._resolve_real_news_ids`` picks the dynamic discovery and
    only falls back to the hardcoded ids when /en/news is empty or fails.
"""
from datetime import date
import os
import sys

# run_wu_promotion lives in <project root>/scripts (also where the test fixtures
# are reached from). Pytest runs from the package dir, so add it explicitly.
_SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

from scripts.national import run_wu_promotion as runwu
from chordins_core.sources import wu_promotion as wu

_FIX = os.path.join(os.path.dirname(__file__), "..", "..", "chordins_core", "fixtures", "wu_promotion")
_TODAY = date(2026, 11, 27)


def _read(name):
    with open(os.path.join(_FIX, name), encoding="utf-8") as handle:
        return handle.read()


def _slider_windows():
    return wu.parse_homepage_windows(_read("tour_slider.html"))


# --- parse_news_index: real fixture -------------------------------------------------

def test_parse_news_index_finds_jan_vogler_1447():
    idx = wu.parse_news_index(_read("news_index.html"))
    ids = [nid for nid, _t, _u in idx]
    assert 1447 in ids
    entry = dict((n, t) for n, t, _u in idx)
    assert "Jan Vogler" in entry[1447]
    # real Jan Vogler title recovered from the anchor text
    assert entry[1447].startswith("Cellist Jan Vogler")


def test_parse_news_index_preserves_other_real_ids():
    idx = wu.parse_news_index(_read("news_index.html"))
    ids = [nid for nid, _t, _u in idx]
    for expected in (1433, 1436, 1437, 1446):
        assert expected in ids


def test_parse_news_index_skips_bare_index_and_non_digit():
    # Bare /en/news (no id) and non-news hrefs must never be parsed as articles.
    html = ('<a href="/en/news">News Index</a>'
            '<a href="/en/about">About</a>'
            '<a href="/en/news/1447-cellist-jan-voglers-solo-recital-china-tour">Jan Vogler Tour!</a>'
            '<a href="/en/contact-us">Contact</a>')
    idx = wu.parse_news_index(html)
    assert [nid for nid, _t, _u in idx] == [1447]


def test_parse_news_index_dedups_duplicate_links():
    html = ('<a href="/en/news/1447-solo-recital-china-tour">Jan Vogler Tour!</a>'
            '<a href="/en/news/1447">Jan Vogler (plain)</a>'
            '<a href="/en/news/1447-solo-recital-china-tour">Jan Vogler Tour!</a>')
    idx = wu.parse_news_index(html)
    assert [nid for nid, _t, _u in idx] == [1447]
    # first non-empty title wins
    assert idx[0][1] == "Jan Vogler Tour!"


def test_parse_news_index_empty_page():
    assert wu.parse_news_index("<html><body>no news</body></html>") == []


# --- discovered article enters the existing match + build chain --------------------

def test_discovered_jan_vogler_flows_into_match_and_honest_zero():
    """The discovered Jan Vogler id (1447) is fetched and must bind its window
    (matching fix) yet still yield 0 Events (real article only has a date range +
    city list, no per-stop day/venue) — the expected, non-fabricating result."""
    windows = _slider_windows()
    html = _read("news_1447.html")
    art = wu.parse_article(html, "1447")
    win_title, win = wu.match_tour_window(wu._group_from_title(art.title), windows)
    assert win_title == "Jan Vogler China Tour"
    events = wu.build_events_from_article(html, "1447", win, today=_TODAY,
                                          cities=("上海", "广州", "深圳"))
    assert events == []


# --- run_wu_promotion._resolve_real_news_ids (dynamic, with explicit fallback) -----

def _make_args(news_ids=None, real=True):
    class A:  # minimal args stand-in
        def __init__(s):
            s.news_ids = news_ids
            s.real = real
            # attributes referenced by _args consumers
    return A()


def test_resolve_real_uses_dynamic_discovery(monkeypatch):
    monkeypatch.setattr(wu, "fetch_news_index",
                        lambda: _read("news_index.html"))
    args = _make_args(news_ids=None)
    result = runwu._resolve_real_news_ids(args, None)
    assert isinstance(result, tuple)
    assert 1447 in result
    assert 1436 in result and 1437 in result


def test_resolve_real_explicit_news_ids_wins(monkeypatch):
    # explicit --news-ids must be used verbatim (no fixture gate in REAL mode)
    monkeypatch.setattr(wu, "fetch_news_index",
                        lambda: (_ for _ in ()).throw(AssertionError("must not fetch")))
    args = _make_args(news_ids="1447, 1939")
    result = runwu._resolve_real_news_ids(args, None)
    assert result == (1447, 1939)


def test_resolve_real_falls_back_when_index_empty(monkeypatch):
    monkeypatch.setattr(wu, "fetch_news_index", lambda: "<html>no news</html>")
    args = _make_args(news_ids=None)
    assert runwu._resolve_real_news_ids(args, None) == runwu._DEFAULT_NEWS_IDS


def test_resolve_real_falls_back_when_index_fails(monkeypatch):
    def boom():
        raise wu.WuPromotionError("transport down")
    monkeypatch.setattr(wu, "fetch_news_index", boom)
    args = _make_args(news_ids=None)
    assert runwu._resolve_real_news_ids(args, None) == runwu._DEFAULT_NEWS_IDS


def test_resolve_real_dedups_to_unique_ids(monkeypatch):
    monkeypatch.setattr(wu, "fetch_news_index",
                        lambda: _read("news_index.html"))
    args = _make_args(news_ids=None)
    result = runwu._resolve_real_news_ids(args, None)
    assert len(result) == len(set(result))
