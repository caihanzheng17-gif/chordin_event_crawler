"""凯迪拉克·上海音乐厅 (Cadillac · Shanghai Concert Hall) official adapter.

The official frontend is a public Vue SPA at www.shanghaiconcerthall.com.cn that
talks to a token-free JSON API. API shape is API-verified against the live site:

    GET /api/project/{id}/detail
        -> { code: 20000, data: {
               project: { id, projectName, projectEnName, venueId, venueName,
                          status, canSales, projectMinPrice, projectMaxPrice,
                          detail (HTML prose), organisers, ... },
               eventDTOS: [ { startTime, endTime, name, eventSaleState,
                              eventId, eventPrices: [{price, priceName, ...}], ... } ]
           } }
        -> a non-20000 code (e.g. 50000 "系统异常") with no `data` for ids with no
           renderable project yet.

Discovery strategy — id-walk (verified clean & gapless on the live site): the
`id` space is contiguous and the detail endpoint resolves every current id. A
walker probes a contiguous range and keeps the ids that yield at least one
concrete dated session. This mirrors the already-verified Batches 6-B/6-C-Q
finding that the project id space enumerates the full catalogue.

Granularity / session handling:
    Each `eventDTOS[]` entry is ONE concrete dated performance (startTime epoch
    ms in Asia/Shanghai -> date + time). The API therefore returns independent
    sessions directly, so the adapter emits one RawCandidate (-> one Event) per
    eventDTO and deliberately does NOT re-run the text-based session_split; the
    shared pipeline's build_event/validate/dedup handle the rest.

Canonical venue: 上海音乐厅 (the Batch 2A/2B normalized name). The API's
`venueName` is actually the HALL (大厅 / 南厅 / 音乐立方-B2), which maps to
Event.venue_hall — it is never concatenated into `venue`.

Honesty on music metadata: the API exposes only free-running prose in
`project.detail`. There is NO structured performers / conductor / soloists
field. Per the "don't guess" rule those stay None; the readable prose is
surfaced as `program` (the organic program/repertoire description) so the shared
classifier and `is_info_rich` can use what the source actually provides.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import re
from html.parser import HTMLParser
from typing import Any, Dict, Iterable, List, Optional
from urllib.request import Request, urlopen
try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover - very old Python without zoneinfo
    ZoneInfo = None

from chordins_core.models.event import Event, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.validate import validate

SOURCE_NAME = "上海音乐厅"
BASE_URL = "https://www.shanghaiconcerthall.com.cn"
DETAIL_PATH = "/api/project/{id}/detail"
DETAIL_WEB_PATH = "/showDetails?id={id}"   # the official detail route (verified)
# The API's startTime is the event's wall-clock in Asia/Shanghai. Convert the
# epoch-ms against this fixed tz (never the host machine's local timezone).
# China Standard Time is UTC+8 with NO DST since 1991, so a tz-agnostic fixed
# +08:00 offset is exactly equivalent for all real data — that fallback keeps
# this dependency-free on platforms without a system tz database (e.g. some
# Windows builds), which would otherwise need the third-party `tzdata` package.
try:
    CN_TZ = ZoneInfo("Asia/Shanghai") if ZoneInfo is not None else None
    if CN_TZ is None:
        raise ValueError("zoneinfo unavailable")
except Exception:  # no system tz database -> fixed +08:00 (== Asia/Shanghai)
    CN_TZ = timezone(timedelta(hours=8))
# Canonical normalized venue name (Batch 2A Shanghai normalization). Every
# project this API lists is performed at the Shanghai Concert Hall; the API's
# own `venueName` (大厅 / 南厅 / 音乐立方-B2) is the HALL and only maps to
# venue_hall.
CANONICAL_VENUE = "上海音乐厅"
DEFAULT_CITY = "上海"
# eventSaleState: only the value observed on the live site is pinned.
#   2 -> currently on sale. Other int values are UNKNOWN rather than guessed.
_EVENT_SALE_STATE_ON_SALE = 2
# id-walk consecutive-empty stop threshold: stop advancing after this many
# consecutive ids yield no parseable project/session.
ID_WALK_EMPTY_LIMIT = 10


class MusicHallError(RuntimeError):
    """Raised for transport, HTTP, or non-recoverable API business errors."""


@dataclass
class DiscoveredProject:
    """One detail payload's project envelope + its concrete sessions."""
    project_id: str
    title: str
    venue_hall: Optional[str] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    can_sales: Optional[Any] = None
    detail_html: Optional[str] = None


@dataclass
class Session:
    """One concrete dated performance from eventDTOS."""
    start_time_ms: int
    event_id: Optional[str] = None
    sale_state: Optional[Any] = None
    prices: List[float] = field(default_factory=list)


def _ok(payload: Dict[str, Any]) -> bool:
    """True when the response carries a parseable `data.project`."""
    return payload.get("code") == 20000 and isinstance(payload.get("data"), dict)


def _epoch_to_cn_dt(epoch_ms: Any) -> Optional[tuple]:
    """Convert an event startTime epoch-ms into (date ISO, HH:MM) in
    Asia/Shanghai. The API stores the event's wall-clock in Shanghai time, so we
    convert against the fixed CN_TZ and never the host machine's local timezone.
    Returns None if unparseable/absent."""
    if epoch_ms is None:
        return None
    try:
        ms = int(epoch_ms)
    except (TypeError, ValueError):
        return None
    try:
        dt = datetime.fromtimestamp(ms / 1000, CN_TZ)
    except (ValueError, OverflowError, OSError):
        return None
    return dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M")


def _clean_html_blocks(value: Any) -> Optional[str]:
    """Readable text of the detail HTML: paragraphs separated by newlines. This
    is the project's organic program/repertoire prose (the only music metadata
    the API exposes)."""
    if value is None:
        return None
    parser = _ReadableHTML()
    parser.feed(str(value))
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(parser.parts))
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    return text or None


class _ReadableHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: List[str] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag.lower() in {"br", "p", "div", "li", "tr", "section"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"p", "div", "li", "tr", "section"}:
            self.parts.append("\n")


def parse_sessions(payload: Dict[str, Any]) -> List[Session]:
    """Extract one Session per eventDTOS entry. Invalid rows are skipped."""
    if not _ok(payload):
        return []
    sessions: List[Session] = []
    for row in payload.get("data", {}).get("eventDTOS") or []:
        if not isinstance(row, dict):
            continue
        start = row.get("startTime")
        if start is None:
            continue
        try:
            int(start)
        except (TypeError, ValueError):
            continue
        prices: List[float] = []
        for p in row.get("eventPrices") or []:
            if isinstance(p, dict) and p.get("price") is not None:
                try:
                    prices.append(float(p["price"]))
                except (TypeError, ValueError):
                    continue
        sessions.append(
            Session(
                start_time_ms=int(start),
                event_id=str(row.get("eventId")) if row.get("eventId") is not None else None,
                sale_state=row.get("eventSaleState"),
                prices=prices or None,
            )
        )
    return sessions


def parse_project(payload: Dict[str, Any]) -> Optional[DiscoveredProject]:
    if not _ok(payload):
        return None
    raw = payload.get("data", {}).get("project") or {}
    return DiscoveredProject(
        project_id=str(raw.get("id") or ""),
        title=str(raw.get("projectName") or "").strip(),
        venue_hall=raw.get("venueName") or raw.get("venueCname"),
        min_price=raw.get("projectMinPrice"),
        max_price=raw.get("projectMaxPrice"),
        can_sales=raw.get("canSales"),
        detail_html=raw.get("detail"),
    )


def _format_price_range(prices: Optional[Iterable[float]]) -> Optional[str]:
    if not prices:
        return None
    values = [float(p) for p in prices if p is not None]
    if not values:
        return None
    lo, hi = min(values), max(values)

    def fmt(value: float) -> str:
        return str(int(value)) if value.is_integer() else str(value)

    return f"¥{fmt(lo)}" if lo == hi else f"¥{fmt(lo)}-{fmt(hi)}"


def map_ticket_status(session: Optional[Session], project: Optional[DiscoveredProject]) -> str:
    """Map only explicit signals. Only eventSaleState==2 (verified on the live
    site) means ON_SALE; `canSales==0` (a project not yet saleable) is
    NOT_ON_SALE. Everything else stays UNKNOWN rather than guessing."""

    # session-level signal takes precedence
    if session is not None and session.sale_state is not None:
        if str(session.sale_state) == str(_EVENT_SALE_STATE_ON_SALE):
            return TicketStatus.ON_SALE
        return TicketStatus.UNKNOWN
    if project is not None and project.can_sales is not None:
        if str(project.can_sales) in {"0", "false", "False"}:
            return TicketStatus.NOT_ON_SALE
    return TicketStatus.UNKNOWN


def build_events(detail_payload: Dict[str, Any]) -> List[Event]:
    """Turn a detail response into one Event per concrete session.

    Each eventDTOS entry is an independent dated performance, so we emit one
    Event directly (no re-implementation of session_split). Source-side
    session ids stay internal-only: the shared make_event_id fingerprint is
    used unchanged (Batch 2B identity rules).
    """
    project = parse_project(detail_payload)
    if project is None:
        return []
    sessions = parse_sessions(detail_payload)
    if not sessions:
        return []

    source_url = project_url(project.project_id)
    program = _clean_html_blocks(project.detail_html)

    events: List[Event] = []
    for session in sessions:
        parsed = _epoch_to_cn_dt(session.start_time_ms)
        if parsed is None:
            continue
        raw_date, start_time = parsed
        # per-session eventPrices win; fall back to project-level min/max
        price = _format_price_range(session.prices) or _format_price_range(
            [project.min_price, project.max_price]
        )

        candidate = RawCandidate(
            source=SOURCE_NAME,
            source_url=source_url,
            raw_title=project.title,
            raw_date_text=f"{raw_date} {start_time}",
            raw_venue_text=CANONICAL_VENUE,
            raw_performer_text=None,          # API has no structured cast field
            raw_program_text=program,
            raw_price_text=price,
            raw_ticket_status=None,           # derived from eventSaleState below
            raw_page_content="",
        )
        event = build_event(candidate, city=DEFAULT_CITY)
        # Structured overrides: the API's venueName is the HALL, and the venue is
        # a fixed canonical. Re-derive the fingerprint + re-validate so identity
        # and data_status reflect the FINAL fields (same pattern as SHOAC/anticket).
        event.venue = CANONICAL_VENUE
        event.venue_hall = project.venue_hall
        event.ticket_status = map_ticket_status(session, project)
        event.event_id = make_event_id(
            event.city or "", event.event_date or "", event.start_time or "",
            event.venue or "", event.event_name or "",
            source=event.source or "", source_url=event.source_url or "",
        )
        validate(event)
        events.append(event)
    return events


def detail_payload_to_candidates(detail_payload: Dict[str, Any]) -> List[RawCandidate]:
    """Discovery-layer entry: detail JSON -> RawCandidate per future session.

    Exposes the same granularity as build_events but as RawCandidate so callers
    who only want candidates (matching the other adapters' discovery seams) get
    the unvalidated shape. Includes only sessions whose date is not clearly in
    the past (id-walk covers the whole id space, so stale ids would otherwise
    leak here).
    """
    from datetime import date as _date
    today = _date.today()
    project = parse_project(detail_payload)
    if project is None:
        return []
    sessions = parse_sessions(detail_payload)
    candidates: List[RawCandidate] = []
    for session in sessions:
        parsed = _epoch_to_cn_dt(session.start_time_ms)
        if parsed is None:
            continue
        raw_date, start_time = parsed
        try:
            if _date.fromisoformat(raw_date) < today:
                continue
        except ValueError:
            pass
        candidates.append(
            RawCandidate(
                source=SOURCE_NAME,
                source_url=project_url(project.project_id),
                raw_title=project.title,
                raw_date_text=f"{raw_date} {start_time}",
                raw_venue_text=CANONICAL_VENUE,
                raw_performer_text=None,
                raw_program_text=_clean_html_blocks(project.detail_html),
                raw_price_text=_format_price_range(
                    session.prices
                ) or _format_price_range([project.min_price, project.max_price]),
                raw_ticket_status=None,
                raw_page_content=json.dumps(detail_payload, ensure_ascii=False),
            )
        )
    return candidates


def project_url(project_id: str) -> str:
    """The official human-facing detail page for a project."""
    return f"{BASE_URL}{DETAIL_WEB_PATH.format(id=project_id)}"


# --- Live fetch (smoke / manual validation only; never used by default pytest) --

def fetch_detail(project_id: Any, timeout: int = 20) -> Dict[str, Any]:
    url = f"{BASE_URL}{DETAIL_PATH.format(id=project_id)}"
    request = Request(url, headers={"User-Agent": "Chordins-Event-Crawler/1.0", "Accept": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise MusicHallError(f"HTTP status {response.status} for project {project_id}")
            return json.loads(response.read().decode("utf-8"))
    except MusicHallError:
        raise
    except Exception as exc:
        raise MusicHallError(f"request failed for project {project_id}: {exc}") from exc


def id_walk(start: int = 1, future_only: bool = True,
            fetch=None, today=None, empty_limit: Optional[int] = None):
    """Walk the project id space forward and collect future Events.

    The project id space is a contiguous, gapless enum of existing ids, but the
    ids that still carry future on-sale sessions are scattered (verified live:
    e.g. future events sit at 669, 682, 683, 686-694 — not a contiguous tail).
    So the walk must NOT stop on ids that resolve-but-have-no-future-session; it
    only stops when ids genuinely stop existing.

    Two properties make it safe without a fixed upper bound:

      * Dynamic tail — there is no hard-coded `end`. The walk keeps probing
        upward, so ids beyond any old 5000 ceiling are still discovered as the
        catalogue grows.
      * Consecutive-empty stop — an id is "empty" ONLY when it does not resolve
        to a project: a 50000 "系统异常" / no-data response, or a fetch/HTTP
        error. A resolving id (even one with no on-sale session) resets the
        counter. This skips the sparse no-session gaps between scattered
        future ids and stops shortly after the last real id, so it never scans
        thousands of nonexistent ids.

    `fetch` is injectable for tests (defaults to the real HTTP fetch); `today`
    is injectable for deterministic past-filtering; `empty_limit` defaults to
    ID_WALK_EMPTY_LIMIT.
    """
    from datetime import date as _date
    fetch = fetch or fetch_detail
    cutoff = today or _date.today()
    empty_limit = empty_limit or ID_WALK_EMPTY_LIMIT
    events: List[Event] = []
    pid = start
    consecutive_empty = 0
    while True:
        try:
            payload = fetch(pid)
        except MusicHallError:
            payload = None
        if not _ok(payload):
            # id does not resolve to a project -> counts toward the stop
            consecutive_empty += 1
            if consecutive_empty >= empty_limit:
                break
            pid += 1
            continue
        # a real project id (even with no future session) keeps the walk going
        consecutive_empty = 0
        built = build_events(payload)
        if future_only:
            kept = []
            for event in built:
                if event.event_date:
                    try:
                        if _date.fromisoformat(event.event_date) < cutoff:
                            continue
                    except ValueError:
                        pass
                kept.append(event)
            built = kept
        events.extend(built)
        pid += 1
    return events
