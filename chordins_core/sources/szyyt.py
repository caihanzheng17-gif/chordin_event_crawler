"""深圳音乐厅 official SSR venue/ticket source.

The site exposes the current performance list and each performance detail as
server-rendered HTML.  One detail page represents one concrete performance
session.  The Event schema has no ``buy_url`` field, so the adapter keeps the
official detail page in ``source_url`` and exposes the observed ticket link on
the parsed detail object for smoke/diagnostic use.  Ticket status is UNKNOWN
unless the page contains an explicit status token; a buy button alone is not
evidence of ON_SALE.
"""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from html import unescape
from html.parser import HTMLParser
import re
from typing import Callable, Iterable, List, Optional
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from chordins_core.models.event import DataStatus, Event, EventStatus, TicketStatus
from chordins_core.pipeline import classify
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate


SOURCE_NAME = "szyyt"
BASE_URL = "https://www.szyyt.com/"
CITY = "深圳"
CANONICAL_VENUE = "深圳音乐厅"
DEFAULT_HEADERS = {"User-Agent": "Chordins-Event-Crawler/1.0"}


class SzyytError(RuntimeError):
    """Raised for transport or structurally unusable source responses."""


@dataclass
class DiscoveredShow:
    show_id: str
    title: str
    event_date: str
    start_time: str
    source_url: str


@dataclass
class ParsedShow:
    show_id: str
    title: str
    event_date: Optional[str]
    start_time: Optional[str]
    venue: str
    venue_hall: Optional[str]
    performers: Optional[str]
    conductor: Optional[str]
    soloists: Optional[str]
    program: Optional[str]
    ticket_price: Optional[str]
    ticket_status: str
    event_status: str
    buy_url: Optional[str]
    source_url: str


def _clean(value: str) -> str:
    value = unescape(re.sub(r"<[^>]+>", " ", value))
    value = value.replace("\xa0", " ")
    return re.sub(r"\s+", " ", value).strip()


def _date_time(value: str) -> tuple[Optional[str], Optional[str]]:
    match = re.search(
        r"(20\d{2})[年./-](\d{1,2})[月./-](\d{1,2})[^0-9]{0,30}(\d{1,2}):(\d{2})",
        value,
    )
    if not match:
        return None, None
    year, month, day, hour, minute = (int(part) for part in match.groups())
    try:
        parsed = date(year, month, day)
    except ValueError:
        return None, None
    return parsed.isoformat(), f"{hour:02d}:{minute:02d}"


def _show_id(url: str) -> Optional[str]:
    match = re.search(r"show_(\d+)\.html", url)
    return match.group(1) if match else None


def discover(home_html: str, today: Optional[date] = None) -> List[DiscoveredShow]:
    """Parse upcoming one-session cards from the official homepage response.

    The homepage embeds a hero slider whose anchors carry only ``<img>`` (no
    text), plus the real promo cards whose anchors wrap ``name``/``time`` divs.
    To avoid pairing a bare hero href with the *next* card's title/date, each
    anchor is treated as its own block and the ``name``/``time`` values are only
    read from inside the same ``<a>...</a>``.
    """
    found: List[DiscoveredShow] = []
    cutoff = today or date.today()
    # Anchor-scoped: href must be '/performance/show_<id>.html'; the block
    # extends to the matching </a> (these anchors are non-nested on the site).
    card_re = re.compile(
        r'<a\s+href=["\']([^"\']*?/performance/show_\d+\.html)["\'][^>]*>(.*?)</a>',
        re.S | re.I,
    )
    name_re = re.compile(r'<div\s+class=["\']name["\']>(.*?)</div>', re.S | re.I)
    time_re = re.compile(
        r'<div\s+class=["\']time["\']>\s*演出时间：\s*(.*?)</div>', re.S | re.I
    )
    seen = set()
    for match in card_re.finditer(home_html):
        url, block = match.groups()
        title_match = name_re.search(block)
        time_match = time_re.search(block)
        show_id = _show_id(url)
        if not show_id or not title_match or not time_match:
            continue
        event_date, start_time = _date_time(_clean(time_match.group(1)))
        title = _clean(title_match.group(1))
        if not title or not event_date or not start_time:
            continue
        if event_date < cutoff.isoformat() or show_id in seen:
            continue
        seen.add(show_id)
        found.append(DiscoveredShow(show_id, title, event_date, start_time, urljoin(BASE_URL, url)))
    return sorted(found, key=lambda item: (item.event_date, item.start_time, item.show_id))


def _label_value(html: str, label: str) -> Optional[str]:
    match = re.search(
        rf"<li\b[^>]*>.*?{re.escape(label)}\s*(.*?)</li>", html, re.S | re.I
    )
    return _clean(match.group(1)) if match else None


_BULLET = {ord("•"): "·", ord("・"): "·", ord("∙"): "·"}


def _norm(s: str) -> str:
    """Fold consecutive whitespace to a single ordinary space, strip, then map
    the observed middle-dot glyph variants (• U+2022 / ・ U+30FB / ∙ U+2219) to
    a single canonical dot (· U+00B7).

    This is 方案 A2' 候选 B: whitespace is *collapsed*, never deleted, so a
    real space that distinguishes content (e.g. `柴可夫斯基 天鹅湖` vs
    `柴可夫斯基天鹅湖`) is preserved.  No other character mapping is added.
    """
    return re.sub(r"\s+", " ", s).strip().translate(_BULLET)


def _norm_eq(a: str, b: str) -> bool:
    return _norm(a) == _norm(b)


def _program(html: str) -> Optional[str]:
    # SZSO season pages use a full-width colon variant (`演出曲目：`) and wrap
    # every program line in <strong>...</strong>.  The old look-ahead
    # `(?=<strong>|</div>)` stopped at the first *internal* <strong> and
    # truncated the program; allowing only the no-colon form also missed the
    # colon variant entirely.  Match both colon forms and bound the block at
    # </div> so capture spans internal <strong> tags (multi-<strong> program).
    chunks = re.findall(
        r"演出曲目[：:]?</strong>(.*?)(?=</div>)", html, re.S | re.I
    )
    lines: List[str] = []
    for chunk in chunks:
        text = _clean(chunk)
        # Drop the standard "program subject to change" placeholder in any of
        # its observed variants (现场 / 当日 / 与顺序 / with a leading `*` or
        # `注：`, optionally wrapped in （）); it must never be kept as if it
        # were a program item.
        text = re.sub(r"[（(]?\s*\*?\s*注?\s*[：:]?\s*曲目[^（(\n]*?为准\s*[）)!！]?", "", text)
        # SZSO pages append a venue funding-attribution sentence after the
        # program inside the same block; it is not a program item.
        text = text.replace("本项目由深圳市宣传文化事业发展专项基金资助", "")
        # Schiff tour pages splice a promotional sentence between duplicated
        # program blocks inside the same capture; drop the exact registered
        # copy (C1) so it is not kept as if it were a program item.
        text = text.replace("享誉世界的钢琴家、指挥家、教育家和学术名家 携手世界上历史最悠久的交响乐团之一", "")
        text = re.sub(r"[（(]\s*[）)]", "", text).strip(" *；;")
        # A2': collapse ONLY full segments that are equal after normalization
        # (whitespace-folded + middle-dot-canonical).  Exact (byte) equality is a
        # subset of normalized equality, so no separate byte check is needed.
        # First segment's ORIGINAL display text is always kept; we never write a
        # normalized string back into `lines`.  No substring/containment/fuzzy or
        # order-independent matching.
        if text and not any(_norm_eq(text, line) for line in lines):
            lines.append(text)
    return "；".join(lines) or None


def _role(program: Optional[str], role: str) -> Optional[str]:
    if not program:
        return None
    match = re.search(rf"{role}\s*[:：]\s*([^；;。]+)", program)
    return match.group(1).strip() if match else None


_CREDIT_ROLE_RE = re.compile(
    r"(指挥|钢琴|小提琴|中提琴|大提琴|低音提琴|长笛|双簧管|单簧管|巴松|圆号|"
    r"小号|长号|竖琴|演唱|演奏|乐团|合唱团|合唱)\s*[/：:]\s*"
    r"([^、，,；;]+)"
)


def _credits(artist: Optional[str]) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Split the site's explicit role/name credit string conservatively."""
    if not artist:
        return None, None, None
    matches = _CREDIT_ROLE_RE.findall(artist)
    if not matches:
        return artist, None, None
    conductors: List[str] = []
    performers: List[str] = []
    soloists: List[str] = []
    for role, name in matches:
        name = name.strip()
        if role == "指挥":
            conductors.append(name)
        elif role in {"演唱", "演奏", "乐团", "合唱团", "合唱"}:
            performers.append(name)
        else:
            soloists.append(name)
    if not performers:
        performers.extend(
            match.strip()
            for match in re.findall(r"[^、，,；;]*?(?:交响乐团|合唱团|爱乐乐团)", artist)
        )

    def join(values: Iterable[str]) -> Optional[str]:
        unique = list(dict.fromkeys(value for value in values if value))
        return "；".join(unique) or None

    return join(performers), join(conductors), join(soloists)


class _TicketStatusParser(HTMLParser):
    """Collect text only from an explicitly named ticket-status element."""

    _MARKER_RE = re.compile(
        r"(?:ticket|sale|售票|票务).*(?:status|state)|"
        r"(?:status|state).*(?:ticket|sale|售票|票务)",
        re.I,
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._depth = 0
        self._parts: List[str] = []
        self.text: List[str] = []

    @classmethod
    def _is_status_element(cls, attrs: list[tuple[str, Optional[str]]]) -> bool:
        for key, value in attrs:
            value = value or ""
            if key.lower() == "data-status" or cls._MARKER_RE.search(value):
                return True
        return False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        if self._depth:
            self._depth += 1
        elif self._is_status_element(attrs):
            self._depth = 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        if self._is_status_element(attrs):
            self.text.append(" ".join(self._parts))
            self._parts.clear()

    def handle_endtag(self, tag: str) -> None:
        if not self._depth:
            return
        self._depth -= 1
        if not self._depth:
            self.text.append(" ".join(self._parts))
            self._parts.clear()

    def handle_data(self, data: str) -> None:
        if self._depth:
            self._parts.append(data)


def _ticket_status(html: str) -> str:
    """Read status tokens only from an explicitly named ticket-status area.

    Detail-page prose can mention a future sale rule or another sales window.
    It is not evidence that this event is sold out.  The site currently does
    not expose a structured status area on the real pages, so those pages stay
    UNKNOWN; an ordinary ticket link is intentionally ignored.
    """
    parser = _TicketStatusParser()
    parser.feed(html)
    text = _clean(" ".join(parser.text))
    if not text:
        return TicketStatus.UNKNOWN
    if re.search(r"已售罄|售罄|sold\s*out", text, re.I):
        return TicketStatus.SOLD_OUT
    if re.search(r"暂停售票|停止售票|不可售|closed", text, re.I):
        return TicketStatus.NOT_ON_SALE
    return TicketStatus.UNKNOWN


def parse_detail(html: str, source_url: str) -> ParsedShow:
    """Parse one real detail response without inventing absent fields."""
    show_id = _show_id(source_url) or ""
    title_match = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
    title = _clean(title_match.group(1)) if title_match else ""
    artist = _label_value(html, "演出：")
    # The organizer is intentionally read only to verify that the page carries
    # it; Event has no organizer field and it must never be mistaken for an
    # artist/ensemble.
    _organizer = _label_value(html, "主办：")
    time_text = _label_value(html, "时间：") or ""
    place_text = _label_value(html, "地点：") or ""
    price = _label_value(html, "票价：")
    event_date, start_time = _date_time(time_text)

    place_text = re.sub(r"\s+", "", place_text)
    venue = CANONICAL_VENUE if place_text.startswith(CANONICAL_VENUE) else None
    hall = place_text[len(CANONICAL_VENUE):] if venue else None
    hall = hall or None
    program = _program(html)
    performers, credit_conductor, credit_soloists = _credits(artist)
    conductor = credit_conductor or _role(program, "指挥")
    soloists = credit_soloists
    if performers is None and artist and not credit_conductor and not credit_soloists:
        performers = artist
    event_status = EventStatus.NORMAL
    if re.search(r"取消", title):
        event_status = EventStatus.CANCELLED
    elif re.search(r"延期|改期", title):
        event_status = EventStatus.POSTPONED

    buy_match = re.search(
        r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>\s*立即购票\s*</a>',
        html,
        re.S | re.I,
    )
    buy_url = urljoin(source_url, unescape(buy_match.group(1))) if buy_match else None
    return ParsedShow(
        show_id=show_id,
        title=title,
        event_date=event_date,
        start_time=start_time,
        venue=venue or CANONICAL_VENUE,
        venue_hall=hall,
        performers=performers,
        conductor=conductor,
        soloists=soloists,
        program=program,
        ticket_price=price,
        ticket_status=_ticket_status(html),
        event_status=event_status,
        buy_url=buy_url,
        source_url=source_url,
    )


def build_event(show: ParsedShow, fetched_at: Optional[str] = None) -> Event:
    """Build one Event per concrete detail page/session."""
    scope = classify.classify(
        program_text=show.program or "",
        performer_text=show.performers or "",
        title_text=show.title,
    )
    event = Event(
        event_id=make_event_id(
            CITY, show.event_date or "", show.start_time or "", show.venue, show.title,
            source=SOURCE_NAME, source_url=show.source_url,
        ),
        event_name=show.title,
        music_scope=scope,
        event_date=show.event_date,
        start_time=show.start_time,
        city=CITY,
        venue=show.venue,
        venue_hall=show.venue_hall,
        performers=show.performers,
        conductor=show.conductor,
        soloists=show.soloists,
        program=show.program,
        ticket_price=show.ticket_price,
        ticket_status=show.ticket_status,
        event_status=show.event_status,
        source=SOURCE_NAME,
        source_url=show.source_url,
        last_updated=fetched_at or datetime.now(timezone.utc).isoformat(),
    )
    validate(event)
    apply_lifecycle(event, discovery_title=event.event_name)
    return event


def fetch(url: str) -> str:
    request = Request(url, headers=DEFAULT_HEADERS)
    try:
        with urlopen(request, timeout=30) as response:
            return response.read().decode(response.headers.get_content_charset() or "utf-8", errors="replace")
    except Exception as exc:
        raise SzyytError(f"failed to fetch {url}: {exc}") from exc


def crawl(
    home_html: Optional[str] = None,
    fetcher: Callable[[str], str] = fetch,
    today: Optional[date] = None,
) -> List[Event]:
    """Discover homepage cards, fetch their detail pages, and emit Events."""
    home = home_html if home_html is not None else fetch(BASE_URL)
    events = []
    for show in discover(home, today=today):
        detail_html = fetcher(show.source_url)
        events.append(build_event(parse_detail(detail_html, show.source_url)))
    return events
