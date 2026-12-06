"""Shanghai Symphony Orchestra official source adapter.

SSO-specific transport and HTML parsing live here.  Schedule business code
1125 is deliberately treated as a recoverable condition: the program still
produces an Event from Detail, with an unknown ticket status.
"""
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from typing import Any, Callable, Dict, Iterable, List, Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from chordins_core.models.event import DataStatus, Event, EventStatus, TicketStatus
from chordins_core.pipeline import classify
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate


SOURCE_NAME = "sso"
BASE_URL = "https://www.shsymphony.cn"
DEFAULT_HEADERS = {
    "cmpappkey": "shsymphonyPC",
    "User-Agent": "Chordins-Event-Crawler/1.0",
}
DISCOVERY_PATH = "/thvendor/ticket/program/getHotProgramList.xhtml"
DETAIL_PATH = "/thvendor/symphony/program/getById.xhtml"
PRICE_PATH = "/thvendor/symphony/program/getTicketPriceList.xhtml"
SCHEDULE_PATH = "/thvendor/ticket/listSchedule.xhtml"


class SSOError(RuntimeError):
    """Raised for transport, malformed, or non-recoverable business errors."""


@dataclass
class DiscoveredProgram:
    program_id: str
    title: str
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue: Optional[str] = None
    venue_hall: Optional[str] = None
    city: Optional[str] = "上海"
    program_key: Optional[str] = None


@dataclass
class ScheduleResult:
    sessions: List[Dict[str, Any]]
    temporary_error: bool = False


def _value(item: Dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if item.get(key) is not None:
            return item[key]
    return None


def _code(payload: Dict[str, Any]) -> Optional[str]:
    value = payload.get("businessCode", payload.get("errcode", payload.get("code")))
    return None if value is None else str(value)


def _data(payload: Dict[str, Any]) -> Any:
    code = _code(payload)
    if code in {"1125", "1125.0"}:
        raise SSOError("schedule temporarily busy")
    if code not in {None, "0", "0000", "200", "true", "True"}:
        raise SSOError(f"SSO business code {code!r}: {payload.get('message') or payload.get('msg') or 'error'}")
    return payload.get("data", payload.get("result", payload))


def _as_list(value: Any) -> List[Dict[str, Any]]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        for key in ("records", "list", "items", "programs", "schedules", "data"):
            nested = value.get(key)
            if isinstance(nested, list):
                return [item for item in nested if isinstance(item, dict)]
    return []


def discover(payload: Dict[str, Any], today: Optional[date] = None) -> List[DiscoveredProgram]:
    """Parse and retain future programs with a real programId."""
    rows = _as_list(_data(payload))
    cutoff = today or date.today()
    programs: List[DiscoveredProgram] = []
    for row in rows:
        program_id = _value(row, "programId", "id")
        if program_id is None:
            continue
        start = _value(row, "startTime")
        if start:
            match = re.match(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", str(start))
            if match and date(*map(int, match.groups())) < cutoff:
                continue
        programs.append(DiscoveredProgram(
            program_id=str(program_id),
            title=str(_value(row, "cnName", "fullCnName") or ""),
            start_time=str(start) if start else None,
            end_time=_value(row, "endTime"),
            venue=_value(row, "stadiumName"),
            venue_hall=_value(row, "venueName"),
            city="上海" if str(_value(row, "stadiumCityCode") or "") == "310000" else None,
        ))
    return programs


class _ReadableHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: List[str] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag.lower() in {"br", "p", "div", "li", "tr"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"p", "div", "li", "tr"}:
            self.parts.append("\n")


def clean_html(value: Any) -> Optional[str]:
    if value is None:
        return None
    parser = _ReadableHTML()
    parser.feed(str(value))
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(parser.parts))
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    return text or None


def parse_detail(payload: Dict[str, Any], program: Optional[DiscoveredProgram] = None) -> DiscoveredProgram:
    raw = _data(payload)
    if not isinstance(raw, dict):
        raise SSOError("SSO detail has no object data")
    fallback = program or DiscoveredProgram(program_id=str(_value(raw, "programId") or ""), title="")
    return DiscoveredProgram(
        program_id=str(_value(raw, "programId") or fallback.program_id),
        title=str(_value(raw, "cnName", "fullCnName") or fallback.title),
        start_time=_value(raw, "startTime") or fallback.start_time,
        end_time=_value(raw, "endTime") or fallback.end_time,
        venue=_value(raw, "stadiumName") or fallback.venue,
        venue_hall=_value(raw, "venueName") or fallback.venue_hall,
        city="上海" if str(_value(raw, "stadiumCityCode") or "310000") == "310000" else fallback.city,
        program_key=_value(raw, "programKey"),
    )


def parse_cast_list(html: Any) -> Dict[str, Optional[str]]:
    text = clean_html(html) or ""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    conductor: List[str] = []
    soloists: List[str] = []
    performers: List[str] = []
    for line in lines:
        if re.search(r"指挥|conductor", line, re.I):
            conductor.append(re.sub(r"^.*?(?:指挥|conductor)\s*[:：]?\s*", "", line, flags=re.I))
        elif re.search(r"独奏|soloist", line, re.I):
            soloists.append(re.sub(r"^.*?(?:独奏|soloist)\s*[:：]?\s*", "", line, flags=re.I))
        elif re.search(r"演奏|乐团|performer", line, re.I):
            performers.append(re.sub(r"^.*?(?:演奏|乐团|performer)\s*[:：]?\s*", "", line, flags=re.I))
        else:
            performers.append(line)
    return {
        "conductor": "；".join(filter(None, conductor)) or None,
        "soloists": "；".join(filter(None, soloists)) or None,
        "performers": "；".join(filter(None, performers)) or None,
    }


def parse_program_info(html: Any) -> Optional[str]:
    return clean_html(html)


def parse_price_list(payload: Dict[str, Any]) -> Optional[str]:
    try:
        values = _as_list(_data(payload))
    except SSOError:
        return None
    prices: List[float] = []
    for row in values:
        raw = _value(row, "price", "ticketPrice", "amount", "value")
        if raw is None:
            continue
        match = re.search(r"\d+(?:\.\d+)?", str(raw))
        if match:
            prices.append(float(match.group()))
    if not prices:
        return None
    lo, hi = min(prices), max(prices)
    fmt = lambda value: str(int(value)) if value.is_integer() else str(value)
    return f"¥{fmt(lo)}" if lo == hi else f"¥{fmt(lo)}–{fmt(hi)}"


def map_ticket_status(session: Dict[str, Any]) -> str:
    text = " ".join(str(session.get(key) or "") for key in ("usedStatusMsg", "usedStatusCode", "status"))
    if "full" in text.lower() or "已约满" in text or "售罄" in text:
        return TicketStatus.SOLD_OUT
    if str(session.get("allowBuy") or "").lower() in {"y", "yes", "true", "1"}:
        return TicketStatus.ON_SALE
    if "不可售" in text or str(session.get("showStatus") or "").lower() in {"n", "closed"}:
        return TicketStatus.NOT_ON_SALE
    return TicketStatus.UNKNOWN


def parse_schedule(payload: Dict[str, Any]) -> ScheduleResult:
    code = _code(payload)
    if code in {"1125", "1125.0"}:
        return ScheduleResult([], temporary_error=True)
    return ScheduleResult(_as_list(_data(payload)))


def _date_part(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    match = re.search(r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}", str(value))
    if not match:
        return None
    return match.group().replace(".", "-").replace("/", "-")


def _time_part(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    match = re.search(r"\b\d{1,2}:\d{2}\b", str(value))
    return match.group() if match else None


def build_events(
    detail_payload: Dict[str, Any],
    price_payload: Optional[Dict[str, Any]] = None,
    schedule_payload: Optional[Dict[str, Any]] = None,
    program: Optional[DiscoveredProgram] = None,
) -> List[Event]:
    detail = parse_detail(detail_payload, program)
    raw = _data(detail_payload)
    cast = parse_cast_list(raw.get("castList")) if isinstance(raw, dict) else {}
    program_text = parse_program_info(raw.get("programInfo")) if isinstance(raw, dict) else None
    price = parse_price_list(price_payload) if price_payload else None
    schedule = parse_schedule(schedule_payload) if schedule_payload else ScheduleResult([], temporary_error=True)
    rows = schedule.sessions or [{}]
    events: List[Event] = []
    for row in rows:
        event_date = _date_part(row.get("playDate")) or _date_part(detail.start_time)
        start_time = _time_part(detail.start_time)
        hall = row.get("venueName") or detail.venue_hall
        ticket_status = map_ticket_status(row) if row else TicketStatus.UNKNOWN
        music_scope = classify.classify(
            program_text=program_text or "",
            performer_text=cast.get("performers") or "",
            title_text=detail.title or "",
        )
        # Canonical ChordinEngine event_id (same make_event_id the other
        # adapters use via build_event): one concrete date+time session -> one id.
        # The source-level program_id stays on DiscoveredProgram and is NOT
        # stored into any Event business field (V1.1 schema has no slot for it).
        event_id = make_event_id(
            detail.city or "", event_date or "", start_time or "",
            detail.venue or "", detail.title or "",
            source=SOURCE_NAME, source_url="",
        )
        event = Event(
            event_id=event_id,
            event_name=detail.title,
            music_scope=music_scope,
            event_date=event_date,
            start_time=start_time,
            city=detail.city,
            venue=detail.venue,
            venue_hall=hall,
            performers=cast.get("performers"),
            conductor=cast.get("conductor"),
            soloists=cast.get("soloists"),
            program=program_text,
            ticket_price=price,
            ticket_status=ticket_status,
            event_status=EventStatus.NORMAL,
            source=SOURCE_NAME,
            source_url="",
            last_updated=datetime.now(timezone.utc).isoformat(),
        )
        validate(event)
        # HR-3: a discovery-layer cancel marker in the program title (e.g.
        # "取消 …") must NOT mark the event CANCELLED; apply_lifecycle only
        # downgrades data_status to NEEDS_CHECK (event_status stays NORMAL).
        apply_lifecycle(event, discovery_title=event.event_name)
        # M6-B: a schedule 1125 temporary error no longer forces NEEDS_CHECK.
        # ticket_status is already honestly UNKNOWN in that path, and data_status
        # is handed back to validate() per the existing rules (6 fields full +
        # scope in ALL => VERIFIED). price absence still independently maintains
        # NEEDS_CHECK, so a recovered schedule does NOT relax the price gate.
        if price_payload is None:
            event.data_status = DataStatus.NEEDS_CHECK
        events.append(event)
    return events


def _post(path: str, params: Optional[Dict[str, Any]] = None, query: Optional[Dict[str, Any]] = None, timeout: int = 15) -> Dict[str, Any]:
    url = f"{BASE_URL}{path}"
    if query:
        url = f"{url}?{urlencode(query)}"
    body = urlencode({key: value for key, value in (params or {}).items() if value is not None}).encode()
    headers = {**DEFAULT_HEADERS, "Content-Type": "application/x-www-form-urlencoded"}
    request = Request(url, data=body, headers=headers, method="POST")
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise SSOError(f"HTTP status {response.status} from {path}")
            return json.loads(response.read().decode("utf-8"))
    except SSOError:
        raise
    except Exception as exc:
        raise SSOError(f"request failed for {path}: {exc}") from exc


def fetch_discovery() -> Dict[str, Any]:
    return _post(DISCOVERY_PATH)


def fetch_detail(program_id: str) -> Dict[str, Any]:
    return _post(DETAIL_PATH, params={"programId": program_id})


def fetch_price(program_id: str) -> Dict[str, Any]:
    return _post(PRICE_PATH, params={"programId": program_id})


def fetch_schedule(program_id: str, date_value: Optional[str] = None, program_key: Optional[str] = None,
                  retries: int = 2, backoff: float = 0.0,
                  sleep_func: Callable[[float], None] = lambda _: None) -> ScheduleResult:
    query = {"programId": program_id, "date": date_value}
    if program_key:
        query["programKey"] = program_key
    for attempt in range(retries + 1):
        try:
            return parse_schedule(_post(SCHEDULE_PATH, query=query))
        except SSOError as exc:
            if "temporarily busy" not in str(exc) or attempt >= retries:
                return ScheduleResult([], temporary_error=True)
            sleep_func(backoff * (attempt + 1))
    return ScheduleResult([], temporary_error=True)
