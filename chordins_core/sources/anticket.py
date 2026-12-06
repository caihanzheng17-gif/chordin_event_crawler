"""Anticket adapter for the Shanghai Grand Theatre white-label backend.

The adapter keeps the source-specific HTTP and response parsing here.  It
converts one program plus one concrete schedule row into one Event through the
existing build_event/validation pipeline.
"""
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from chordins_core.models.event import Event, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id


SOURCE_NAME = "anticket"
BASE_URL = "https://www.shgtheatre.com"
DEFAULT_HEADERS = {
    "cmpappkey": "grandtheatrepc",
    "lang": "zh-CN",
    "User-Agent": "Chordins-Event-Crawler/1.0",
}

DISCOVERY_PATH = "/thvendor/ticket/program/getHotProgramList.xhtml"
DETAIL_PATH = "/thvendor/ticket/program/getProgramById.xhtml"
SESSION_DATES_PATH = "/thvendor/ticket/scheduleDateList.xhtml"
SESSION_PATH = "/thvendor/ticket/listScheduleByDate.xhtml"


class AnticketError(RuntimeError):
    """Raised for transport, malformed-response, or business-code errors."""


@dataclass
class DiscoveredProgram:
    program_id: str
    title: str
    venue: Optional[str] = None
    venue_hall: Optional[str] = None
    city: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    min_price: Any = None
    max_price: Any = None
    program_key: Optional[str] = None


def _business_code(payload: Dict[str, Any]) -> Optional[str]:
    value = payload.get("errcode")
    if value is None:
        value = payload.get("code")
    return None if value is None else str(value)


def _require_success(payload: Dict[str, Any]) -> None:
    code = _business_code(payload)
    if code != "0000":
        message = payload.get("message") or payload.get("msg") or "business error"
        raise AnticketError(f"Anticket business code {code!r}: {message}")


def _data(payload: Dict[str, Any]) -> Any:
    _require_success(payload)
    return payload.get("data")


def _as_list(value: Any) -> List[Dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        for key in ("records", "list", "items", "programs", "schedules"):
            nested = value.get(key)
            if isinstance(nested, list):
                return [item for item in nested if isinstance(item, dict)]
    return []


def _first(item: Dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if item.get(key) is not None:
            return item[key]
    return None


def _clean_html(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value)

    class _TextParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.parts: List[str] = []

        def handle_data(self, data: str) -> None:
            self.parts.append(data)

    parser = _TextParser()
    parser.feed(text)
    cleaned = " ".join("".join(parser.parts).split())
    return cleaned or None


def _price_range(min_price: Any, max_price: Any) -> Optional[str]:
    if min_price is None and max_price is None:
        return None
    if min_price is None:
        min_price = max_price
    if max_price is None:
        max_price = min_price
    try:
        lo = float(min_price)
        hi = float(max_price)
    except (TypeError, ValueError):
        return None

    def fmt(value: float) -> str:
        return str(int(value)) if value.is_integer() else str(value)

    return f"¥{fmt(lo)}" if lo == hi else f"¥{fmt(lo)}-{fmt(hi)}"


def _truthy(value: Any) -> bool:
    return value is True or str(value).lower() in {"true", "1", "y", "yes"}


def map_ticket_status(session: Dict[str, Any]) -> str:
    """Map only explicit source signals; unknown combinations stay UNKNOWN."""
    text = " ".join(
        str(session.get(key) or "")
        for key in ("usedStatusMsg", "showStatus")
    )
    if "免费预约" in text:
        return TicketStatus.FREE_RESERVATION
    if any(token in text for token in ("售罄", "无票", "已售完")):
        return TicketStatus.SOLD_OUT
    if any(token in text for token in ("未开售", "待售")):
        return TicketStatus.NOT_ON_SALE
    if any(token in text for token in ("已结束", "已关闭", "关闭")):
        return TicketStatus.CLOSED
    if _truthy(session.get("allowBuy")):
        return TicketStatus.ON_SALE
    if session.get("availableNum") == 0 and text:
        return TicketStatus.SOLD_OUT
    return TicketStatus.UNKNOWN


def discover(payload: Dict[str, Any]) -> List[DiscoveredProgram]:
    programs: List[DiscoveredProgram] = []
    for item in _as_list(_data(payload)):
        program_id = _first(item, "programId", "id")
        if program_id is None:
            continue
        programs.append(DiscoveredProgram(
            program_id=str(program_id),
            title=str(_first(item, "programName", "name", "cnName", "fullCnName") or ""),
            venue=_first(item, "venue", "stadiumName"),
            venue_hall=_first(item, "venueName"),
            city=_first(item, "city", "stadiumCityName"),
            start_time=_first(item, "startTime"),
            end_time=_first(item, "endTime"),
            min_price=_first(item, "minPrice"),
            max_price=_first(item, "maxPrice"),
        ))
    return programs


def parse_detail(payload: Dict[str, Any], program: DiscoveredProgram) -> DiscoveredProgram:
    raw = _data(payload)
    if not isinstance(raw, dict):
        raise AnticketError("Anticket detail has no object data")
    return DiscoveredProgram(
        program_id=program.program_id,
        title=str(_first(raw, "programName", "name", "cnName", "fullCnName") or program.title),
        venue=_first(raw, "venue", "stadiumName") or program.venue,
        venue_hall=_first(raw, "venueName") or program.venue_hall,
        city=_first(raw, "city", "stadiumCityName") or program.city,
        start_time=_first(raw, "startTime") or program.start_time,
        end_time=_first(raw, "endTime") or program.end_time,
        min_price=_first(raw, "minPrice") if _first(raw, "minPrice") is not None else program.min_price,
        max_price=_first(raw, "maxPrice") if _first(raw, "maxPrice") is not None else program.max_price,
        program_key=_first(raw, "programKey"),
    )


def parse_session_dates(payload: Dict[str, Any]) -> List[str]:
    raw = _data(payload)
    if isinstance(raw, list):
        return [str(value) for value in raw if value]
    if isinstance(raw, dict):
        values = raw.get("dates") or raw.get("list") or raw.get("scheduleDates")
        if isinstance(values, list):
            return [str(value) for value in values if value]
    return []


def parse_sessions(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    return _as_list(_data(payload))


def parse_program_metadata(detail_payload: Dict[str, Any]) -> Dict[str, Optional[str]]:
    raw = _data(detail_payload)
    if not isinstance(raw, dict):
        return {"program": None, "performers": None}
    return {
        "program": _clean_html(_first(raw, "program", "programText", "repertoire", "programInfo", "showContent")),
        "performers": _clean_html(_first(raw, "performer", "performers", "artist")),
    }


def sessions_to_events(
    program: DiscoveredProgram,
    sessions: Iterable[Dict[str, Any]],
    metadata: Optional[Dict[str, Optional[str]]] = None,
    session_date: Optional[str] = None,
) -> List[Event]:
    metadata = metadata or {}
    events: List[Event] = []
    for session in sessions:
        date = str(session.get("date") or session.get("showDate") or session_date or "")
        play_time = _first(session, "playTime", "startTime")
        raw_datetime = f"{date} {play_time}".strip()
        venue = _first(session, "venue", "stadiumName") or program.venue
        hall = _first(session, "venueName") or program.venue_hall
        ticket_status = map_ticket_status(session)
        raw_status = {
            TicketStatus.ON_SALE: "售票中",
            TicketStatus.NOT_ON_SALE: "未开售",
            TicketStatus.SOLD_OUT: "已售罄",
            TicketStatus.FREE_RESERVATION: "免费预约",
            TicketStatus.CLOSED: "已关闭",
        }.get(ticket_status)
        candidate = RawCandidate(
            source=SOURCE_NAME,
            source_url="",
            raw_title=program.title,
            raw_date_text=raw_datetime or None,
            raw_venue_text=venue,
            raw_performer_text=metadata.get("performers"),
            raw_program_text=metadata.get("program"),
            raw_price_text=_price_range(program.min_price, program.max_price),
            raw_ticket_status=raw_status,
            raw_page_content="",
        )
        event = build_event(candidate, city=str(_first(session, "city") or program.city or ""))
        event.venue = venue
        event.venue_hall = hall
        # Fingerprint consistency: event_id must reflect the FINAL venue, in case
        # the structured override differs from what normalization split out.
        event.event_id = make_event_id(
            event.city or "", event.event_date or "", event.start_time or "",
            event.venue or "", event.event_name or "",
            source=event.source or "", source_url=event.source_url or "",
        )
        events.append(event)
    return events


def discovered_show_fallback_events(
    program: DiscoveredProgram,
    metadata: Optional[Dict[str, Optional[str]]] = None,
) -> List[Event]:
    """Preserve ONE Discovery-confirmed show when the ticket/session interface
    is unavailable (business-code e.g. ``1125`` from ``listScheduleByDate``).

    The Discovery ``getHotProgramList`` row is itself one named show and
    carries a concrete ``start_time``/venue/hall/city/prices that does NOT
    depend on the ticket-gated ``listScheduleByDate``. So when that ticket
    endpoint fails but the show was already discovered, we keep the confirmed
    show instead of dropping the whole program.

    Honesty rules (mirror the rest of the adapter):
      * Only emits when ``program.start_time`` is a real concrete date+time --
        never fabricates a show that wasn't discovered; returns ``[]`` otherwise.
      * Ticket status is left UNKNOWN (never guessed ON_SALE / SOLD_OUT / etc;
        ``raw_ticket_status=None`` -> ``build_event`` maps to UNKNOWN).
      * Reflects ONLY the one named show in the Discovery row. Any additional
        shows a program may have are enumerable only via the ticket interface
        and are NOT invented here (documented limitation, not fabrication).
    """
    if not program or not program.start_time:
        return []
    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url="",
        raw_title=program.title,
        raw_date_text=program.start_time.strip() or None,
        raw_venue_text=program.venue,
        raw_performer_text=(metadata or {}).get("performers"),
        raw_program_text=(metadata or {}).get("program"),
        raw_price_text=_price_range(program.min_price, program.max_price),
        raw_ticket_status=None,  # ticket interface unavailable -> UNKNOWN
        raw_page_content="",
    )
    event = build_event(candidate, city=str(program.city or ""))
    event.venue = program.venue
    event.venue_hall = program.venue_hall
    # Fingerprint consistency (mirror sessions_to_events): event_id must
    # reflect the FINAL venue.
    event.event_id = make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
        source=event.source or "", source_url=event.source_url or "",
    )
    return [event]


def _request(path: str, method: str = "GET", params: Optional[Dict[str, Any]] = None,
             headers: Optional[Dict[str, str]] = None, timeout: int = 15) -> Dict[str, Any]:
    query = urlencode({k: v for k, v in (params or {}).items() if v is not None}).encode()
    url = f"{BASE_URL}{path}"
    request_headers = dict(DEFAULT_HEADERS)
    request_headers.update(headers or {})
    if method == "GET":
        if query:
            url = f"{url}?{query.decode()}"
        request = Request(url, headers=request_headers, method="GET")
    else:
        request_headers["Content-Type"] = "application/x-www-form-urlencoded"
        request = Request(url, data=query, headers=request_headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise AnticketError(f"HTTP status {response.status} from {path}")
            import json
            return json.loads(response.read().decode("utf-8"))
    except AnticketError:
        raise
    except Exception as exc:
        raise AnticketError(f"request failed for {path}: {exc}") from exc


def fetch_discovery() -> Dict[str, Any]:
    return _request(DISCOVERY_PATH, method="POST", params={})


def fetch_detail(program_id: str) -> Dict[str, Any]:
    return _request(DETAIL_PATH, method="POST", params={"programId": program_id})


def fetch_session_dates(program_id: str) -> Dict[str, Any]:
    return _request(SESSION_DATES_PATH, params={"programId": program_id})


def fetch_sessions(program_id: str, date: str) -> Dict[str, Any]:
    return _request(SESSION_PATH, params={"programId": program_id, "date": date})
