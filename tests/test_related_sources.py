from chordins_core.models.event import Event
from chordins_core.sources.related_sources import (
    RelatedLink,
    SourceRegistration,
    dispatch_related_links,
    extract_related_links,
)
from chordins_core.sources.wu_promotion import parse_article
from pathlib import Path


def test_extracts_only_article_body_http_links_and_resolves_relative_urls():
    html = '''<div class="article"><p class="conHide">intro</p><div><p>See
      <a href="https://official.example/show/1#top">Official show</a>
      <a href="javascript:alert(1)">bad</a>
      <a href="//other.example/show">other</a>
    </p></div></div><p>site footer <a href="https://footer.example/">footer</a></p>'''
    assert extract_related_links(html, "https://wu.example/en/news/1") == (
        RelatedLink("https://wu.example/en/news/1", "https://official.example/show/1",
                    "Official show"),
        RelatedLink("https://wu.example/en/news/1", "https://other.example/show", "other"),
    )


def test_dispatch_is_registered_non_recursive_and_keeps_source_provenance():
    calls = []

    def collect(url):
        calls.append(url)
        return [Event(source="venue_site", source_url=url, event_date="2027-02-09")]

    registrations = {
        "official.example": SourceRegistration("venue_site", frozenset({"official.example"}), collect)
    }
    links = (
        RelatedLink("https://wu.example/news/1", "https://official.example/show/1", "event"),
        RelatedLink("https://wu.example/news/1", "https://unknown.example/", "unknown"),
    )
    result = dispatch_related_links(links, registrations)
    assert calls == ["https://official.example/show/1"]
    assert result.events[0].source == "venue_site"
    assert result.events[0].source_url == "https://official.example/show/1"
    assert result.unregistered == (links[1],)
    assert not result.failures


def test_dispatch_rejects_wrong_provenance_and_records_failure():
    registration = SourceRegistration(
        "official", frozenset({"official.example"}),
        lambda _url: [Event(source="wupromotion", source_url="https://wu.example/news/2")],
    )
    link = RelatedLink("https://wu.example/news/2", "https://official.example/show/2", "event")
    result = dispatch_related_links((link,), {"official.example": registration})
    assert not result.events
    assert result.failures[0].source == "official"
    assert "mismatched source provenance" in result.failures[0].error


def test_two_distinct_wu_notices_expose_only_explicit_article_links():
    fixture_dir = Path(__file__).parents[1] / "chordins_core" / "fixtures" / "wu_promotion"
    article_urls = []
    for news_id in (1411, 1424):
        html = (fixture_dir / f"news_{news_id}.html").read_text(
            encoding="utf-8", errors="replace"
        )
        article = parse_article(html, str(news_id))
        assert article.related_links
        assert all(link.announcement_url == article.source_url for link in article.related_links)
        article_urls.extend(link.target_url for link in article.related_links)
    assert any("szyyt.com" in url for url in article_urls)
    assert any("shoac.com.cn" in url or "chncpa.org" in url for url in article_urls)
