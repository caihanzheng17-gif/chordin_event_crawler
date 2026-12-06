"""Xinghai Concert Hall (星海音乐厅) official ticketing source adapter.

Xinghai runs the same "Ticket-Easy / thvendor" back-end family as SSO and
Anticket (cmpappkey=XHwebsite), but with programme held under the V1.4 "id"
rather than a separate programId — the discovery / detail payloads carry
``id`` + ``programKey``, and every API call that identifies a programme takes
that ``id`` (e.g. 21945).

Discovery is a single flat ``getHotProgramList`` call (no paging parameters
observed). Each discovered programme is a *Program*; a programme is promoted
to one or more concrete *Events* via per-date sessions
(``scheduleDateList`` -> ``listScheduleByDate``). One session = one Event —
a programme with several concert dates is never collapsed into a single Event.

Venue identity is fixed here at the Adapter layer: ``stadiumName=星海音乐厅``
becomes ``venue=星海音乐厅`` and ``venueName`` (交响乐演奏大厅 / 室内乐演奏厅 /
…) becomes ``venue_hall``. Because the shared ``build_event`` would run
``split_venue`` and wrongly chop "星海音乐厅" into ``venue=星海``, this adapter
constructs the Event directly (SSO-style) and never routes through
``build_event``. normalize.py is not touched.

City is ``广州``, derived from ``stadiumCityCode=440100`` — never guessed from
the title.

TLS note: `www.concerthall.com.cn` serves through a Windows Schannel host
whose CRL check can fail offline (CRYPT_E_REVOCATION_OFFLINE). The transport
here uses a locally-created, per-request SSL context with verification relaxed
(``verify=False`` equivalent) — scoped to this adapter's own urlopen calls
only. It does not disable verification globally and does not affect any other
source. See the TLS_WORKAROUND / SCOPE=LOCAL sections of the B2-S1 report.
"""
import json
import re
import ssl
from dataclasses import dataclass
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from chordins_core.models.event import DataStatus, Event, EventStatus, TicketStatus
from chordins_core.pipeline import classify
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate

SOURCE_NAME = "xinghai"
BASE_URL = "https://www.concerthall.com.cn"
DEFAULT_HEADERS = {
    "cmpappkey": "XHwebsite",
    "User-Agent": "Chordins-Event-Crawler/1.0",
    "Content-Type": "application/x-www-form-urlencoded",
}
DISCOVERY_PATH = "/thvendor/ticket/program/getHotProgramList.xhtml"
DETAIL_PATH = "/thvendor/ticket/program/getProgramById.xhtml"
SCHEDULE_DATES_PATH = "/thvendor/ticket/scheduleDateList.xhtml"
SCHEDULE_BY_DATE_PATH = "/thvendor/ticket/listScheduleByDate.xhtml"

# The venue is a single canonical institution; the real hall lives separately.
CANONICAL_VENUE = "星海音乐厅"
CITY = "广州"
# buy/SPA detail route: a Vue SPA route, not a plain HTML page.
_BUY_URL_FORMAT = BASE_URL + "/xinghaiconcert/#/ticket/detail/{program_id}"

# Server-side SSL context, created lazily once for this module. Localized
# workaround for the Windows Schannel CRL-revocation check (CRYPT_E_REVOCATION_
# OFFLINE) against concerthall.com.cn — see module docstring / TLS section.
_SSL_CTX = None


def _ssl_context() -> Optional[ssl.SSLContext]:
    global _SSL_CTX
    if _SSL_CTX is None:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        _SSL_CTX = ctx
    return _SSL_CTX


class XinghaiError(RuntimeError):
    """Raised for transport, malformed, or non-recoverable business errors."""


@dataclass
class DiscoveredProgram:
    program_id: str
    title: str
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue: Optional[str] = CANONICAL_VENUE
    venue_hall: Optional[str] = None
    city: Optional[str] = CITY
    category: Optional[str] = None
    tag: Optional[str] = None


@dataclass
class ScheduleDates:
    dates: List[str]
    temporary_error: bool = False


def _value(item: Dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if item.get(key) is not None:
            return item[key]
    return None


def _city_from_stadium(row: Dict[str, Any]) -> Optional[str]:
    """Derive the canonical city from the venue's admin code / name.

    Xinghai rows carry ``stadiumCityCode=440100`` (Guangzhou). We map only the
    verified Guangzhou code (and the 广州市 / 广州 name form) to ``广州``; any
    other value yields None rather than a guessed city. City is never taken
    from the programme title.
    """
    code = str(_value(row, "stadiumCityCode") or "").strip()
    if code == "440100":
        return CITY
    name = str(_value(row, "stadiumCityName") or "").strip()
    if name in {"广州市", "广州"}:
        return CITY
    return None


def _code(payload: Dict[str, Any]) -> Optional[str]:
    value = payload.get("errcode", payload.get("businessCode", payload.get("code")))
    return None if value is None else str(value)


def _data(payload: Dict[str, Any]) -> Any:
    code = _code(payload)
    # 1125 = temporarily busy / param error (recoverable); callers handle it.
    if code in {"1125", "1125.0"}:
        raise XinghaiError("schedule temporarily busy")
    if code not in {None, "0", "0000", "200", "true", "True"}:
        raise XinghaiError(
            f"Xinghai business code {code!r}: {payload.get('message') or payload.get('msg') or 'error'}"
        )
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
    """Parse programmes from the flat getHotProgramList response.

    Retains every programme that carries a concrete ``id``. Past-dated rows
    (a `startTime` strictly before ``today``) are dropped so stale sale
    leftovers don't linger as upcoming Events. No paging/dedup heuristics —
    this is the source's whole list.
    """
    rows = _as_list(_data(payload))
    cutoff = today or date.today()
    programs: List[DiscoveredProgram] = []
    for row in rows:
        program_id = _value(row, "id", "programId")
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
            venue=_value(row, "stadiumName") or CANONICAL_VENUE,
            venue_hall=_value(row, "venueName"),
            city=_city_from_stadium(row),
            category=_value(row, "category"),
            tag=_value(row, "tag"),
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
    """Normalize the getProgramById detail into a DiscoveredProgram.

    ``cnName`` is the on-sale display title (Xinghai puts the programme title
    there, not in fullCnName). Venue identity stays the raw stadiumName, which
    is always the canonical 星海音乐厅.
    """
    raw = _data(payload)
    if not isinstance(raw, dict):
        raise XinghaiError("Xinghai detail has no object data")
    fallback = program or DiscoveredProgram(program_id=str(_value(raw, "id") or ""), title="")
    return DiscoveredProgram(
        program_id=str(_value(raw, "id") or fallback.program_id),
        title=str(_value(raw, "cnName", "fullCnName") or fallback.title),
        start_time=_value(raw, "startTime") or fallback.start_time,
        end_time=_value(raw, "endTime") or fallback.end_time,
        venue=_value(raw, "stadiumName") or fallback.venue,
        venue_hall=_value(raw, "venueName") or fallback.venue_hall,
        city=_city_from_stadium(raw) or fallback.city,
        category=_value(raw, "category") or fallback.category,
        tag=_value(raw, "tag") or fallback.tag,
    )


# Role labels that open the cast block's artist lines. A "role：name" line whose
# role is one of these is an artist credit; everybody else (主办/时间/地点/票价/
# 演出曲目/购票说明…) is programme metadata and is ignored so it can't leak into
# the performers field. 指挥->conductor, 演奏/乐团/合唱->performers(ensemble),
# any other role (instruments like 双簧管/琵琶, or 独奏/导赏) -> soloists.
_CAST_ROLE_RE = re.compile(
    r"^(指挥|conductor|独奏|soloist|演奏|乐团|合唱|ensemble|"
    r"双簧管|单簧管|大管|巴松|圆号|长笛|短笛|小号|长号|大号|竖琴|定音鼓|"
    r"小提琴|中提琴|大提琴|低音提琴|钢琴|管风琴|古琴|古筝|琵琶|二胡|扬琴|竹笛|箫|"
    r"女高音|女中音|男高音|男中音|男低音|导赏|讲解|策划|编剧|导演)\s*[:：]",
    re.IGNORECASE,
)


def parse_cast_list(html: Any) -> Dict[str, Optional[str]]:
    """Split the artist/艺术家 credit block into conductor / soloists / performers.

    Xinghai has no separate castList — the credits live as labelled lines inside
    programInfo (指挥：杨洋 / 演奏：广州交响乐团 / 双簧管：陈擎 / 琵琶：李江智子).
    Only role-anchored "role：name" lines are taken; the surrounding programme
    metadata (主办/时间/地点/票价/演出曲目/购票说明/prose) is never parsed here,
    so the Event performer fields stay clean.
    """
    text = clean_html(html) or ""
    conductor: List[str] = []
    soloists: List[str] = []
    performers: List[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        match = _CAST_ROLE_RE.match(line)
        if not match:
            continue
        role = match.group(1)
        name = line[match.end():].strip().strip("\xa0")
        if not name:
            continue
        if re.search(r"指挥|conductor", role, re.I):
            conductor.append(name)
        elif re.search(r"演奏|乐团|合唱|ensemble", role, re.I):
            performers.append(name)
        else:
            soloists.append(name)
    # Order-preserving de-dupe: Xinghai programInfo often repeats the credit
    # block verbatim inside each artist's biography (指挥：阎惠昌 … ⼤提琴：李垂谊 …
    # appear once as the credits and again before each bio), so the same name
    # must not be joined twice. Case/whitespace-insensitive.
    def _dedupe(items):
        seen, out = set(), []
        for item in items:
            key = re.sub(r"\s+", "", item).lower()
            if key and key not in seen:
                seen.add(key)
                out.append(item)
        return out
    names = lambda items: "；".join(_dedupe(filter(None, items))) or None
    return {
        "conductor": names(conductor),
        "soloists": names(soloists),
        "performers": names(performers),
    }


def parse_program_info(html: Any) -> Optional[str]:
    return clean_html(html)


def parse_price_range(detail: Dict[str, Any]) -> Optional[str]:
    """Derive a display price from minPrice/maxPrice (both floats).

    Returns ``¥80–380`` style strings. No guessing — if neither field is
    present the price stays None.
    """
    lo = _value(detail, "minPrice")
    hi = _value(detail, "maxPrice")
    if lo is None and hi is None:
        return None
    values = [v for v in (lo, hi) if v is not None]
    nums = []
    for v in values:
        match = re.search(r"\d+(?:\.\d+)?", str(v))
        if match:
            nums.append(float(match.group()))
    if not nums:
        return None
    lo_v, hi_v = min(nums), max(nums)
    fmt = lambda value: str(int(value)) if value.is_integer() else str(value)
    return f"¥{fmt(lo_v)}" if lo_v == hi_v else f"¥{fmt(lo_v)}–{fmt(hi_v)}"


def map_ticket_status(session: Dict[str, Any]) -> str:
    """Map the session's sell-state to a canonical TicketStatus.

    Evidence-first: only verified signals are mapped. `allowBuy=Y` is the
    positive on-sale signal (all captured live sessions carry it). A sold-out
    marker (售罄 / 已约满 / full in usedStatusMsg/usedStatusCode) maps to
    SOLD_OUT only when the text actually says so — `availableNum==0` is never
    treated as sold-out by itself (an event can be momentarily unavailable
    without being sold out). Anything else falls back to UNKNOWN (conservative;
    see STATUS_MAPPING=CONSERVATIVE in the report).
    """
    text = " ".join(
        str(session.get(key) or "") for key in ("usedStatusMsg", "usedStatusCode", "status")
    )
    if "full" in text.lower() or "已约满" in text or "售罄" in text:
        return TicketStatus.SOLD_OUT
    if str(session.get("allowBuy") or "").lower() in {"y", "yes", "true", "1"}:
        return TicketStatus.ON_SALE
    if "不可售" in text or str(session.get("showStatus") or "").lower() in {"n", "closed"}:
        return TicketStatus.NOT_ON_SALE
    return TicketStatus.UNKNOWN


def parse_schedule_dates(payload: Dict[str, Any]) -> ScheduleDates:
    code = _code(payload)
    if code in {"1125", "1125.0"}:
        return ScheduleDates([], temporary_error=True)
    raw = _data(payload)
    if isinstance(raw, list):
        dates = [str(item) for item in raw]
    else:
        dates = []
    return ScheduleDates(dates)


def parse_sessions(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    return _as_list(_data(payload))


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


def build_event_from_session(
    detail: DiscoveredProgram,
    detail_raw: Dict[str, Any],
    session: Dict[str, Any],
) -> Event:
    """Build one Event from one concrete session. One Session -> one Event.

    venue is pinned to the canonical 星海音乐厅 (never passes through
    build_event/split_venue), hall is taken from the session's venueName
    (falling back to the programme hall). city=广州 from the programme.
    """
    event_date = _date_part(session.get("playDate")) or _date_part(detail.start_time)
    start_time = _time_part(session.get("playTime")) or _time_part(detail.start_time)
    hall = session.get("venueName") or detail.venue_hall
    ticket_status = map_ticket_status(session)

    cast = parse_cast_list(detail_raw.get("programInfo")) if isinstance(detail_raw, dict) else {}
    program_text = parse_program_info(detail_raw.get("programInfo")) if isinstance(detail_raw, dict) else None
    price = parse_price_range(detail_raw) if isinstance(detail_raw, dict) else None

    music_scope = classify.classify(
        program_text=program_text or "",
        performer_text=cast.get("performers") or "",
        title_text=detail.title or "",
    )
    # One concrete (city, date, time, venue, title) session -> one stable F-ID.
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
        source_url=_BUY_URL_FORMAT.format(program_id=detail.program_id),
        last_updated=datetime.now(timezone.utc).isoformat(),
    )
    validate(event)
    apply_lifecycle(event, discovery_title=event.event_name)
    # Source-level concerns keep the row honest even when a session is present.
    if _code(detail_raw) in {"1125", "1125.0"} or not session:
        event.data_status = DataStatus.NEEDS_CHECK
    return event


def build_events(
    detail_payload: Dict[str, Any],
    sessions: List[Dict[str, Any]],
    program: Optional[DiscoveredProgram] = None,
    schedule_temporary_error: bool = False,
) -> List[Event]:
    """Build the concrete Events for a programme's available sessions.

    ``sessions`` are the per-date session rows from listScheduleByDate. When no
    session row exists (e.g. the programme is not yet on sale) a single Event
    is still emitted from programme-level data, with a conservative ticket
    status — so an announced programme is never silently dropped.
    """
    detail = parse_detail(detail_payload, program)
    detail_raw = _data(detail_payload)
    rows = sessions or [{}]
    events: List[Event] = []
    for row in rows:
        event = build_event_from_session(detail, detail_raw, row)
        if schedule_temporary_error:
            event.data_status = DataStatus.NEEDS_CHECK
        events.append(event)
    return events


def _post(path: str, params: Optional[Dict[str, Any]] = None, query: Optional[Dict[str, Any]] = None,
          timeout: int = 15) -> Dict[str, Any]:
    url = f"{BASE_URL}{path}"
    if query:
        url = f"{url}?{urlencode(query)}"
    body = urlencode({key: value for key, value in (params or {}).items() if value is not None}).encode()
    request = Request(url, data=body, headers=DEFAULT_HEADERS, method="POST")
    try:
        with urlopen(request, timeout=timeout, context=_ssl_context()) as response:
            if response.status != 200:
                raise XinghaiError(f"HTTP status {response.status} from {path}")
            return json.loads(response.read().decode("utf-8"))
    except XinghaiError:
        raise
    except Exception as exc:
        raise XinghaiError(f"request failed for {path}: {exc}") from exc


def fetch_discovery() -> Dict[str, Any]:
    return _post(DISCOVERY_PATH)


def fetch_detail(program_id: str) -> Dict[str, Any]:
    return _post(DETAIL_PATH, query={"programId": program_id})


def fetch_schedule_dates(program_id: str) -> ScheduleDates:
    try:
        return parse_schedule_dates(_post(SCHEDULE_DATES_PATH, query={"programId": program_id}))
    except XinghaiError as exc:
        if "temporarily busy" in str(exc):
            return ScheduleDates([], temporary_error=True)
        raise


def fetch_sessions(program_id: str, date_value: str) -> List[Dict[str, Any]]:
    return parse_sessions(_post(SCHEDULE_BY_DATE_PATH, query={"programId": program_id, "date": date_value}))


def crawl_program(program: DiscoveredProgram) -> List[Event]:
    """Full Program -> Events drill-down for one discovered programme.

    Queries the detail once, the schedule dates once, then one sessions call
    per date. Each date yields at least one Event. Read-only against the
    public API.
    """
    detail_payload = fetch_detail(program.program_id)
    detail = parse_detail(detail_payload, program)
    schedule_dates = fetch_schedule_dates(program.program_id)
    events: List[Event] = []
    dates = schedule_dates.dates or ([program.start_time] if program.start_time else [])
    for date_value in dates:
        day = _date_part(date_value)
        if not day:
            continue
        try:
            sessions = fetch_sessions(program.program_id, day)
        except XinghaiError:
            sessions = []
        events.extend(
            build_events(
                detail_payload,
                sessions,
                program=detail,
                schedule_temporary_error=schedule_dates.temporary_error,
            )
        )
    return events
