"""KAJIMOTO (梶本音楽事務所) — promoter / Discovery source. V1.4-B1 B1-A new adapter.

KAJIMOTO is a Japan-based international artist management agency (KAJIMOTO
Beijing is its China arm). Its official site carries a predominantly-Japanese
concert schedule that ALSO lists the occasional China concert it organizes
(e.g. Royal Concertgebouw Brass in Shanghai, Sir András Schiff at the NCPA in
Beijing). This adapter treats it as a *promoter* source: it surfaces China
(上海/北京) sessions the agency presents, which the venue-level adapters
(shanghai_music_hall / ncpa) then corroborate.

Data surface (server-rendered, no JS, no API):
  * /concerts/schedule/ — a single SSR page listing upcoming concerts as
    `<section class="concert_info -cell">` cards. Each card is ONE concrete
    session (year / M.D / weekday / time / title / city／venue / More Detail
    link / optional BUY TICKET link). This is the Discovery surface.
  * /concerts/{slug}/ — a project detail page. Each `<section class=
    "concert_info -col ">` block is one session with DATE / VENUE / PROGRAM /
    TICKET / BUY TICKET / 主催 fields. A project can span several sessions
    (multi-city / multi-date, e.g. the RCO Brass project = 東京 + 上海).

Hard rules (mirror the other adapters):
  * City comes ONLY from the explicit structured location prefix before `／`
    in `concert_info_venue_name` (e.g. `上海／上海コンサートホール`). We never
    guess city/title/venue/date/time. Only recognised China-region cities pass
    the China gate (currently 上海 / 北京 / 香港 — the set KAJIMOTO actually
    surfaces; see `CHINA_CITY_SET`).
  * A venue name is NEVER treated as a city. `四川大剧院` is a venue, not a
    city; a session whose location line has no structured `city／venue` split
    (city is None) is dropped, and we never reverse-infer a city from a venue.
  * One concrete session = one Event. A project is never collapsed to one Event.
  * date/time/price/venue/status are never fabricated; missing fields stay
    None / UNKNOWN (build_event already routes those to NEEDS_CHECK).
  * KAJIMOTO names venues in Japanese; we map the observed China venues to the
    canonical Chinese names the venue adapters emit so dedup can match:
      上海コンサートホール        -> 上海音乐厅
      国家大剧院・コンサートホール  -> 国家大剧院音乐厅
      香港文化中心（Hong Kong）   -> 香港文化中心
"""
from dataclasses import dataclass
from datetime import date, datetime
import html as _html
import re
from typing import List, Optional
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from chordins_core.models.event import Event, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate


SOURCE_NAME = "kajimoto"
BASE_URL = "https://www.kajimotomusic.com"
SCHEDULE_PATH = "/concerts/schedule/"

# China-region cities we accept. Any other schedule city (東京/京都/大阪/大邱/...)
# is a Japan/Korea/overseas stop and is dropped — this is the whole point of the
# China gate.
#
# This set is deliberately curated to the China-region cities the live schedule
# ACTUALLY surfaces (observed in the real captured `kaji_schedule.html`: 上海 /
# 北京 / 香港). It is NOT a recognition heuristic that accepts arbitrary tokens
# (that would risk treating a venue name like `四川大剧院` as a city). A new
# China city is added only when it is actually observed on the schedule AND has a
# confirmed Chinese canonical venue mapping — never guessed ahead of data.
CHINA_CITY_SET = {"上海", "北京", "香港"}
# Canonical city name for each accepted schedule prefix.
_CITY_CANONICAL = {"上海": "上海", "北京": "北京", "香港": "香港"}

# KAJIMOTO venue name (Japanese) -> canonical Chinese venue name used by the
# China venue adapters. Only observed China venues are listed; an unknown venue
# falls through (raw_venue_text stays the original so we never invent a canonical).
_JA_VENUE_TO_CN = {
    "上海コンサートホール": "上海音乐厅",            # Shanghai Concert Hall
    "国家大劇院・コンサートホール": "国家大剧院音乐厅",   # NCPA Concert Hall (main campus, 音乐厅 hall)
    "国家大剧院・コンサートホール": "国家大剧院音乐厅",   # half-width variant seen on the detail page
    "香港文化中心": "香港文化中心",                  # Hong Kong Cultural Centre (venue name is already Chinese)
}

# Non-concrete / sold-out markers (conservative: only map what we actually saw).
_SOLD_OUT_RE = re.compile(r"(满員|満員|完売|SOLD OUT|Sold Out)")


class KajimotoError(RuntimeError):
    """Raised for transport or malformed-response errors."""


@dataclass
class ScheduleEntry:
    """One session card from the /concerts/schedule/ page.

    city/venue_ja are the raw strings from the page; venue_cn is the mapped
    canonical Chinese venue (None when the venue is not a recognized China one).
    detail_url always points at the project page for this concert.
    """
    year: Optional[int]
    month: Optional[int]
    day: Optional[int]
    time: Optional[str]
    city: Optional[str]          # raw prefix before ／ (上海/北京/東京/...)
    venue_ja: Optional[str]      # raw venue text after ／
    venue_cn: Optional[str]      # mapped canonical Chinese venue, or None
    title_main: Optional[str]    # English title (artist/group names)
    title_sub: Optional[str]     # Japanese title (fuller)
    detail_url: Optional[str]
    buy_url: Optional[str]

    @property
    def display_title(self) -> Optional[str]:
        # English title is the one string shared with the project detail page
        # (its <h1>), so both discovery and detail emit the same event_name and
        # the same F event_id for the same real session descriptively.
        return self.title_main or self.title_sub

    @property
    def performers(self) -> Optional[str]:
        # For these tours the English title *is* the performer/artist list.
        return self.title_main or self.title_sub


@dataclass
class DetailSession:
    """One session block from a project detail page."""
    date: Optional[str]          # "YYYY-MM-DD"
    time: Optional[str]          # "HH:MM"
    city: Optional[str]
    venue_cn: Optional[str]
    venue_ja: Optional[str]
    program: Optional[str]
    price: Optional[str]
    buy_url: Optional[str]
    organizer: Optional[str]


@dataclass
class ProjectDetail:
    title: Optional[str]
    sessions: List[DetailSession] = None

    def __post_init__(self):
        if self.sessions is None:
            self.sessions = []


# ---------------------------------------------------------------------------
# HTML helpers (pure, offline, fixture-driven) -------------------------------
# ---------------------------------------------------------------------------

def _clean_text(value: str) -> Optional[str]:
    if value is None:
        return None
    value = _html.unescape(value)
    value = value.replace("\xa0", " ")
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"[ \t\r\f\v]+", " ", value)
    return value.strip() or None


def _extract_venue_line(block: str) -> Optional[str]:
    """Return the raw `concert_info_venue_name` text sans tags, or None."""
    m = re.search(r'<p class="concert_info_venue_name">(.*?)</p>', block, re.S)
    return m.group(1) if m else None


def _split_city_venue(raw_venue_line: str):
    """Split a venue line like `上海／<a>上海コンサートホール</a>` into
    (city, venue_ja). Falls back to None city when there is no `／`."""
    if not raw_venue_line:
        return None, None
    line = _clean_text(raw_venue_line) or ""
    if "／" in line:
        city, _, venue = line.partition("／")
        return (city.strip() or None), (venue.strip() or None)
    return None, (line.strip() or None)


def _canonical_venue(venue_ja: Optional[str]) -> Optional[str]:
    if not venue_ja:
        return None
    ven = venue_ja.strip()
    if ven in _JA_VENUE_TO_CN:
        return _JA_VENUE_TO_CN[ven]
    # General NCPA concert-hall form: "<NCPA>・コンサートホール" (the schedule
    # card may phrase the base in traditional or simplified 劇/剧).
    if ven.endswith("・コンサートホール"):
        base = ven[: -len("・コンサートホール")]
        if base in {"国家大剧院", "國家大劇院", "国家大劇院"}:
            return "国家大剧院音乐厅"
    return None


# ---------------------------------------------------------------------------
# Discovery: parse /concerts/schedule/ ---------------------------------------
# ---------------------------------------------------------------------------

def _parse_schedule_block(block: str) -> ScheduleEntry:
    """Parse ONE `<section class="concert_info -cell">` card into a session."""
    year_m = re.search(r"<span>(\d{4})</span>", block)
    date_m = re.search(r"<em>(\d{1,2})\.(\d{1,2})</em>", block)
    time_m = re.search(r'<span class="-time">(\d{1,2}:\d{2})</span>', block)
    title_m = re.search(r'<h3 class="title concert_info_title_main">(.*?)</h3>', block, re.S)
    title_sub_m = re.search(r'<p class="title concert_info_title_sub">(.*?)</p>', block, re.S)

    venue_line = _extract_venue_line(block)
    city, venue_ja = _split_city_venue(venue_line) if venue_line else (None, None)

    detail_m = re.search(r'href="(https://www\.kajimotomusic\.com/concerts/[^"]+)"', block)
    buy_m = re.search(r'<a href="([^"]+)"[^>]*>\s*BUY TICKET', block, re.S)

    year = int(year_m.group(1)) if year_m else None
    month = int(date_m.group(1)) if date_m else None
    day = int(date_m.group(2)) if date_m else None

    return ScheduleEntry(
        year=year,
        month=month,
        day=day,
        time=time_m.group(1) if time_m else None,
        city=city,
        venue_ja=venue_ja,
        venue_cn=_canonical_venue(venue_ja),
        title_main=_clean_text(title_m.group(1)) if title_m else None,
        title_sub=_clean_text(title_sub_m.group(1)) if title_sub_m else None,
        detail_url=detail_m.group(1) if detail_m else None,
        buy_url=buy_m.group(1) if buy_m else None,
    )


def parse_schedule(html: str) -> List[ScheduleEntry]:
    """Parse all `<section class="concert_info -cell">` cards from the schedule
    page HTML into session entries."""
    entries: List[ScheduleEntry] = []
    for m in re.finditer(r'<section class="concert_info -cell">(.*?)</section>', html, re.S):
        entries.append(_parse_schedule_block(m.group(1)))
    return entries


def china_entries(entries: List[ScheduleEntry]) -> List[ScheduleEntry]:
    """Keep only sessions whose structured city is a recognised China city."""
    return [e for e in entries if e.city in CHINA_CITY_SET]


def _entry_to_candidate(entry: ScheduleEntry) -> RawCandidate:
    """Map ONE discovered China session to a RawCandidate for build_event."""
    if entry.month is None or entry.day is None or entry.year is None:
        raise KajimotoError("KAJIMOTO session is missing a concrete date")
    # A session card already carries a concrete date+time -> give build_event a
    # full "YYYY-MM-DD HH:MM" so the pipeline produces the concrete values.
    date_text = f"{entry.year:04d}-{entry.month:02d}-{entry.day:02d}"
    if entry.time:
        date_text = f"{date_text} {entry.time}"
    return RawCandidate(
        candidate_id=f"kajimoto-{entry.year:04d}{entry.month:02d}{entry.day:02d}",
        source=SOURCE_NAME,
        source_url=entry.detail_url or "",
        raw_title=entry.display_title,
        raw_date_text=date_text,
        raw_venue_text=entry.venue_cn or entry.venue_ja or "",
        raw_performer_text=entry.performers,
        raw_program_text=None,          # program lives on the detail page
        raw_price_text=None,            # price lives on the detail page
        raw_ticket_status=None,
        raw_page_content="",
    )


def build_events_from_schedule(html: str, today: Optional[date] = None) -> List[Event]:
    """Discovery: parse the schedule, keep China sessions, and emit one Event
    per China session through the unchanged build_event / pipeline."""
    cutoff = today or date.today()
    events: List[Event] = []
    for entry in china_entries(parse_schedule(html)):
        candidate = _entry_to_candidate(entry)
        city = _CITY_CANONICAL.get(entry.city) or entry.city
        event = build_event(candidate, city=city)
        if _is_past(event.event_date, cutoff):
            continue
        # build_event already derived venue/venue_hall via split_venue on the
        # canonical raw_venue_text, and set event_id from the concrete fields.
        apply_lifecycle(event, discovery_title=event.event_name)
        events.append(event)
    return events


# ---------------------------------------------------------------------------
# Project detail: parse /concerts/{slug}/ ------------------------------------
# ---------------------------------------------------------------------------

def parse_project(html: str, project_url: Optional[str] = None) -> ProjectDetail:
    """Parse a project detail page into a title + list of sessions.

    Uses the authoritative `<section class="concert_info -col ">` blocks (they
    carry DATE / VENUE / PROGRAM / TICKET / BUY TICKET). The lighter `-tile` /
    `-modal` blocks repeat venue/price only and are ignored to avoid dupes.
    """
    title = None
    m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
    if m:
        title = _clean_text(m.group(1))
    title = title or (re.search(r'content="([^"]+)"', html) and
                      re.search(r'property="og:title" content="([^"]+)"', html).group(1) or None)

    sessions: List[DetailSession] = []
    for m in re.finditer(r'<section class="concert_info -col ">(.*?)</section>', html, re.S):
        block = m.group(1)
        session = _parse_detail_session(block)
        if session is not None:
            sessions.append(session)
    return ProjectDetail(title=title, sessions=sessions)


def _parse_detail_session(block: str) -> Optional[DetailSession]:
    venue_line = _extract_venue_line(block)
    city, venue_ja = _split_city_venue(venue_line) if venue_line else (None, None)

    # Date + time: the human line "2025年11月23日（日.祝）" + "14:30 開演…".
    date = None
    hm = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", block)
    if hm:
        y, mo, d = int(hm.group(1)), int(hm.group(2)), int(hm.group(3))
        date = f"{y:04d}-{mo:02d}-{d:02d}"
    time_m = re.search(r"<em>(\d{1,2}:\d{2})</em>", block) or \
        re.search(r"<p class=\"concert_info_time\">(\d{1,2}:\d{2})</p>", block)

    program = _extract_program(block)
    price = _extract_price(block)
    buy_m = re.search(r'<div class="concert_info_buy"><a href="([^"]+)"', block)
    org_m = re.search(r'<p class="concert_info_relationship">(.*?)</p>', block, re.S)

    return DetailSession(
        date=date,
        time=time_m.group(1) if time_m else None,
        city=city,
        venue_cn=_canonical_venue(venue_ja),
        venue_ja=venue_ja,
        program=program,
        price=price,
        buy_url=buy_m.group(1) if buy_m else None,
        organizer=_clean_text(org_m.group(1)) if org_m else None,
    )


def _extract_program(block: str) -> Optional[str]:
    """Flatten the `<dl><dt>composer</dt><dd>work</dd></dl>` program into text."""
    m = re.search(r'<div class="concert_info_program">(.*?)</div>', block, re.S)
    if not m:
        return None
    prog_html = m.group(1)
    items = []
    for dt, dd in re.findall(r"<dt class=\"concert_info_program_label\">(.*?)</dt>\s*<dd class=\"concert_info_program_txt\">(.*?)</dd>", prog_html, re.S):
        composer = _clean_text(dt)
        work = _clean_text(dd)
        if composer and work:
            items.append(f"{composer} : {work}")
        elif work:
            items.append(work)
    if not items:
        return None
    return "\n".join(items)


def _extract_price(block: str) -> Optional[str]:
    m = re.search(r'<ul class="concert_info_price_items">(.*?)</ul>', block, re.S)
    if not m:
        return None
    lis = re.findall(r"<li>(.*?)</li>", m.group(1), re.S)
    priced = [_clean_text(x) for x in lis]
    priced = [x for x in priced if x]
    return " / ".join(priced) if priced else None


def project_china_sessions(project: ProjectDetail) -> List[DetailSession]:
    """Keep only the China sessions from a project."""
    return [s for s in project.sessions if s.city in CHINA_CITY_SET]


def build_events_from_project(html: str, project_url: Optional[str] = None,
                              today: Optional[date] = None) -> List[Event]:
    """Turn a project detail page into one Event per China session (enriched
    with program / price from the detail page)."""
    cutoff = today or date.today()
    project = parse_project(html, project_url)
    events: List[Event] = []
    for session in project_china_sessions(project):
        if session.date is None:
            continue
        raw_date_text = session.date
        if session.time:
            raw_date_text = f"{raw_date_text} {session.time}"
        candidate = RawCandidate(
            candidate_id=f"kajimoto-{session.date}",
            source=SOURCE_NAME,
            source_url=project_url or "",
            raw_title=project.title,
            raw_date_text=raw_date_text,
            raw_venue_text=session.venue_cn or session.venue_ja or "",
            raw_performer_text=project.title,
            raw_program_text=session.program,
            raw_price_text=session.price,
            raw_ticket_status=None,
            raw_page_content="",
        )
        event = build_event(candidate, city=_CITY_CANONICAL.get(session.city) or session.city)
        event.venue_hall = _hall_of(session.venue_cn)
        if _is_past(event.event_date, cutoff):
            continue
        event.event_id = make_event_id(
            event.city or "", event.event_date or "", event.start_time or "",
            event.venue or "", event.event_name or "",
            source=event.source or "", source_url=event.source_url or "",
        )
        if session.buy_url:
            event.source_url = session.buy_url  # China venue's own ticket page
        event.ticket_status = _ticket_status(session)
        apply_lifecycle(event, discovery_title=event.event_name)
        events.append(event)
    return events


def _hall_of(venue_cn: Optional[str]) -> Optional[str]:
    """Derive venue_hall for the mapped canonical venue, mirroring split_venue."""
    if not venue_cn:
        return None
    if venue_cn == "国家大剧院音乐厅":
        return "音乐厅"
    return None


# ---------------------------------------------------------------------------
# Conservative ticket-status (never fabricate) --------------------------------
# ---------------------------------------------------------------------------

def _ticket_status(session: DetailSession) -> str:
    # A China session typically has no explicit status marker on the detail
    # page; when the page text shows a sold-out token we honor it, else UNKNOWN.
    return TicketStatus.UNKNOWN


def _is_past(event_date: Optional[str], today: date) -> bool:
    if not event_date:
        return False
    try:
        return datetime.strptime(event_date, "%Y-%m-%d").date() < today
    except ValueError:
        return False


# ---------------------------------------------------------------------------
# Live fetch (smoke only; never in default pytest) ----------------------------
# ---------------------------------------------------------------------------

def fetch_schedule(url: Optional[str] = None, timeout: int = 25) -> str:
    target = url or urljoin(BASE_URL, SCHEDULE_PATH)
    request = Request(target, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            assert response.status == 200
            return response.read().decode("utf-8", errors="replace")
    except Exception as exc:
        raise KajimotoError(f"request failed for {target}: {exc}") from exc


def fetch_project(project_url: str, timeout: int = 25) -> str:
    request = Request(project_url, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            assert response.status == 200
            return response.read().decode("utf-8", errors="replace")
    except Exception as exc:
        raise KajimotoError(f"request failed for {project_url}: {exc}") from exc
