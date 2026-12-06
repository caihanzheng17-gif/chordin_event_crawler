"""北京音乐厅 (Beijing Concert Hall) official source adapter.

The official frontend (www.bjconcerthall.cn) is a token-free JSON API behind
``/yjzd-webapp/api/project/...`` (verified live 2026-09-18):

    GET /yjzd-webapp/api/project/list?page=1&pageSize=50&firstClassId=&secondClassId&yyyyMM=YYYY-MM&date=&projectName=
        -> { code: 200, data: [ { projectId, projectName, firstClassName,
                                  projectSaleState, projectRound, ... } ] }

The list covers BOTH the 北京音乐厅 own season AND the 中国交响乐团 (CNSO)
season — one calendar, two ensembles. Our discovery deliberately scopes to the
``yyyyMM`` month so we walk a rolling window of future months.

Granularity / session handling: each ``projectRound`` entry, parsed from the
``projectRound`` JSON string carried on the same discover payload, is ONE
concrete dated performance granting ``eventStartTime`` ("2026-10-01 19:30"),
``eventName``, ``eventSaleState`` and a ``priceList`` of ``priceMoneyFen``
(fen). The adapter emits one Event per round and does NOT re-run the text-based
session_split. The shared pipeline handles the rest.

Honesty on music metadata: the API exposes no structured performers /
conductor / soloists / program field (only the free project title). Those stay
None per the "don't guess" rule; classification therefore runs on the title
alone, so title-only classical detection may undercount (same caveat as the
discovery-only LeYou path). No music metadata is ever invented.

Ticket status: only the observed ``eventSaleState`` value is pinned
(2 -> on sale). Any other value stays UNKNOWN, never guessed.
"""
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from chordins_core.models.event import DataStatus, Event, EventStatus, TicketStatus
from chordins_core.pipeline import classify
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate

SOURCE_NAME = "北京音乐厅"
BASE_URL = "https://www.bjconcerthall.cn"
API_PREFIX = "/yjzd-webapp/api"
LIST_PATH = "/project/list"
# Canonical server-rendered per-event detail page, as built by the official
# frontend (verified live via the homepage's own ycgpxq.shtml anchor template
# ``.../ycgp/ycgpxq.shtml?type=pc&projectId={projectId}&eventId={eventId}``).
# It is derived ONLY from the two real discovery-payload fields (project-level
# projectId + per-round eventId) — never guessed from title or venue.
DETAIL_PATH = "/bjyyt/ycgp/ycgpxq.shtml"
DETAIL_VIEW = "pc"
LIST_QUERY_KEYS = ("firstClassId", "secondClassId", "date", "projectName")
# Canonical venue name. The API's own `venueName` is "...北京音乐厅1.0" with a
# version tag; the canonical venue we emit is 北京音乐厅, the 1.0 tag is a
# backend artifact, not a hall.
CANONICAL_VENUE = "北京音乐厅"
DEFAULT_CITY = "北京"
DEFAULT_HEADERS = {"Content-Type": "application/json", "User-Agent": "Chordins-Event-Crawler/1.0"}
# eventSaleState: only the value observed on the live site is pinned.
#   2 -> currently on sale. Other int values are UNKNOWN rather than guessed.
_EVENT_SALE_STATE_ON_SALE = 2
_PAGE_SIZE = 50
_VERSION_TAG_RE = re.compile(r"1\.0$")  # strip the "北京音乐厅1.0" version tag


class BeijingMusicHallError(RuntimeError):
    """Raised for transport, malformed response, or non-recoverable API errors."""


@dataclass
class Project:
    """One project (program) from the discovery list, with its raw rounds JSON."""
    project_id: str
    title: str
    first_class: Optional[str] = None
    sale_state: Optional[Any] = None
    rounds_json: Optional[str] = None   # the projectRound JSON string


@dataclass
class RoundSession:
    """One concrete dated performance parsed from a project's projectRound."""
    project_id: str
    event_id: str
    title: str                 # project title reused as event name
    start_time: str            # "2026-10-01 19:30"
    sale_state: Optional[Any] = None
    prices_fen: List[int] = field(default_factory=list)


def _payload_code(payload: Dict[str, Any]) -> Any:
    return payload.get("code", payload.get("errcode"))


def _require_rows(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    code = _payload_code(payload)
    if code is not None and str(code) not in {"200", "200.0"}:
        raise BeijingMusicHallError(
            f"北京音乐厅 business code {code!r}: "
            f"{payload.get('message') or payload.get('msg') or 'request failed'}"
        )
    data = payload.get("data")
    if isinstance(data, dict):
        rows = data.get("dataList", [])
    elif isinstance(data, list):
        rows = data
    else:
        raise BeijingMusicHallError("北京音乐厅 response has no project list")
    return [row for row in rows if isinstance(row, dict)]


def parse_list(payload: Dict[str, Any]) -> List[Project]:
    """Parse the discovery payload into Projects, retaining each row's
    projectRound JSON string for the session layer."""
    projects: List[Project] = []
    for row in _require_rows(payload):
        project_id = row.get("projectId")
        if project_id is None:
            continue
        projects.append(Project(
            project_id=str(project_id),
            title=str(row.get("projectName") or "").strip(),
            first_class=str(row.get("firstClassName") or "").strip() or None,
            sale_state=row.get("projectSaleState"),
            rounds_json=row.get("projectRound"),
        ))
    return projects


def _rounds(raw: Any) -> List[Dict[str, Any]]:
    """Decode a projectRound value into a list of round dicts."""
    if raw is None:
        return []
    if isinstance(raw, str):
        try:
            value = json.loads(raw)
        except (ValueError, TypeError):
            return []
    else:
        value = raw
    if isinstance(value, dict):
        value = value.get("data", [])
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def project_rounds(project: Project) -> List[RoundSession]:
    """Parse a project's projectRound into one RoundSession per dated round."""
    sessions: List[RoundSession] = []
    for row in _rounds(project.rounds_json):
        start_time = str(row.get("eventStartTime") or "").strip()
        if not re.search(r"\d{4}-\d{2}-\d{2}", start_time):
            continue
        prices = []
        for p in row.get("priceList") or []:
            if isinstance(p, dict) and isinstance(p.get("priceMoneyFen"), (int, float, str)):
                try:
                    prices.append(int(p["priceMoneyFen"]))
                except (ValueError, TypeError):
                    continue
        sessions.append(RoundSession(
            project_id=project.project_id,
            event_id=str(row.get("eventId") or row.get("eventStartTime") or ""),
            title=project.title,
            start_time=start_time,
            sale_state=row.get("eventSaleState"),
            prices_fen=sorted(prices),
        ))
    return sessions


def price_string(prices_fen: List[int]) -> Optional[str]:
    """Render the fen price list as a "¥lo–¥hi" ticket_price string (or single
    value). Returns None for an empty list, so we never fabricate a price."""
    if not prices_fen or not any(v > 0 for v in prices_fen):
        return None
    values = [v / 100.0 for v in prices_fen if v > 0]
    lo, hi = min(values), max(values)
    fmt = lambda value: str(int(value)) if value.is_integer() else f"{value:g}"
    return f"¥{fmt(lo)}" if lo == hi else f"¥{fmt(lo)}–{fmt(hi)}"


def map_sale_state(state: Any) -> str:
    """Only the observed 2 == on-sale is pinned; everything else stays UNKNOWN."""
    if isinstance(state, str) and str(state).strip().isdigit():
        state = int(str(state).strip())
    if state == _EVENT_SALE_STATE_ON_SALE:
        return TicketStatus.ON_SALE
    return TicketStatus.UNKNOWN


def _date_part(value: str) -> Optional[str]:
    match = re.search(r"\d{4}-\d{2}-\d{2}", value)
    return match.group() if match else None


def _time_part(value: str) -> Optional[str]:
    match = re.search(r"\d{1,2}:\d{2}", value)
    return match.group() if match else None


def detail_url(project_id: str, event_id: str) -> str:
    """Canonical server-rendered per-event detail page (the live site's own
    ycgpxq.shtml anchor template). Built only from the two real discovery
    payload fields — projectId + the dated round's eventId — never guessed
    from title or venue. Verify-driven: the homepage's ``ycgpxq.shtml`` links
    resolve to HTTP 200 SSR pages carrying projectName/price/eventName."""
    value = f"{BASE_URL}{DETAIL_PATH}?type={DETAIL_VIEW}&projectId={project_id}&eventId={event_id}"
    return value


def build_events(payload: Dict[str, Any], today: Optional[date] = None) -> List[Event]:
    """Turn a discovery payload into validated Events (one per dated round)."""
    cutoff = today or date.today()
    events: List[Event] = []
    for project in parse_list(payload):
        for session in project_rounds(project):
            event_date = _date_part(session.start_time)
            start_time = _time_part(session.start_time)
            if not event_date:
                continue
            try:
                y, m, d = (int(p) for p in event_date.split("-"))
                if date(y, m, d) < cutoff:
                    continue
            except ValueError:
                continue
            ticket_status = map_sale_state(session.sale_state)
            music_scope = classify.classify(
                program_text="", performer_text="", title_text=session.title or "",
            )
            source_url = detail_url(session.project_id, session.event_id)
            event_id = make_event_id(
                DEFAULT_CITY, event_date, start_time or "", CANONICAL_VENUE,
                session.title or "", source=SOURCE_NAME, source_url=source_url,
            )
            event = Event(
                event_id=event_id,
                event_name=session.title,
                music_scope=music_scope,
                event_date=event_date,
                start_time=start_time,
                city=DEFAULT_CITY,
                venue=CANONICAL_VENUE,
                ticket_price=price_string(session.prices_fen),
                ticket_status=ticket_status,
                event_status=EventStatus.NORMAL,
                source=SOURCE_NAME,
                source_url=source_url,
                last_updated=datetime.now(timezone.utc).isoformat(),
            )
            validate(event)
            # HR-3: cancel marker in the title -> NEEDS_CHECK, never CANCELLED.
            apply_lifecycle(event, discovery_title=event.event_name)
            events.append(event)
    return events


def _get(path: str, params: Optional[Dict[str, Any]] = None,
         timeout: int = 20) -> Dict[str, Any]:
    query = {k: v for k, v in (params or {}).items() if v is not None and v != ""}
    url = f"{BASE_URL}{API_PREFIX}{path}?{urlencode(query)}"
    request = Request(url, headers=DEFAULT_HEADERS)
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise BeijingMusicHallError(f"HTTP status {response.status}")
            return json.loads(response.read().decode("utf-8"))
    except BeijingMusicHallError:
        raise
    except Exception as exc:
        raise BeijingMusicHallError(f"request failed for {path}: {exc}") from exc


def fetch_list(yyyy_mm: str, page: int = 1, page_size: int = _PAGE_SIZE) -> Dict[str, Any]:
    """Fetch a calendar month's project list (``yyyy_mm`` = "YYYY-MM")."""
    return _get(LIST_PATH, params={
        "page": page, "pageSize": page_size,
        "firstClassId": "", "secondClassId": "",
        "yyyyMM": yyyy_mm, "date": "", "projectName": "",
    })
