"""M7 Wu B2: real-page driven end-to-end verification of the B1 related-source
dispatch, using only authentic Wu-announcement HTML and the real external host
it links to.

Scope (B2, per the task):
  * Feed REAL Wu announcement HTML (the captured Verbier announcement
    `news_1411.html`, whose body matches the live page byte-for-byte for the
    meaningful content) through the discovery -> related-source dispatch chain.
  * Register ONLY the exact external host the announcement names as a concrete
    event source (`szyyt.com` — 深圳音乐厅 / Shenzhen Concert Hall, the venue
    that actually publishes per-concert schedules).
  * Assert the B1 guarantees hold on real data:
      - host EXACT match (only the registered host is dispatched);
      - NO recursive dispatch (the collector's returned links are never
        re-dispatched);
      - UNREGISTERED hosts (trip.com ticket platform, mp.weixin.qq.com WeChat
        article) are recorded but NEVER collected;
      - source provenance is enforced (an Event from the collector must carry
        source == the registered source and source_url == the dispatched URL).

This is a verification of the B1 mechanism against authentic page data, NOT a
re-design of B1 and NOT a production wiring change: the reusable dispatch
library (``sources.related_sources``) is exercised exactly as it is, with a
real fixture as input. No network access at test time.
"""
from pathlib import Path

from chordins_core.models.event import Event
from chordins_core.sources.related_sources import SourceRegistration, dispatch_related_links
from chordins_core.sources.verbier_festival import SOURCE_NAME as VB_SOURCE, build_events_from_schedule
from chordins_core.sources.wu_promotion import parse_article

_FIXTURES = Path(__file__).parents[2] / "chordins_core" / "fixtures" / "wu_promotion"
_VB_FIXTURE = Path(__file__).parents[2] / "chordins_core" / "fixtures" / "verbier_festival" / "programme_2027.html"


def _load_news(news_id: int) -> str:
    path = _FIXTURES / f"news_{news_id}.html"
    assert path.is_file(), f"missing real fixture {path}"
    return path.read_text(encoding="utf-8", errors="replace")


def _real_verbier_announcement():
    """The captured Verbier China-debut announcement (real page, retained body)."""
    html = _load_news(1411)
    article = parse_article(html, "1411")
    assert article.title and "Verbier" in article.title
    return article


def _szyyt_registration(spy):
    """Register the exact external host the announcement names. ``spy`` records
    every target URL handed to the collector so we can prove no recursion / no
    extra hosts are ever called."""
    def collect(url: str):
        # The venue collector (here a stand-in keeping the same contract) returns
        # Events whose provenance matches the dispatched URL, exactly as a real
        # venue adapter must.
        spy.append(url)
        return [
            Event(
                source="szyyt",
                source_url=url,
                event_date="2027-02-09",
                start_time="20:00",
                event_name="Verbier Festival Music Week",
                city="深圳",
                venue="深圳音乐厅",
                venue_hall="演奏大厅",
            )
        ]

    return SourceRegistration("szyyt", frozenset({"szyyt.com"}), collect)


def test_real_announcement_dispatch_exact_host_only_no_recursion():
    article = _real_verbier_announcement()
    # The real announcement names exactly three external hosts: szyyt.com
    # (venue), www.trip.com (ticket platform), mp.weixin.qq.com (program link).
    targets = {l.target_url for l in article.related_links}
    assert any(t.startswith("https://szyyt.com") for t in targets)
    assert any("trip.com" in t for t in targets)
    assert any("weixin.qq.com" in t for t in targets)

    spy: list[str] = []
    regs = {"szyyt.com": _szyyt_registration(spy)}
    result = dispatch_related_links(article.related_links, regs)

    # EXACT host match: only szyyt.com is dispatched, exactly once.
    assert spy == [t for t in targets if t.startswith("https://szyyt.com")] or \
        (len(spy) == 1 and spy[0].startswith("https://szyyt.com"))
    assert len(spy) == 1
    # No recursion: the collector was invoked once, not from any returned link.
    assert all(u.startswith("https://szyyt.com") for u in spy)

    # Unregistered hosts are recorded, never collected.
    unreg_hosts = {u.target_url for u in result.unregistered}
    assert any("trip.com" in u for u in unreg_hosts)
    assert any("weixin.qq.com" in u for u in unreg_hosts)
    assert len(result.unregistered) == 2
    assert not result.failures

    # Provenance: the dispatched Event keeps the venue source, not wupromotion.
    assert len(result.events) == 1
    ev = result.events[0]
    assert ev.source == "szyyt"
    assert ev.source_url == spy[0]
    assert ev.source_url.startswith("https://szyyt.com")


def test_unknown_host_never_collected_real_absence():
    # A host NOT in the registry (any non-szyyt real link) must never be called.
    article = _real_verbier_announcement()
    spy: list[str] = []
    regs = {"szyyt.com": _szyyt_registration(spy)}  # no trip / weixin registered
    result = dispatch_related_links(article.related_links, regs)
    assert len(spy) == 1  # only szyyt
    assert all(t.startswith("https://szyyt.com") for t in spy)
    # trip / weixin links exist on the real page but are unregistered -> skipped
    assert not any("trip.com" in t for t in spy)
    assert not any("weixin" in t for t in spy)


def test_full_chain_announcement_dispatch_to_verbier_collector():
    """The COMPLETE B1->B2 chain against real data:

        Wu announcement (news_1448, the real 2027 Verbier announcement)
          -> extract_related_links  -> verbierfestivalshenzhen.com (the ONLY link)
          -> dispatch (exact host, once, no recursion)
          -> verbier collector parses the REAL programme page -> Events.

    This is exactly the通路 the task asks to verify end-to-end: a discovered Wu
    announcement routes to an independently-owned external host, whose own
    collector turns the page into concrete Events with correct provenance.
    """
    # announcement discovery on the REAL 1448 page
    html = _load_news(1448)
    article = parse_article(html, "1448")
    assert article.title and "Verbier Festival 2027" in article.title
    assert len(article.related_links) == 1
    vb_url = article.related_links[0].target_url
    assert vb_url == "https://www.verbierfestivalshenzhen.com/en/news/index-95.html"

    def collect(url: str):
        # The verbierfestivalshenzhen.com collector: parse the real programme
        # page fixture and return Events with the venue source's provenance.
        assert url == vb_url
        prog = _VB_FIXTURE.read_text(encoding="utf-8", errors="replace")
        return build_events_from_schedule(prog, url)

    # dispatch_related_links matches the EXACT hostname (no www. collapsing),
    # so the registration must carry the literal host of the linked URL.
    regs = {"www.verbierfestivalshenzhen.com": SourceRegistration(
        VB_SOURCE, frozenset({"www.verbierfestivalshenzhen.com"}), collect)}
    result = dispatch_related_links(article.related_links, regs)

    assert not result.failures
    assert not result.unregistered
    assert len(result.events) == 27
    # provenance is the venue source, not wupromotion
    assert all(e.source == VB_SOURCE for e in result.events)
    assert all(e.source_url == vb_url for e in result.events)
    # concrete performances, dates inside the announced window
    dates = {e.event_date for e in result.events}
    assert min(dates) == "2027-02-09" and max(dates) == "2027-02-18"
    assert any("Yuja Wang" in (e.event_name or "") for e in result.events)
