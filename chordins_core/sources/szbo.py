"""深圳滨海艺术中心 SZBO (Shenzhen Bay Performing Arts Center) official adapter.

SZBO (www.szbo.com.cn) is a jQuery SSR venue site on the 0368/票务通
(piaowutong) white-label ticketing platform. The ticketing backend is an
ASP.NET ``MService.asmx`` service bound to orgid=112 (this venue's own
instance) and exposes a structured, server-side JSON calendar that the site's
own JS consumes directly:

  * ``GetCalendarTicket({year, month})`` -> ``{errcode, errmsg, tickets:[...]}``
    — every performance that month: ``{day, week, time, hall, category, name,
    link}`` (link = ``/piao/4/<ticketId>.html``). This is the FULL venue
    calendar (Discovery), with the venue's own ``category`` label.
  * ``GetStrPriceInfoByTicketId({ticketId})`` -> a JSON array; EACH element is
    ONE concrete performance session: ``[sessionId, "2026年11月1日（周日）20:00",
    ..., isoDate, ...]`` (index 0 = seat/session id, index 1 = the authoritative
    Chinese date+time, index 7 = iso date).
  * ``GetPricesByPriceInfoId({priceInfoId: sessionId})`` -> ``{prices:[{pricedesc,
    price, issale, stocknum,...}], ...}`` — real face prices + on-sale flag.

Verified live 2026-10-14:
  * identity: homepage <title>深圳滨海艺术中心官网</title>; context.js sets
    F_JsOrgId=112, F_JsOrgName=深圳滨海艺术中心官网, ICP-run 0368 platform.
    The site is served over plain HTTP; https://www.szbo.com.cn presents a
    certificate for ``*.epiao.cn`` (hostname mismatch) so we fetch over HTTP
    exactly as the site itself does — no TLS option is disabled anywhere.
  * Discovery is COMPLETE over the month calendar (GetCalendarTicket returns
    every dated, ticketed item); months beyond the published horizon return an
    empty listcation. The venue's own category is the classical boundary:
    ``音乐会`` (concert) is kept; 歌剧/音乐剧, 舞蹈/芭蕾, 话剧/舞台剧, 演唱会,
    其他演出 and synthetic entries (会员日 member vouchers, 【测试】test items,
    投洽会 summit registration) are excluded by category AND by the session
    date gate (see below).
  * One Event = one dated session (one ``GetStrPriceInfoByTicketId`` row). A
    multi-date production (e.g. a musical running many days) yields one Event
    per day — never collapsed.
  * Sessions whose authoritative date field (index 1) is NOT a real
    ``YYYY年M月D日`` date are dropped: the (测试) test item and the 会员日 /
    summit voucher rows carry a name in that field and must not become a
    confirmed future activity.
  * ticket_status comes from the real price rows: if the session exposes at
    least one price with issale="1" (a sellable face price with stock), the
    event is ON_SALE. That is explicit sellable-price evidence, not merely a
    buy button. ticket_price = the joined face prices (e.g. 380/280/180/50.01).
  * music_scope is ALWAYS the frozen classify() verdict; never forced. Classic
    solo/orchestral recitals that the precision-first classifier returns None
    for (e.g. 姚珏与香港弦乐团, 维也纳新年交响) stay NEEDS_CHECK honestly.

Discovery/past: only future sessions are surfaced; the past filter is applied
on the parsed session iso date.
"""
import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import List, Optional
from urllib.request import Request, urlopen

from chordins_core.models.event import Event, MusicScope, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate

SOURCE_NAME = "szbo"
BASE_URL = "http://www.szbo.com.cn"
SERVICE_URL = f"{BASE_URL}/MService.asmx"
# Canonical venue/hall identity pinned at the Adapter layer. split_venue has no
# 深圳滨海艺术中心 hall map, so we split the venue/hall ourselves (like szdjy).
CANONICAL_VENUE = "深圳滨海艺术中心"
CITY = "深圳"
# orgid/siteid from the venue's own context.js (evidence, not guessed).
ORGID = 112
SITEID = 57

# A bounded month horizon for discovery. The calendar returns empty once past
# the published horizon (observed: 2027-02+ empty when crawled 2026-10-14).
_MONTH_HORIZON = 10


class SzboError(RuntimeError):
    """Raised for transport, HTTP, or non-recoverable parse errors."""


@dataclass
class CalendarEntry:
    """One ticketed production listed on a month's calendar."""
    ticket_id: str
    name: str
    category: str
    hall: str
    day: str
    week: str
    time: Optional[str]
    link: str


@dataclass
class Session:
    """One concrete dated performance session of a production."""
    ticket_id: str
    session_id: str
    date_display: str          # "2026年11月1日（周日）20:00"
    event_date: Optional[str]  # YYYY-MM-DD, from date_display
    start_time: Optional[str]  # HH:MM
    price_text: Optional[str] = None
    ticket_status: str = TicketStatus.UNKNOWN


# ---------------------------------------------------------------------------
# HTTP -----------------------------------------------------------------------
# ---------------------------------------------------------------------------

def _post_jsondata(path: str, obj: dict, timeout: int = 30) -> str:
    """POST an ASMX method with a plain JSON object body (with jsondata where
    the method's signature takes a single ``jsondata`` string)."""
    payload = json.dumps(obj).encode("utf-8")
    request = Request(
        SERVICE_URL + path,
        data=payload,
        headers={
            "User-Agent": "Chordins-Event-Crawler/1.0",
            "Content-Type": "application/json; charset=utf-8",
            "X-Requested-With": "XMLHttpRequest",
        },
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise SzboError(f"HTTP {response.status} for {path}")
            return response.read().decode("utf-8", "replace")
    except SzboError:
        raise
    except Exception as exc:
        raise SzboError(f"request failed for {path}: {exc}") from exc


def _decode_d(body: str):
    """Unwrap the ASMX ``{"d": "<json>"}`` envelope (or return the parsed JSON)."""
    try:
        outer = json.loads(body)
    except Exception as exc:
        raise SzboError(f"bad ASMX envelope: {exc}") from exc
    inner = outer.get("d")
    if isinstance(inner, str):
        try:
            return json.loads(inner)
        except Exception as exc:
            raise SzboError(f"bad d payload: {exc}: {inner[:120]}") from exc
    return inner


def fetch_calendar(year: int, month: int, timeout: int = 30) -> str:
    return _post_jsondata("/GetCalendarTicket", {"year": year, "month": month}, timeout)


def fetch_sessions(ticket_id: str, timeout: int = 30) -> str:
    return _post_jsondata("/GetStrPriceInfoByTicketId", {"ticketId": int(ticket_id)}, timeout)


def fetch_prices(session_id: str, timeout: int = 30) -> str:
    return _post_jsondata("/GetPricesByPriceInfoId", {"priceInfoId": int(session_id)}, timeout)


# ---------------------------------------------------------------------------
# Calendar parsing (Discovery) ------------------------------------------------
# ---------------------------------------------------------------------------

# /piao/4/24255.html -> 24255
_LINK_ID_RE = re.compile(r"/piao/4/(\d+)\.html")


def parse_calendar(body: str) -> List[CalendarEntry]:
    """Parse a GetCalendarTicket response into CalendarEntry rows.

    Keeps every ticket (all categories); the classical filter (category==音乐会)
    is applied separately in :func:`discover` so this parser is a pure mirror of
    the calendar surface (and tests can assert the exclusion boundary)."""
    data = _decode_d(body)
    tickets = data.get("tickets") or []
    out: List[CalendarEntry] = []
    for t in tickets:
        link = t.get("link") or ""
        m = _LINK_ID_RE.search(link)
        if not m:
            continue
        out.append(CalendarEntry(
            ticket_id=m.group(1),
            name=(t.get("name") or "").strip(),
            category=(t.get("category") or "").strip(),
            hall=(t.get("hall") or "").strip(),
            day=(t.get("day") or "").strip(),
            week=(t.get("week") or "").strip(),
            time=(t.get("time") or "").strip() or None,
            link=link,
        ))
    return out


def _months_until(y0: int, m0: int, n: int):
    """(year, month) pairs for the next n months starting at (y0, m0)."""
    out = []
    y, m = y0, m0
    for _ in range(n):
        out.append((y, m))
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def discover(calendar_fetch=None, today: Optional[date] = None) -> List[CalendarEntry]:
    """Enumerate the venue's classical (音乐会) calendar from ``today`` onward.

    Returns the DISTINCT concert productions (CalendarEntry) for the bounded
    horizon. Fetching is injectable for offline tests (defaults to live
    fetch_calendar); a per-month callback returning the raw body is used so the
    smoke can reuse the same seam with real network + pacing."""
    fetch = calendar_fetch or fetch_calendar
    cutoff = today or date.today()
    out: List[CalendarEntry] = []
    seen = set()
    for y, m in _months_until(cutoff.year, cutoff.month, _MONTH_HORIZON):
        try:
            body = fetch(y, m)
        except SzboError:
            # a single month's calendar failing must not kill discovery
            continue
        for entry in parse_calendar(body):
            # classical boundary = the venue's own 音乐会 (concert) category.
            if entry.category != "音乐会":
                continue
            if entry.ticket_id in seen:
                continue
            seen.add(entry.ticket_id)
            out.append(entry)
    out.sort(key=lambda e: (e.name, e.ticket_id))
    return out


# ---------------------------------------------------------------------------
# Session parsing -------------------------------------------------------------
# ---------------------------------------------------------------------------

# "2026年11月1日（周日）20:00" -> (2026-11-01, 20:00); also bare date w/o time.
_SESSION_DATE_RE = re.compile(
    r"(20\d{2})年(\d{1,2})月(\d{1,2})日(?:（[^）]*）)?\s*(?:(\d{1,2}:\d{2}))?"
)


def _parse_session_date(date_display: str):
    """Return (YYYY-MM-DD, HH:MM) from the authoritative session date field.

    Returns (None, None) when the field is NOT a real dated performance (test /
    member-summit rows put a name here, e.g. ``（测试）杨艺可钢琴独奏音乐会``)."""
    m = _SESSION_DATE_RE.match((date_display or "").strip())
    if not m:
        return None, None
    year, month, day, time_ = m.groups()
    try:
        d = datetime(int(year), int(month), int(day))
    except ValueError:
        return None, None
    return f"{d.year:04d}-{d.month:02d}-{d.day:02d}", time_


def parse_sessions(body: str, ticket_id: str) -> List[Session]:
    """Parse GetStrPriceInfoByTicketId -> one Session per dated row.

    A row whose authoritative date field (index 1) is not a real date is
    dropped (test/member-summit rows carry a name there). row[0] is the seat/
    session id used for the price query."""
    data = _decode_d(body)
    out: List[Session] = []
    if not isinstance(data, list):
        raise SzboError(f"unexpected session payload: {body[:120]}")
    for row in data:
        if not isinstance(row, list) or not row:
            continue
        session_id = str(row[0])
        date_display = str(row[1]) if len(row) > 1 and row[1] else ""
        event_date, start_time = _parse_session_date(date_display)
        if not event_date:
            continue
        out.append(Session(
            ticket_id=ticket_id,
            session_id=session_id,
            date_display=date_display,
            event_date=event_date,
            start_time=start_time,
        ))
    out.sort(key=lambda s: (s.event_date, s.start_time or ""))
    return out


# ---------------------------------------------------------------------------
# Price / status parsing ------------------------------------------------------
# ---------------------------------------------------------------------------

def parse_prices(body: str) -> (Optional[str], str):
    """Parse GetPricesByPriceInfoId -> (ticket_price, ticket_status).

    ticket_price joins the real face prices (e.g. 380/280/180/50.01).
    ticket_status = ON_SALE when at least one price row is sellable
    (issale == "1" with a real face price) — explicit sellable-price evidence,
    not a buy button. If no sellable price rows exist the event is NOT_ON_SALE
    (未开票 / not yet issued); a missing/empty prices array -> UNKNOWN."""
    data = _decode_d(body)
    prices = data.get("prices") or []
    face = []
    any_sellable = False
    for p in prices:
        pricedesc = str(p.get("pricedesc") or "").strip()
        price = str(p.get("price") or "").strip()
        issale = str(p.get("issale") or "0").strip()
        if price and price != "0":
            face.append(price)
        if issale == "1" and price and price != "0":
            any_sellable = True
    price_text = "/".join(face) or None
    if not prices:
        return price_text, TicketStatus.UNKNOWN
    if any_sellable:
        return price_text, TicketStatus.ON_SALE
    return price_text, TicketStatus.NOT_ON_SALE


# ---------------------------------------------------------------------------
# Event building (frozen build_event/classify/validate path) -------------------
# ---------------------------------------------------------------------------

def _hall(entry: CalendarEntry) -> Optional[str]:
    """Hall = calendar hall text minus the canonical venue prefix."""
    text = (entry.hall or "").strip()
    if text == CANONICAL_VENUE:
        return None
    if text.startswith(CANONICAL_VENUE):
        return re.sub(r"\s+", " ", text[len(CANONICAL_VENUE):]).strip() or None
    return None


def _is_past(event_date: Optional[str], today: date) -> bool:
    if not event_date:
        return False
    try:
        return datetime.strptime(event_date, "%Y-%m-%d").date() < today
    except ValueError:
        return False


def _build_from(entry: CalendarEntry, session: Session, today: Optional[date] = None) -> Optional[Event]:
    """Build one Event for one dated session (one session = one Event)."""
    cutoff = today or date.today()
    if _is_past(session.event_date, cutoff):
        return None

    source_url = f"{BASE_URL}/piao/4/{entry.ticket_id}.html"
    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=source_url,
        raw_title=entry.name or session.date_display,
        # Pre-normalised ISO so the frozen build_event date parser (which reads
        # YYYY-MM-DD / YYYY/MM/DD) picks up the date+time — same seam as SZDJY.
        raw_date_text=f"{session.event_date} {session.start_time or ''}".strip(),
        raw_venue_text=CANONICAL_VENUE,      # pin canonical venue through build_event
        raw_performer_text=entry.name or "",
        raw_program_text=entry.name or "",
        raw_price_text=session.price_text,
        raw_ticket_status=None,              # status handled explicitly below
        raw_page_content="",
    )
    event = build_event(candidate, city=CITY)

    # Adapter-layer venue identity (split_venue has no 深圳滨海 hall map).
    event.venue = CANONICAL_VENUE
    event.venue_hall = _hall(entry)
    # program: keep the calendar title (rich with artist/season context) for the
    # classifier and dedup; do not fabricate a work list.
    event.program = entry.name or None

    # Honest price + status from the real price rows.
    event.ticket_price = session.price_text or None
    event.ticket_status = session.ticket_status

    # Re-derive the fingerprint on the FINAL fields (same pattern as GSO/SZSO).
    event.event_id = make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
        source=event.source or "", source_url=event.source_url or "",
    )
    validate(event)
    apply_lifecycle(event, discovery_title=event.event_name)
    return event


def build_events(entry: CalendarEntry, sessions_body: str, prices_fetch=None,
                 today: Optional[date] = None) -> List[Event]:
    """Build Events for a production: one per dated future session.

    ``prices_fetch(session_id)->body`` is injectable for offline tests (defaults
    to live fetch_prices)."""
    fetch_price = prices_fetch or fetch_prices
    out: List[Event] = []
    for session in parse_sessions(sessions_body, entry.ticket_id):
        try:
            pb = fetch_price(session.session_id)
            session.price_text, session.ticket_status = parse_prices(pb)
        except SzboError:
            # price fetch failure -> keep date but leave status UNKNOWN/None
            session.price_text = None
            session.ticket_status = TicketStatus.UNKNOWN
        event = _build_from(entry, session, today)
        if event:
            out.append(event)
    return out


def crawl(calendar_fetch=None, sessions_fetch=None, prices_fetch=None,
          today: Optional[date] = None) -> List[Event]:
    """Discover upcoming 音乐会 productions and build one Event per session.

    All three fetchers are injectable for offline tests; defaults are live."""
    fetch_sess = sessions_fetch or fetch_sessions
    fetch_price = prices_fetch or fetch_prices
    events: List[Event] = []
    for entry in discover(calendar_fetch, today=today):
        try:
            sb = fetch_sess(entry.ticket_id)
        except SzboError:
            continue
        events.extend(build_events(entry, sb, prices_fetch=fetch_price, today=today))
    return events
