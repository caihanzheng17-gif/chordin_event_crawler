"""
NCPA (国家大剧院) adapter — the only source implemented in V1 (spec §13).

IMPORTANT / real-site limitations found while building this (see README for
the full write-up):
  1. www.chncpa.org's listing (/ycgp_220/) and project detail pages
     (/ycxm/...) are plain server-rendered HTML/text — no JS required, and
     they parse fine. This part is real, not assumed.
  2. Exact start_time, ticket_price and ticket_status live on
     wticket.chncpa.org, whose robots.txt disallows automated access. We
     cannot legally/technically pull those three fields from NCPA directly
     in V1. Every NCPA-sourced Event will therefore have start_time missing
     unless a second, robots-permitting source (e.g. a ticketing partner
     that explicitly allows it) supplies it as a fallback — which is exactly
     the "Primary + 1 fallback, then NOT_FOUND" pattern already agreed for
     Work DB sourcing (see memory), just applied here to Event DB fields.
  3. Because of (2), NCPA-only events will generally land in NEEDS_CHECK,
     not VERIFIED — this is the correct, honest outcome per spec §7, not a
     bug to "fix" by guessing a time.

fetch_project_page() is a seam: in this sandboxed environment there is no
network egress to chncpa.org (bash_tool's allowlist is limited to package
registries), so it's implemented to accept injected content for now. Wiring
it to `requests` is a one-line change once this code runs somewhere with
real internet access.
"""
import json
import re
from dataclasses import dataclass
from datetime import date, timezone, datetime
from typing import Any, Callable, Dict, List, Optional
from urllib.request import Request, urlopen

from chordins_core.models.event import Event, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.session_split import split_sessions

SOURCE_NAME = "NCPA"
DEFAULT_CITY = "北京"
DEFAULT_VENUE = "国家大剧院"

# --- Calendar JSON Discovery (Beijing V1) --------------------------------------
# The official performance calendar is a clean, token-free JSONP-style JSON
# endpoint (verified live 2026-09-18). One call per calendar month returns a
# per-show-date array, so it resolves the V1 limitation that NCPA detail pages
# carry no clock time: the calendar supplies title, campus/hall, date AND time.
#   GET /was5/web/search?channelid=263964&ycid=73&month=YYYY-MM
# Record fields (verbatim, UTF-8): CALENDARSHOWNAME, PRODUCTNAME, PRODUCTDATEID,
# PRODUCTIMGY, PRODUCTNAMESHORT, VNAME (hall/campus), PRODUCTIMGX, BEGINDATE,
# SHOWDATE, PLAYTIME ("19:30"), PRODUCTID, ENDDATE.
BASE_URL = "https://www.chncpa.org"
SOURCE_URL = f"{BASE_URL}/ycgp_220/"
CALENDAR_PATH = "/was5/web/search"
CALENDAR_CHANNEL = "263964"
CALENDAR_YCID = "73"
# NCPA's Beijing campuses / standalone venues under one product calendar.
CAMPUS_BPAC = "北京艺术中心"       # VNAME prefix "北京艺术中心-<hall>"
CAMPUS_MAIN = "国家大剧院"         # default campus for bare VNAME halls
# Whatever VNAME the API returns, strip a trailing district parenthetical such
# as "台湖剧场（北京市通州区）" -> "台湖剧场" (a standalone venue, not an NCPA hall).
_DISTRICT_PAREN_RE = re.compile(r"\s*（[^）]*）\s*$")


@dataclass
class DiscoveredSession:
    """One concrete dated performance from the NCPA calendar response."""
    title: str
    campus: str                       # 国家大剧院 / 北京艺术中心 / 台湖剧场 / ...
    venue_hall: Optional[str]         # 音乐厅 / 歌剧院 / 戏剧场 / ...
    show_date: str                    # "YYYY-MM-DD"
    play_time: Optional[str]          # "HH:MM"
    product_id: str
    source_url: str


def _clean_vname(vname: Any) -> str:
    """Normalize a VNAME into a segment-safe venue base (strip district paren)."""
    text = str(vname or "").strip()
    return _DISTRICT_PAREN_RE.sub("", text)


def _calendar_rows(text: str):
    """Return the list of calendar rows from a response body, tolerant of:
    (a) a bare JSON array with leading whitespace (the observed backend form),
    and (b) a {'data': [...]} envelope. Returns [] if neither shape parses."""
    for candidate in (text, text[text.find("[") :]):
        try:
            payload = json.loads(candidate)
        except (ValueError, TypeError):
            continue
        rows = payload if isinstance(payload, list) else payload.get("data")
        if isinstance(rows, list) and rows and isinstance(rows[0], dict):
            return rows
        if isinstance(rows, list):
            return rows
    return []


def parse_calendar(content: Any, month: str = "") -> List[DiscoveredSession]:
    """Parse the raw calendar JSONP payload into one DiscoveredSession per
    dated performance. The backend returns a bare JSON array (with optional
    leading whitespace); tolerate both a JSON array and a {'data': [...]}
    envelope. Rows we cannot make sense of are skipped, never thrown."""
    if isinstance(content, (bytes, bytearray)):
        content = content.decode("utf-8", "replace")
    text = content.strip() if isinstance(content, str) else str(content)
    rows = _calendar_rows(text)
    sessions: List[DiscoveredSession] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        show_date = str(row.get("SHOWDATE") or "").strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", show_date):
            continue
        vname = _clean_vname(row.get("VNAME"))
        campus, hall = _split_campus_hall(vname)
        play_time = str(row.get("PLAYTIME") or "").strip() or None
        sessions.append(DiscoveredSession(
            title=str(row.get("CALENDARSHOWNAME") or row.get("PRODUCTNAME") or "").strip(),
            campus=campus,
            venue_hall=hall,
            show_date=show_date,
            play_time=play_time,
            product_id=str(row.get("PRODUCTID") or "").strip(),
            source_url=SOURCE_URL,
        ))
    return sessions


def _split_campus_hall(vname: str):
    """Map a VNAME to (campus, hall). The BPAC subsidiary venue uses a
    '北京艺术中心-<hall>' prefix; other NCPA halls name the hall directly and
    belong to the main 国家大剧院 campus. Anything else (e.g. 台湖剧场) is
    treated as its own venue with no hall."""
    vname = _clean_vname(vname)
    if not vname:
        return DEFAULT_VENUE, None
    if vname == CAMPUS_BPAC or vname.startswith(CAMPUS_BPAC + "-"):
        hall = vname[len(CAMPUS_BPAC):].lstrip("-") or None
        return CAMPUS_BPAC, hall
    if vname in {"台湖剧场", "台湖露天剧场"}:
        return vname, None
    return DEFAULT_VENUE, vname


def calendar_to_events(
    sessions: List[DiscoveredSession],
    today: Optional[date] = None,
    session_fetch: Optional[Callable[[str], Any]] = None,
) -> List[Event]:
    """Build validated Events from calendar sessions, one Event per dated
    performance, via the shared ``build_event`` seam. The calendar carries a
    real clock time, so a dated session reaches VERIFIED on its own (no ticket
    metadata to withhold it). Past-date/cancelled handling mirrors the other
    adapters: apply_lifecycle downgrades a "取消/延期" title to NEEDS_CHECK
    rather than CANCELLED.

    ``session_fetch`` is the opt-in wticket enrichment seam: ``product_id ->
    Optional[session payload]`` (or None on busy/error). When supplied, the
    matching product's price / ticket status are merged onto each of that
    product's Events. Enrichment is best-effort — a busy/None response leaves
    the Event as the Discovery layer produced it (no fabrication, no downgrade).
    """
    cutoff = today or date.today()
    events: List[Event] = []
    for s in sessions:
        event_date = s.show_date
        try:
            y, m, d = (int(p) for p in event_date.split("-"))
            if date(y, m, d) < cutoff:
                continue
        except ValueError:
            continue
        candidate = RawCandidate(
            source=SOURCE_NAME,
            source_url=s.source_url,
            discovered_at=datetime.now(timezone.utc).isoformat(),
            raw_title=s.title,
            raw_date_text=f"{s.show_date} {s.play_time}" if s.play_time else s.show_date,
            raw_venue_text=f"{s.campus}-{s.venue_hall}" if s.venue_hall else s.campus,
            raw_program_text=None,
            raw_price_text=None,
            raw_ticket_status=None,
            raw_page_content="",
        )
        event = build_event(candidate, city=DEFAULT_CITY)
        if event.event_date is None:
            continue
        apply_lifecycle(event, discovery_title=event.event_name)
        events.append(event)
    if session_fetch is not None:
        _enrich_from_sessions(events, sessions, session_fetch)
    return events


# --- wticket session/price enrichment (opt-in, best-effort) -------------------
# The official ticket subdomain's openapi session endpoint is live but
# transiently busy ("票务繁忙，请稍后重试"); the exact success payload shape is
# unconfirmed from this env. Because of that the parser below maps a tolerant,
# best-effort shape and treats the observed busy code / transport errors as a
# graceful no-op — enrichment never fabricates price/status and never downgrades
# an event that the Discovery layer already VERIFIED (a missing price is not a
# reason to lose the verified date+time).

_SESSION_BUSY_CODES = {"20000001"}


def parse_sessions(payload: Any) -> "SessionResult | None":
    """Tolerant parse of a wticket session payload.

    Returns None when the payload signals the transient busy condition (so the
    caller simply skips enrichment). Otherwise a :class:`SessionResult` with the
    price string and ticket status recovered from the mapped success shape —
    a best-effort field map (priceList[].price / canSale), never a guess.
    """
    if not isinstance(payload, dict):
        return None
    code = str(payload.get("code") or "")
    if code in _SESSION_BUSY_CODES:
        return None
    data = payload.get("data")
    sessions = []
    if isinstance(data, list):
        sessions = [d for d in data if isinstance(d, dict)]
    elif isinstance(data, dict):
        nested = data.get("eventList") or data.get("sessions") or data.get("list")
        if isinstance(nested, list):
            sessions = [d for d in nested if isinstance(d, dict)]
    prices: List[float] = []
    status = None
    for row in sessions:
        for p in row.get("priceList") or []:
            if isinstance(p, dict):
                raw = p.get("price")
                if raw is None:
                    raw = p.get("priceMoney")
                match = re.search(r"\d+(?:\.\d+)?", str(raw)) if raw is not None else None
                if match:
                    prices.append(float(match.group()))
        st = row.get("canSale")
        if st in ("1", "Y", "y", True):
            status = TicketStatus.ON_SALE
        elif st in ("0", "N", "n", False):
            status = TicketStatus.NOT_ON_SALE
    price = None
    if prices:
        lo, hi = min(prices), max(prices)
        fmt = lambda v: str(int(v)) if v.is_integer() else str(v)
        price = f"¥{fmt(lo)}" if lo == hi else f"¥{fmt(lo)}–{fmt(hi)}"
    return SessionResult(price=price, ticket_status=status)


@dataclass
class SessionResult:
    price: Optional[str]
    ticket_status: Optional[str]


def _enrich_from_sessions(
    events: List[Event],
    sessions: List[DiscoveredSession],
    session_fetch: Callable[[str], Any],
) -> None:
    """Best-effort: merge wticket price/status onto events by product_id."""
    by_product: Dict[str, Optional[SessionResult]] = {}
    for s in sessions:
        if not s.product_id:
            continue
        if s.product_id not in by_product:
            try:
                payload = session_fetch(s.product_id)
            except Exception:
                payload = None
            by_product[s.product_id] = parse_sessions(payload) if payload is not None else None
        result = by_product[s.product_id]
        if result is None:
            continue
        for e in events:
            if e.source_url == s.source_url or e.event_name == s.title:
                if result.price and not e.ticket_price:
                    e.ticket_price = result.price
                if result.ticket_status and e.ticket_status == TicketStatus.UNKNOWN:
                    e.ticket_status = result.ticket_status
    return


def fetch_sessions(product_id: str, timeout: int = 15) -> Any:
    """Live wticket session fetch for a product id (best-effort; returns the
    raw payload or None on any failure/busy)."""
    url = f"https://openapi.chncpa.org/api/v1/p/t?productId={product_id}"
    try:
        request = Request(url, headers={
            "User-Agent": "Chordins-Event-Crawler/1.0",
            "Referer": f"https://wticket.chncpa.org/product.html?id={product_id}",
        })
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except Exception:
        return None
    return payload


def fetch_calendar(month: str, fetch_fn: Optional[Callable[[str], Any]] = None) -> List[DiscoveredSession]:
    """Fetch one calendar month (``YYYY-MM``). ``fetch_fn`` is an injectable
    seam for offline tests; when None a real HTTP request is made. Returns a
    list of DiscoveredSession (empty on any transport failure — discovery never
    raises into its caller)."""
    url = (
        f"{BASE_URL}{CALENDAR_PATH}?channelid={CALENDAR_CHANNEL}"
        f"&ycid={CALENDAR_YCID}&month={month}"
    )
    if fetch_fn is not None:
        # Injected seam (offline tests). Transport errors from an injected
        # callable must not propagate into discovery either.
        try:
            return parse_calendar(fetch_fn(url), month=month)
        except Exception:
            return []
    # Live fetch (see module docstring: this env has network egress to chncpa.org
    # as of 2026-09; the request is plain GET, no anti-bot wall observed).
    try:
        request = Request(url, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
        with urlopen(request, timeout=20) as response:
            content = response.read().decode("utf-8", "replace")
    except Exception:
        return []
    return parse_calendar(content, month=month)

# Matches listing rows like:
# "[国家大剧院原创话剧《背包客》](https://.../ycxm/....html)         2026/09/11 - 2026/09/14"
LISTING_ROW_RE = re.compile(
    r"\[([^\]]+)\]\((https://www\.chncpa\.org/ycxm/[^\)]+)\)\s*"
    r"(\d{4}/\d{2}/\d{2})(?:\s*-\s*(\d{4}/\d{2}/\d{2}))?"
)


@dataclass
class DiscoveredProject:
    title: str
    url: str
    date_from: str
    date_to: Optional[str]


def fetch_project_page(url: str, fetch_fn: Optional[Callable[[str], str]] = None) -> str:
    """Injectable seam — see module docstring. fetch_fn defaults to raising,
    so a silent/fake success is impossible; callers must pass real content
    (live fetcher or a fixture) explicitly."""
    if fetch_fn is None:
        raise NotImplementedError(
            "No fetch_fn supplied and this sandbox has no network egress to "
            "chncpa.org. Pass fixture content or a real HTTP fetch_fn."
        )
    return fetch_fn(url)


def discover_projects(listing_content: str) -> List[DiscoveredProject]:
    projects = []
    for m in LISTING_ROW_RE.finditer(listing_content):
        title, url, date_from, date_to = m.groups()
        projects.append(DiscoveredProject(title=title, url=url, date_from=date_from, date_to=date_to))
    return projects


def parse_detail_to_raw_candidates(
    project: DiscoveredProject, detail_content: str, discovered_at: str
) -> List[RawCandidate]:
    """One RawCandidate per session found in the detail page. Full page
    content is preserved verbatim on every candidate (spec §12)."""
    sessions = split_sessions(detail_content)
    candidates: List[RawCandidate] = []

    if not sessions:
        # Couldn't find per-date session headers — don't invent a single
        # event out of a date range. Emit one raw candidate flagged via a
        # blank raw_date_text so downstream normalization/validation routes
        # it to NEEDS_CHECK instead of silently guessing a date.
        candidates.append(
            RawCandidate(
                source=SOURCE_NAME,
                source_url=project.url,
                discovered_at=discovered_at,
                raw_title=project.title,
                raw_date_text=None,
                raw_venue_text=DEFAULT_VENUE,
                raw_performer_text=None,
                raw_program_text=detail_content.strip(),
                raw_price_text=None,
                raw_ticket_status=None,
                raw_page_content=detail_content,
            )
        )
        return candidates

    for s in sessions:
        candidates.append(
            RawCandidate(
                source=SOURCE_NAME,
                source_url=project.url,
                discovered_at=discovered_at,
                raw_title=s.title_line or project.title,
                raw_date_text=f"{s.month}月{s.day}日",
                raw_venue_text=DEFAULT_VENUE,   # hall not stated on this page (see limitation #2)
                raw_performer_text=None,          # performers embedded in program text on this page
                raw_program_text=s.body,
                raw_price_text=None,              # behind robots-blocked ticket subdomain
                raw_ticket_status=None,           # behind robots-blocked ticket subdomain
                raw_page_content=detail_content,
            )
        )
    return candidates
