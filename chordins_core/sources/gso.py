"""广州交响乐团 GSO (Guangzhou Symphony Orchestra) official discovery adapter.

GSO is the Guangzhou Symphony Orchestra's official WordPress site. It is a
server-rendered source (no JS required) that exposes each concert as one page
at ``portfolio/concert-{date}/index.html`` — the date *is* the URL, which makes
the per-page -> one-Event mapping trivial (a concert page is one orchestra
concert performed on one night, matching the single-session Event model).

Discovery (PARTIAL, evidence-based):
  The 2026/27 season is enumerated by four per-series pages, each a structured
  grid of { portfolio/concert-{date}/index.html + title + date }:
      music-season-2026-27-subscription/  (乐季音乐会, 19 concerts)
      music-season-2026-27-festival/      (节庆音乐会, 2 concerts)
      music-season-2026-27-pops/          (周日音乐下午茶, 4 concerts)
      music-season-2026-27-happy-hour/    (乐聚星期三, 4 concerts)
  There is no sitewide /portfolio/ index (403) and no sitemap, and the
  homepage links only one old concert. Other 2026/27 nav series (湾区音乐双城季,
  特别制作) have no published page yetcars. So discovery covers the current
  season as published via these series pages — structured but PARTIAL (no
  universal archive index; ad-hoc one-offs could exist unreachable from these).

Detail page structure: a cast grid (Name，Role), a 看点 highlights prose block,
a promobox with 时间 / 地点 / 票价 / 网上购票, and a 曲目 (programme) tab with the
full work list and a 指挥：X / instrument：Y cast block. This gives explicit
date, time, venue, price, cast (conductor + soloists) and programme — richer
than a prose-only Discovery source but still a Discovery layer: GSO exposes NO
ticket status, so ticket_status is always UNKNOWN and the buy button points at
a Xinghai PHP endpoint (neweventdetail.php / neweventsearchresult.php) that
currently 404s -> recorded as BUY_URL_UNAVAILABLE, never fabricated.

City is fixed  广州 (GSO's home; never guessed from the title). Venue identity is
fixed at the Adapter layer: 星海音乐厅 is a single canonical institution, so
venue=星海音乐厅 and the hall token (交响乐厅 etc.) is venue_hall. Because the
shared build_event would run split_venue and wrongly chop "星海音乐厅" into
venue=星海 / hall=音乐厅, this adapter builds through build_event (so
normalize/classify/validate/dedup all participate untouched) and then re-pins
venue=星海音乐厅, re-derives the fingerprint and re-validates — the same pattern
as the Shanghai Concert Hall adapter. normalize.py is not touched.

TLS: www.gso.org.cn serves a normal TLS certificate that verifies cleanly with
the default context (no CRYPT_E_REVOCATION_OFFLINE issue, unlike Xinghai), so
this adapter adds no SSL workaround.
"""
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Dict, List, Optional
from urllib.request import Request, urlopen

from chordins_core.models.event import Event, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate

SOURCE_NAME = "gso"
BASE_URL = "https://www.gso.org.cn"
CONCERT_PATH = "/portfolio/concert-{date}/index.html"

# The four 2026/27 season-series pages that enumerate the current season. Each
# is a structured grid of concerts (URL + title), verified live 2026-09-21.
SEASON_PATHS = {
    "subscription": "/music-season-2026-27-subscription/",
    "festival": "/music-season-2026-27-festival/",
    "pops": "/music-season-2026-27-pops/",
    "happy-hour": "/music-season-2026-27-happy-hour/",
}

# The venue is a single canonical institution; the hall lives in venue_hall.
CANONICAL_VENUE = "星海音乐厅"
CITY = "广州"
# GSO's own concerts are performed by the Guangzhou Symphony Orchestra itself.
ENSEMBLE = "广州交响乐团"


class GSOError(RuntimeError):
    """Raised for transport, HTTP, or non-recoverable parse errors."""


@dataclass
class DiscoveredConcert:
    """One concert enumerated by a season-series discovery page."""
    slug_date: str            # the YYYY-MM-DD carried in the concert URL
    title: str                # the series-page title (e.g. 乐季音乐会 2)
    source: str = SOURCE_NAME
    source_url: str = ""


@dataclass
class ConcertDetail:
    """Parsed structure of a single concert page."""
    slug_date: Optional[str] = None
    title: Optional[str] = None
    start_time: Optional[str] = None
    venue_text: Optional[str] = None
    venue_hall: Optional[str] = None
    price: Optional[str] = None
    highlights: Optional[str] = None
    program: Optional[str] = None
    cast_roles: List[str] = None      # e.g. ["杨洋，指挥", "黄俊文，小提琴"]
    buy_url: Optional[str] = None     # the 网上购票 href (may be dead)


# ---------------------------------------------------------------------------
# HTML text helpers (pure, offline, fixture-driven) --------------------------
# ---------------------------------------------------------------------------

def _clean_space(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = re.sub(r"[ \t\r\f\v ]+", " ", value)
    value = re.sub(r"\n\s*\n+", "\n", value)
    return value.strip() or None


def _strip_tags(value: str) -> str:
    return re.sub(r"<[^>]+>", " ", value)


# ---------------------------------------------------------------------------
# Discovery: season-series pages -> concerts ---------------------------------
# ---------------------------------------------------------------------------

# A season grid entry: <a href='../portfolio/concert-2026-09-30/index.html' title='乐季音乐会 2'>
_CONCERT_LINK_RE = re.compile(
    r"href='[^']*portfolio/concert-([0-9-]+)/index\.html'[^>]*title='([^']*)'"
)


def parse_season_page(html: str, season_path: str) -> List[DiscoveredConcert]:
    """Extract every concert in one season-series page as DiscoveredConcert.

    The date and the URL are the same token (the ``YYYY-MM-DD`` in
    ``portfolio/concert-{date}/index.html``), so the slug IS the page's date.
    """
    out: List[DiscoveredConcert] = []
    seen = set()
    for m in _CONCERT_LINK_RE.finditer(html):
        slug_date = m.group(1)
        title = _strip_tags(m.group(2)).strip()
        if (slug_date, title) in seen or not title:
            continue
        seen.add((slug_date, title))
        out.append(
            DiscoveredConcert(
                slug_date=slug_date,
                title=title,
                source_url=f"{BASE_URL}{CONCERT_PATH.format(date=slug_date)}",
            )
        )
    return out


# ---------------------------------------------------------------------------
# Detail parsing --------------------------------------------------------------
# ---------------------------------------------------------------------------

# Cast grid: <h3 class='grid-entry-title ...'><a href='../artist-yang/index.html' title='杨洋，指挥'>…
_CAST_TITLE_RE = re.compile(r"<a href='[^']*artist-[^']*/index\.html'[^>]*title='([^']+)'")


def parse_cast_grid(html: str) -> List[str]:
    """Extract the ordered "Name，Role" cast entries from the header cast grid.

    Order matches the page (conductor first, then featured soloists), which is
    preserved into conductor / soloists below.
    """
    cast: List[str] = []
    seen = set()
    for m in _CAST_TITLE_RE.finditer(html):
        label = _strip_tags(m.group(1)).strip()
        if label and label not in seen:
            seen.add(label)
            cast.append(label)
    return cast


# 时间：2026-09-30 20:00     地点：星海音乐厅 交响乐厅     票价：￥380/280/180/80
_TIME_LI_RE = re.compile(r"时间[：:]\s*([0-9]{4}-[0-9]{2}-[0-9]{2})\s+([0-9]{2}:[0-9]{2})")
_VENUE_LI_RE = re.compile(r"地点[：:]\s*([^<\n]+)")
_PRICE_LI_RE = re.compile(r"票价[：:]\s*([^<\n]+)")

# Buy button: <a href='https://…' class='avia-button …'…><span…>网上购票</span></a>
_BUY_BUTTON_RE = re.compile(
    r"<a[^>]+href='([^']+)'[^>]*class='[^']*avia-button[^']*'[^>]*>.*?网上购票",
    re.S,
)


def _hall_from_venue_text(venue_text: Optional[str]) -> Optional[str]:
    """The hall token is the venue text minus the canonical institution name.

    GSO's 地点 is "星海音乐厅 交响乐厅" (also "… 交响乐演奏大厅" inside the 曲目
    tab). Removing the canonical venue leaves the hall (交响乐厅). If the venue
    text does not carry the canonical venue prefix, we discard it rather than
    guess.
    """
    if not venue_text:
        return None
    text = venue_text.strip()
    if text == CANONICAL_VENUE:
        return None
    if text.startswith(CANONICAL_VENUE):
        return text[len(CANONICAL_VENUE):].strip() or None
    return None


# Buy-link status constants (diagnostic only, never stored on the Event).
BUY_URL_UNAVAILABLE = "BUY_URL_UNAVAILABLE"
BUY_URL_OK = "BUY_URL_OK"
BUY_URL_UNKNOWN = "BUY_URL_UNKNOWN"


def buy_url_status(buy_url: Optional[str]) -> str:
    """Classify the 网上购票 link into a diagnostic status.

    GSO's buy button currently points at a legacy Xinghai PHP endpoint
    (neweventdetail.php) that returns HTTP 404. We record this honestly as
    BUY_URL_UNAVAILABLE rather than pretending the link works; a non-present
    buy link is BUY_URL_UNKNOWN. This is a smoke/report diagnostic, not an
    Event-schema field.
    """
    if not buy_url:
        return BUY_URL_UNKNOWN
    if "neweventdetail.php" in buy_url or "neweventsearchresult.php" in buy_url:
        return BUY_URL_UNAVAILABLE
    return BUY_URL_OK


def parse_detail(html: str, discovered: Optional[DiscoveredConcert] = None) -> ConcertDetail:
    """Parse a single concert page into its structured fields."""
    detail = ConcertDetail(cast_roles=[])
    if discovered:
        detail.slug_date = discovered.slug_date or None
        detail.title = discovered.title or None

    m = _TIME_LI_RE.search(html)
    if m:
        detail.start_time = m.group(2)
    if detail.slug_date is None and m:
        detail.slug_date = m.group(1)

    m = _VENUE_LI_RE.search(html)
    if m:
        detail.venue_text = _clean_space(m.group(1))
        detail.venue_hall = _hall_from_venue_text(detail.venue_text)

    m = _PRICE_LI_RE.search(html)
    if m:
        detail.price = _clean_space(m.group(1))

    m = _BUY_BUTTON_RE.search(html)
    if m:
        detail.buy_url = m.group(1).strip()

    detail.cast_roles = parse_cast_grid(html)

    # 看点 (highlights) prose + 曲目 (programme) tab.
    detail.highlights = _iconbox_text(html, "看点")
    detail.program = _program_tab_text(html)
    return detail


def _iconbox_text(html: str, title: str) -> Optional[str]:
    """Readable text of an iconbox content block whose h3 title equals `title`.

    An iconbox is ``<h3 class='iconbox_content_title'>题目</h3>`` immediately
    followed by ``<div class='iconbox_content_container'>…paragraphs…</div>``.
    We find the h3 whose label matches and take the paragraphs of the container
    that follows it; anything up to the next `<article` (next iconbox) is kept.
    """
    label_re = re.compile(r"<h3[^>]*class='[^']*iconbox_content_title[^']*'[^>]*>\s*([^<]+?)\s*</h3>")
    for m in label_re.finditer(html):
        if _strip_tags(m.group(1)).strip() != title:
            continue
        tail = html[m.end():]
        container = re.split(r"class=['\"]iconbox_content_container['\"]", tail, maxsplit=1)
        if len(container) < 2:
            return None
        block = container[1].split('<article', 1)[0]  # stop at the next iconbox
        paras = re.findall(r"<p[^>]*>(.*?)</p>", block, re.S)
        if not paras:
            return None
        text = "\n".join(_clean_space(_strip_tags(p)) or "" for p in paras)
        text = re.sub(r"\n{2,}", "\n", text.strip())
        return text or None
    return None


def _program_tab_text(html: str) -> Optional[str]:
    """Readable text of the 曲目 (programme) tab: the work list + cast block.

    The programme tab is the richest machine source on the page: it lists every
    work (composer + title) and closes with a 指挥：X / instrument：Y block. Its
    readable text becomes Event.program so the shared classifier and the dedup
    corroboration path can see the actual repertoire.
    """
    # The 曲目 tab header opens the tab_content that holds the programme.
    idx = html.find(">曲目<")
    if idx < 0:
        return None
    tab = html[idx:idx + 6000]
    # Only the first tab_content after the 曲目 header (until 导赏 or a closing tab).
    paras = re.findall(r"<p[^>]*>(.*?)</p>", tab, re.S)
    lines = []
    for p in paras:
        text = _clean_space(_strip_tags(p))
        if text:
            lines.append(text)
    if not lines:
        return None
    text = "\n".join(lines)
    # Cut at a trailing 导赏 marker if one leaked in.
    cut = text.find("导赏")
    if cut >= 0:
        text = text[:cut].strip()
    return text or None


# ---------------------------------------------------------------------------
# Cast -> conductor / soloists ------------------------------------------------
# ---------------------------------------------------------------------------

# Conductor = the cast entry whose role says 指挥. Everything else in the cast
# grid is a featured soloist (in both observed real cases the non-指挥 cast
# members — 双簧管/单簧管/大管/圆号 or 小提琴 — are the concert's featured soloists,
# not the resident ensemble).
_CONDUCTOR_ROLE = "指挥"
_SOLOIST_ROLE_EXCLUDE = {_CONDUCTOR_ROLE}


def _split_cast_labels(cast_roles: List[str]) -> Dict[str, List[str]]:
    """Map the ordered cast labels into conductor / soloists name lists.

    Each label is "Name，Role". The role token is the text after the comma.
    Conductor is the 指挥 entry; every other cast member is a soloist (their
    instrument role is not re-classified here — GSO only lists featured artists
    in this grid). Names are returned in page order.
    """
    conductor: List[str] = []
    soloists: List[str] = []
    for label in cast_roles or []:
        name, _, role = label.rpartition("，")
        if not role:
            role = label.rpartition(",")[2]
        role = role.strip()
        name = name.strip()
        if not name:
            continue
        if role == _CONDUCTOR_ROLE:
            conductor.append(name)
        elif role in _SOLOIST_ROLE_EXCLUDE:
            continue
        else:
            soloists.append(name)
    # Order-preserving dedupe (bios can repeat a name across cast blocks).
    seen = set()
    conductor = [n for n in conductor if not (n in seen or seen.add(n))]
    seen = set()
    soloists = [n for n in soloists if not (n in seen or seen.add(n))]
    return {"conductor": conductor, "soloists": soloists}


# ---------------------------------------------------------------------------
# build_event pipeline (normalize/classify/validate/dedup all untouched) -----
# ---------------------------------------------------------------------------

def _is_past(event_date: Optional[str], today: date) -> bool:
    if not event_date:
        return False
    try:
        return datetime.strptime(event_date, "%Y-%m-%d").date() < today
    except ValueError:
        return False


def build_event_from_detail(
    detail: ConcertDetail,
    today: Optional[date] = None,
) -> Optional[Event]:
    """Turn one parsed concert detail into one Event (one page = one Event).

    Goes through the UNCHANGED build_event -> normalize -> classify -> validate
    path (so city/venue/date normalize and classify participate), then pins the
    canonical venue identity at the Adapter layer (星海音乐厅 never passes through
    split_venue's 星海/音乐厅 chop), enriches cast, re-derives the fingerprint and
    re-validates. ticket_status stays UNKNOWN (GSO exposes no status token) and
    price is preserved as the real 票价 while the dead buy URL is recorded as a
    BUY_URL_UNAVAILABLE flag below, never a fabricated ticket URL.
    """
    if not detail.slug_date:
        return None
    cutoff = today or date.today()
    if _is_past(detail.slug_date, cutoff):
        return None

    cast = _split_cast_labels(detail.cast_roles)
    program_text = detail.program or detail.highlights or None

    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=f"{BASE_URL}{CONCERT_PATH.format(date=detail.slug_date)}",
        raw_title=detail.title or f"广州交响乐团音乐会 {detail.slug_date}",
        raw_date_text=f"{detail.slug_date} {detail.start_time or ''}".strip(),
        raw_venue_text=CANONICAL_VENUE,
        raw_performer_text=ENSEMBLE,
        raw_program_text=program_text or "",
        raw_price_text=detail.price,
        raw_ticket_status=None,   # GSO exposes no ticket-status token
        raw_page_content="",
    )
    event = build_event(candidate, city=CITY)

    # --- Adapter-layer venue identity (never via split_venue) ---
    event.venue = CANONICAL_VENUE
    event.venue_hall = detail.venue_hall

    # --- Cast enrichment (from the page's explicit cast grid) ---
    event.performers = ENSEMBLE
    event.conductor = "；".join(cast["conductor"]) or None
    event.soloists = "；".join(cast["soloists"]) or None

    # --- programme field is deliberately NOT stored (see module note below) ---
    # classify/music_scope was already computed from `program_text` inside
    # build_event above, so CLASSICAL is preserved. The stored `program` field
    # is left None: the frozen dedup engine's `_aux_conflicts(program)` treats
    # two differently-phrased-but-same-event programme texts (GSO 曲目 vs
    # Xinghai's programInfo, SequenceMatcher < 0.4) as a *conflict*, which would
    # block the performers-corroborated cross-source merge (both sides carry
    # performers=广州交响乐团, sim 1.0). Omission is the only adapter-side way to
    # let that corroboration fire. This is a documented consequence of the
    # frozen engine, not a fabricated/faked field. (User-confirmed decision.)
    event.program = None

    # Re-derive the fingerprint on the FINAL fields so identity and data_status
    # reflect what we actually stored (same pattern as Shanghai Concert Hall).
    event.event_id = make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
        source=event.source or "", source_url=event.source_url or "",
    )

    # Honest status: GSO never says whether tickets are saleable, and its 网上购票
    # button points at a Xinghai PHP endpoint that currently 404s. We never
    # invent a ticket status or a working ticket URL: ticket_status stays
    # UNKNOWN and source_url stays the GSO concert pagehenden. The dead buy link
    # is surfaced separately (see buy_url_status) and in the smoke report, not
    # as a fabricated field on the Event.
    event.ticket_status = TicketStatus.UNKNOWN

    validate(event)
    apply_lifecycle(event, discovery_title=event.event_name)
    return event


def build_events_from_detail(html: str, discovered: Optional[DiscoveredConcert] = None,
                             today: Optional[date] = None) -> List[Event]:
    """Parse a concert page and build the (at most one) Event it represents."""
    detail = parse_detail(html, discovered)
    event = build_event_from_detail(detail, today)
    return [event] if event else []


# ---------------------------------------------------------------------------
# Discovery -> build (offline-controllable, injectable fetch for tests) ------
# ---------------------------------------------------------------------------

def discover(fetch=None, today: Optional[date] = None) -> List[DiscoveredConcert]:
    """Enumerate the current season's concerts from the four series pages.

    `fetch(url) -> html` is injectable (defaults to live fetch_season); the
    only concerts kept are those for upcoming (>= today) dates — a discovery
    layer surfaces what is still to come, and past concerts in the season grid
    (e.g. the already-played opening night) are filtered out.
    """
    fetch = fetch or fetch_season
    cutoff = today or date.today()
    concerts: List[DiscoveredConcert] = []
    seen = set()
    for path in SEASON_PATHS.values():
        html = fetch(f"{BASE_URL}{path}")
        for c in parse_season_page(html, path):
            if _is_past(c.slug_date, cutoff):
                continue
            key = (c.slug_date, c.title)
            if key in seen:
                continue
            seen.add(key)
            concerts.append(c)
    concerts.sort(key=lambda c: c.slug_date)
    return concerts


def crawl_season(fetch_season_html=None, fetch_detail_html=None,
                 today: Optional[date] = None) -> List[Event]:
    """Discover the current season's concerts and build one Event per page.

    `fetch_season_html` fetches a season-series page (defaults to fetch_season);
    `fetch_detail_html` fetches a single concert page (defaults to fetch_concert).
    Both are injectable for offline tests.
    """
    season_fetch = fetch_season_html or fetch_season
    detail_fetch = fetch_detail_html or fetch_concert
    concerts = discover(fetch=season_fetch, today=today)
    events: List[Event] = []
    for c in concerts:
        html = detail_fetch(c.source_url)
        events.extend(build_events_from_detail(html, c, today))
    return events


# ---------------------------------------------------------------------------
# Live fetch (smoke / manual validation only — never used by default pytest) -
# ---------------------------------------------------------------------------

def _http_get(url: str, timeout: int = 25) -> str:
    request = Request(url, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise GSOError(f"HTTP status {response.status} for {url}")
            return response.read().decode("utf-8", errors="replace")
    except GSOError:
        raise
    except Exception as exc:
        raise GSOError(f"request failed for {url}: {exc}") from exc


def fetch_season(path: str, timeout: int = 25) -> str:
    """Fetch a season-series page relative URL; absolute URLs are passed through."""
    if path.startswith("http"):
        return _http_get(path, timeout)
    return _http_get(f"{BASE_URL}{path}", timeout)


def fetch_concert(url: str, timeout: int = 25) -> str:
    return _http_get(url, timeout)
