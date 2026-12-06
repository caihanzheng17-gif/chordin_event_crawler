"""Controlled dispatch for explicitly linked, independently owned sources.

Wu articles are discovery records. This module extracts only anchors in the
article body and dispatches exact registered hosts to their own collector. It
does not fetch pages, recurse, merge fields, or change Event provenance.
"""
from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Callable, Iterable, Mapping, Optional
from urllib.parse import urljoin, urlsplit

from chordins_core.models.event import Event


@dataclass(frozen=True)
class RelatedLink:
    announcement_url: str
    target_url: str
    anchor_text: str


@dataclass(frozen=True)
class SourceRegistration:
    source: str
    hosts: frozenset[str]
    collect: Callable[[str], Iterable[Event]]


@dataclass(frozen=True)
class DispatchFailure:
    target_url: str
    source: str
    error: str


@dataclass(frozen=True)
class DispatchResult:
    events: tuple[Event, ...]
    failures: tuple[DispatchFailure, ...]
    unregistered: tuple[RelatedLink, ...]


class _BodyAnchors(HTMLParser):
    """Collect anchor pairs only within the article body paragraph region."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_body = False
        self.body_seen = False
        self.article_depth = 0
        self.article_closed = False
        self.paragraph_depth = 0
        self.anchor_href: Optional[str] = None
        self.anchor_text: list[str] = []
        self.links: list[tuple[str, str]] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "div" and not self.article_closed:
            if self.article_depth == 0 and "article" in attrs.get("class", "").split():
                self.article_depth = 1
            elif self.article_depth:
                self.article_depth += 1
        if not self.article_depth or self.article_closed:
            return
        if tag == "p" and "conHide" in attrs.get("class", "").split():
            self.body_seen = True
            self.in_body = False
            return
        if self.body_seen and tag == "p":
            self.in_body = True
            self.paragraph_depth += 1
        if self.in_body and tag == "a":
            self.anchor_href = attrs.get("href")
            self.anchor_text = []

    def handle_endtag(self, tag):
        if tag == "div" and self.article_depth:
            self.article_depth -= 1
            if self.article_depth == 0:
                self.article_closed = True
                self.in_body = False
                return
        if self.in_body and tag == "a" and self.anchor_href is not None:
            self.links.append((self.anchor_href, " ".join(self.anchor_text).strip()))
            self.anchor_href = None
            self.anchor_text = []
        if self.in_body and tag == "p":
            self.paragraph_depth = max(0, self.paragraph_depth - 1)
            if self.paragraph_depth == 0:
                self.in_body = False

    def handle_data(self, data):
        if self.anchor_href is not None:
            self.anchor_text.append(data)


def extract_related_links(article_html: str, announcement_url: str) -> tuple[RelatedLink, ...]:
    """Return unique HTTP(S) article-body anchors, resolved against the article URL."""
    parser = _BodyAnchors()
    parser.feed(article_html or "")
    found: list[RelatedLink] = []
    seen: set[str] = set()
    for href, text in parser.links:
        target = urljoin(announcement_url, href.strip())
        parts = urlsplit(target)
        if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
            continue
        if parts.username or parts.password:
            continue
        target = parts._replace(fragment="").geturl()
        if target in seen:
            continue
        seen.add(target)
        found.append(RelatedLink(announcement_url, target, " ".join(text.split())))
    return tuple(found)


def dispatch_related_links(
    links: Iterable[RelatedLink], registrations: Mapping[str, SourceRegistration]
) -> DispatchResult:
    """Dispatch each registered direct link once; never inspect collector output."""
    events: list[Event] = []
    failures: list[DispatchFailure] = []
    unregistered: list[RelatedLink] = []
    for link in links:
        host = (urlsplit(link.target_url).hostname or "").lower().rstrip(".")
        registration = registrations.get(host)
        if registration is None or host not in registration.hosts:
            unregistered.append(link)
            continue
        try:
            collected = tuple(registration.collect(link.target_url))
            for event in collected:
                if event.source != registration.source or event.source_url != link.target_url:
                    raise ValueError("collector returned Event with mismatched source provenance")
            events.extend(collected)
        except Exception as exc:
            failures.append(DispatchFailure(link.target_url, registration.source,
                                            f"{type(exc).__name__}: {exc}"))
    return DispatchResult(tuple(events), tuple(failures), tuple(unregistered))
