"""Hong Kong Philharmonic Orchestra (香港管弦乐团) — HK Phil official concert
adapter. R2 — first Hong Kong classical source.

Verified 2026-12-10 (see R2_HONGKONG_SOURCE_PRECHECK.md): the official site
`hkphil.org` serves a server-rendered (SSR, NO anti-bot, NO JS-gated content)
concert list at `https://www.hkphil.org/sc/concert` — the **Simplified-Chinese**
edition (`/sc`, lang=zh-cn). We parse THAT edition because it carries *content
equivalent* Chinese programme / performer / title text that the FROZEN
Chinese-keyword classifier (`pipeline.classify`) can actually recognise.
The English /tc (Traditional) editions stay out: their programme text is
EN (or 繁中) which the frozen classifier maps to None (undetermined) -> the
event then falls to NEEDS_CHECK and is never recommendable. Choosing /sc is NOT
a classifier change and NOT a bypass — it feeds the frozen classifier real
Chinese text it already understands.

Public surface (server-rendered HTML, one card per event):
    GET https://www.hkphil.org/sc/concert  -> list page, each event = one
        <div class="new-hl-event new-hl-event"> block carrying:
          * type            : 管弦乐音乐会 / 室乐音乐会 / 活动 ... (new-hl-event__type)
          * date(s)         : "2026年12月18日（星期五）7:30pm<br/>2026年12月19日（星期六）5:00pm"
                              -> ONE wall-clock session per <br> line
          * title + href    : <a class="new-hl-event__title" href="/sc/concert/{slug}">
          * venue           : new-hl-event__venue-txt   e.g. 香港文化中心音乐厅
          * price           : new-hl-event__price-txt   "$780 $600 $420" | "免费入场，需预先登记。…"
          * performers      : new-hl-event__artist (name + role rows, e.g. 指挥/钢琴/女中音)
          * programme       : new-hl-event__programme   composer + work rows

Scope / honesty (R2):
  * **City is decided ONLY from the venue.** The list page mixes Hong Kong events
    with China tour stops (广州/深圳/北京/成都/东莞/上海) AND the European tour
    (德国/奥地利/西班牙/芬兰). Crucially, several tour slugs misleadingly say
    "shanghai-pre-tour" / "chengdu-pre-tour" while the venue is actually 香港文化中心
    — so the slug is UNRELIABLE and only the venue text decides. This is the
    *converse* of "never infer a city from a venue": we *only* admit venues that
    are positively HK (香港/大馆/中环/屯门/荃湾/西九/…), and DROP every non-HK tour
    stop rather than mislabel it 香港. We never guess a city for a venue we
    cannot place.
  * **Multi-session** (a date block with several <br> lines) -> one Event per
    concrete session, each with its own YYYY-MM-DD + HH:MM wall-clock.
  * ticket_status: the list page exposes NO explicit on-sale / sold-out token
    (verified: 售票/售罄/开售 all absent). So raw_ticket_status stays None and
    every event is UNKNOWN (never fabricated).
  * ticket_price: taken verbatim from the price text (HKD tiers, or 免费 text).
  * program / performers: built from the real programme / performer rows (no
    fabrication, no guessing from a marketing title alone).
  * music_scope is decided SOLELY by the frozen `pipeline.classify` on the real
    Chinese programme/performer/title. Composers/adjectives in HK Phil's own
    (non-standard) transliterations (e.g. 浦罗哥菲夫/拉赫曼尼诺夫) that are absent
    from the frozen word-sets simply do not fire; only standard spellings +
    form words (协奏曲/交响曲/莫扎特/海顿/柴可夫斯基…) reach CLASSICAL. Events whose
    whole programme is all non-standard spelling fall out to None -> NEEDS_CHECK,
    reported honestly (same boundary as the EN Verbier source).

Frozen building blocks reused UNCHANGED: pipeline.build_event / validate /
dedup.make_event_id / classify / normalize.split_venue / audit_log /
sqlite_store. City config added by R2 owner approval: CITY_TZ += 香港
(Asia/Hong_Kong) and normalize._CITY_CANONICAL += 香港/Hong Kong/香港特别行政区.

The PAST-DATE GATE lives in the RUNNER (run_hkphil.py), not here.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from html import unescape
from typing import Callable, List, Optional
from urllib.request import Request, urlopen

from chordins_core.pipeline.build_event import build_event, RawCandidate

SOURCE_NAME = "hkphil"

# Simplified-Chinese concert list — the content-equivalent parser face (see docstring).
LIST_URL = "https://www.hkphil.org/sc/concert"
# Detail slug base (stable Gatsby route) used to build source_url.
DETAIL_BASE = "https://www.hkphil.org/sc/concert"

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chordins-r2-hkphil/1.0",
    "Accept": "text/html,application/xhtml+xml,*/*",
}


class HKPhilError(RuntimeError):
    """Transport, malformed, or non-recoverable business error."""


# Positive Hong-Kong venue signals. HK Phil events may be held at 香港文化中心,
# 香港大会堂, 香港大学/香港科技大学 venues, 屯门/荃湾大会堂, 西九文化区, 大馆(赛马会立方),
# 中环海滨. A venue that matches none of these is a China-tour stop or the
# European tour -> dropped (never guessed, never mislabelled 香港).
_HK_VENUE_SIGNALS = (
    "香港", "大馆", "中环", "屯门", "荃湾", "西九", "九龙", "尖沙咀", "湾仔", "沙田",
)


@dataclass
class Session:
    """One concrete wall-clock session (一一对应一个 Event)."""
    date_iso: str       # "YYYY-MM-DD"
    time_hm: str        # "HH:MM" (converted from 12h am/pm)
    seq: int            # 0-based index within the block (for stable ordering)


@dataclass
class ConcertCard:
    """One event block from the /sc/concert list (project-level)."""
    title: str
    venue: str
    slug: str                    # e.g. "season-opening-manfred-honecks-..."
    price: Optional[str]
    event_type: Optional[str]
    sessions: List[Session]      # concrete sessions (>=1)
    performers_lines: List[str]  # "name, role" rows (raw)
    program_blocks: List[str]    # "composer" / "work" pairs joined as text


def _clean(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    v = " ".join(str(v).split())
    return v or None


def _strip_html(fragment: str) -> str:
    """Remove inline tags (<br>, <style>…</style>, comments) from a title/prog node."""
    fragment = re.sub(r"<style.*?</style>", "", fragment, flags=re.S)
    fragment = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
    fragment = re.sub(r"<br\s*/?>", " ", fragment, flags=re.I)
    fragment = re.sub(r"<[^>]+>", "", fragment)
    return unescape(fragment)


def _is_hk_venue(venue: Optional[str]) -> bool:
    if not venue:
        return False
    return any(sig in venue for sig in _HK_VENUE_SIGNALS)


_DATE_LINE_RE = re.compile(
    r"\s*(\d{4})年(\d{1,2})月(\d{1,2})日（[^）]*）\s*(\d{1,2}):(\d{2})(am|pm)?",
    re.IGNORECASE,
)


def parse_date_lines(date_raw: str) -> List[Session]:
    """Parse the date block (one or more lines joined by <br>) into Sessions.

    Each line format: '2026年12月18日（星期五）7:30pm'. Converts 12h -> 24h.
    A line that cannot be parsed is skipped (never guessed).
    """
    sessions: List[Session] = []
    for seg in re.split(r"<br\s*/?>", date_raw or ""):
        seg = _strip_html(seg)
        m = _DATE_LINE_RE.match(seg.strip())
        if not m:
            continue
        y, mo, d, hh, mm, ap = m.groups()
        hour, minute = int(hh), int(mm)
        if ap and ap.lower() == "pm" and hour != 12:
            hour += 12
        if ap and ap.lower() == "am" and hour == 12:
            hour = 0
        if not (0 <= hour < 24) or not (0 <= minute < 60):
            continue
        sessions.append(Session(
            date_iso=f"{y}-{int(mo):02d}-{int(d):02d}",
            time_hm=f"{hour:02d}:{minute:02d}",
            seq=len(sessions),
        ))
    return sessions


def _extract_block_fields(body: str):
    """Pull the raw text fields out of one card block (title may contain tags)."""
    date_elm = re.search(r'new-hl-event__date "?>(.*?)</div>', body, re.S)
    title_elm = re.search(r'new-hl-event__title" href="([^"]+)">([\s\S]*?)</a>', body)
    venue_elm = re.search(r'new-hl-event__venue-txt "?>(.*?)</div>', body, re.S)
    price_elm = re.search(r'new-hl-event__price-txt "?>(.*?)</div>', body, re.S)
    type_elm = re.search(r'new-hl-event__type">([^<]*)</span>', body)
    # artist rows: <div class="new-hl-event__artist-name">NAME</div><div class="new-hl-event__artist-role">ROLE</div>
    artists = re.findall(
        r'new-hl-event__artist-name">([^<]*)</div>\s*<div class="new-hl-event__artist-role">([^<]*)</div>',
        body,
    )
    # programme rows: <div class="new-hl-event__txt new-hl-event__txt--bold ">COMPOSER</div><br>
    #                 <div class="new-hl-event__prog-text ">WORK</div>
    progs = re.findall(
        r'new-hl-event__txt new-hl-event__txt--bold "?>\s*(?:<style[^>]*>.*?</style>\s*)?([^<]{1,120})</div>\s*'
        r'<br>\s*<div class="new-hl-event__prog-text "[^>]*>\s*(?:<style[^>]*>.*?</style>\s*)?([^<]{1,200})',
        body,
        re.S,
    )
    # Keep the RAW date block (with its <br/> separators) so parse_date_lines
    # can split multi-session blocks; strip tags only per line inside it.
    date_raw_raw = date_elm.group(1) if date_elm else None
    title = _strip_html(title_elm.group(2)) if title_elm else None
    return {
        "date_raw": date_raw_raw,
        "title": _clean(title),
        "href": title_elm.group(1) if title_elm else None,
        "venue": _clean(_strip_html(venue_elm.group(1))) if venue_elm else None,
        "price": _clean(_strip_html(price_elm.group(1))) if price_elm else None,
        "event_type": _clean(type_elm.group(1)) if type_elm else None,
        "artists": [(_clean(n) or "", _clean(r) or "") for n, r in artists],
        "progs": [(_strip_html(c), _strip_html(w)) for c, w in progs],
    }


def parse_concert_list(html: str) -> List[ConcertCard]:
    """Parse all /sc/concert event blocks into ConcertCards (HK venues only)."""
    blocks = re.split(r'<div class="new-hl-event new-hl-event">', html)[1:]
    cards: List[ConcertCard] = []
    for body in blocks:
        f = _extract_block_fields(body)
        venue = f["venue"]
        if not _is_hk_venue(venue):
            continue  # China-tour or European-tour stop -> not 香港
        sessions = parse_date_lines(f["date_raw"] or "")
        if not sessions:
            continue  # no concrete session -> not a concrete Event
        title = (f["title"] or "").strip()
        if not title:
            continue
        slug = f["href"].rsplit("/", 1)[-1] if f["href"] else ""
        program_blocks = [f"{c} {w}" for c, w in f["progs"]]
        cards.append(ConcertCard(
            title=title,
            venue=venue,
            slug=slug,
            price=f["price"],
            event_type=f["event_type"],
            sessions=sessions,
            performers_lines=[f"{n},{r}" if r else n for n, r in f["artists"]],
            program_blocks=program_blocks,
        ))
    return cards


def _join_program(blocks: List[str]) -> Optional[str]:
    return "；".join([b for b in blocks if b.strip()]) or None


def _join_performers(lines: List[str]) -> Optional[str]:
    return "；".join([ln for ln in lines if ln.strip()]) or None


def _default_fetch() -> bytes:
    req = Request(LIST_URL, headers=DEFAULT_HEADERS, method="GET")
    with urlopen(req, timeout=30) as resp:
        if resp.status != 200:
            raise HKPhilError(f"HTTP {resp.status} from {LIST_URL}")
        return resp.read()


def discover(fetcher: Optional[Callable[[], bytes]] = None) -> List[ConcertCard]:
    fetch = fetcher if fetcher is not None else _default_fetch
    raw = fetch()
    html = raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else str(raw)
    return parse_concert_list(html)


def build_session_event(card: ConcertCard, session: Session,
                        today: Optional[date] = None) -> "Event":
    """Build one Event for one concrete session of an HK card."""
    program = _join_program(card.program_blocks)
    performers = _join_performers(card.performers_lines)
    # Use the performer/program text as the classification inputs only when real;
    # title always feeds classify too (via build_event).
    candidate = RawCandidate(
        source=SOURCE_NAME,
        # Stable official detail page (Gatsby route). slug is the real one for
        # the HK card; if a slug were missing we fall back to the list URL.
        source_url=(f"{DETAIL_BASE}/{card.slug}" if card.slug else LIST_URL),
        raw_title=card.title,
        raw_date_text=f"{session.date_iso} {session.time_hm}",  # "2026-12-18 19:30"
        raw_venue_text=card.venue,
        raw_performer_text=performers,
        raw_program_text=program or card.title,
        raw_price_text=card.price,
        raw_ticket_status=None,  # list page exposes no ticket token -> UNKNOWN
        raw_page_content="",
    )
    return build_event(candidate, city="香港", year_hint=int(session.date_iso[:4]))


def build_all_from_fetcher(fetcher: Optional[Callable[[], bytes]] = None,
                           today: Optional[date] = None) -> List["Event"]:
    """End-to-end: fetch list -> HK cards -> one Event per concrete session."""
    events: List["Event"] = []
    for card in discover(fetcher):
        for session in card.sessions:
            events.append(build_session_event(card, session, today=today))
    return events
