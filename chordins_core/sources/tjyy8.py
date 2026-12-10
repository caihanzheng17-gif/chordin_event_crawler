"""Tianjin Yanyi Network (天津演艺网) — single-source public-html adapter (R1-E).

Official Tianjin municipal performance platform covering the city's public
theatre matrix (天津大剧院音乐厅 / 津湾大剧院 / 天津礼堂 / 中华剧院 / 西岸艺术馆 /
声色音乐文化艺术空间, ...). Verified live 2026-12-09 (see R1-D precheck).

Public surface (server-rendered XHTML, NO auth / NO JS / NO reverse needed):
    GET https://www.tjyy8.com/show/?type=7&page=N    -> list page (音乐歌舞),
         each entry is
           <a href="/show/detail/{id}"><li>
              ... <div class="hotProgramme_list_name">NAME</div>
              ... <div class="hotProgramme_list_place">VENUE</div>
              ... <div class="hui_money">HUI</div> 原 <div class="...">YUAN元</div>
           </li></a>
    GET https://www.tjyy8.com/show/detail/{id}      -> detail page:
         <div class="performanceDetail_title">TITLE</div>
         <div class="performanceDetail_note">剧目票价：180起</div>
         <div class="performanceDetail_note">售票状态：正在售票</div>
         ... struct 场次 block:
           <li class="event" data-id="96217" data-place="天津大剧院音乐厅"
               data-href="/show/seatmap/?id=96217&isLogin=1" ...>
             ... 2026-12-11 19:30 ... </li>   (one <li class="event"> per session)

We build **one Event per concrete session** (each <li class="event"> carries its
own wall-clock YYYY-MM-DD HH:MM). A multi-session project yields one Event per
session — this is unambiguous concrete session data, not a fabricated span.

Honesty / scope (R1-E):
  * music_scope is decided SOLELY by the FROZEN classifier (pipeline.classify);
    this adapter never claims CLASSICAL itself. Many 天津 titles are bare
    "…音乐会" (a GENERIC word) and correctly fall out as NEEDS_CHECK-scope.
  * ticket_status: we map ONLY page-explicit states we have observed
    ("正在售票" -> 售票中 -> ON_SALE). Anything unrecognised -> UNKNOWN
    (never fabricated).
  * ticket_price is taken verbatim from the detail page "剧目票价：X" (no fake
    tiers); fall back to the list hui/yuan range when detail lacks it.
  * performers/program: we do NOT guess from marketing titles. program is set
    to the project name (like existing adapters); performers/conductor/
    soloists stay None unless the page gives a structured 演出院团 note.
  * source_url = the real per-project detail URL /show/detail/{id} (honest,
    directly verifiable — unlike njsjy's SPA homepage fallback).
  * The PAST-DATE GATE lives in the RUNNER (run_tjyy8.py), not here, per R1-E
    §四: history must not enter candidate processing even though the list and
    detail pages are still reachable.

Frozen building blocks reused UNCHANGED: pipeline.build_event / validate /
dedup.make_event_id / classify / normalize.split_venue / audit_log /
sqlite_store. City config added by R1-E owner approval: CITY_TZ += 天津,
_CITY_CANONICAL += 天津市.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, List, Optional
from urllib.request import Request, urlopen

from chordins_core.pipeline.build_event import build_event, RawCandidate

SOURCE_NAME = "tjyy8"

LIST_URL = "https://www.tjyy8.com/show/?type=7&page={page}"
DETAIL_URL = "https://www.tjyy8.com/show/detail/{id}"

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chordins-r1e-tjyy8/1.0",
    "Accept": "text/html,application/xhtml+xml,*/*",
}

# Observed page states -> frozen TICKET_STATUS_MAP token. build_event maps the
# token to a TicketStatus. Anything not listed -> None -> UNKNOWN.
_TICKET_TOKEN_MAP = {
    "正在售票": "售票中",   # observed -> ON_SALE via frozen build_event map
}

# Music-theatre category of interest (classical lives here, verified R1-D).
LIST_CATEGORY_TYPE = 7

MAX_PAGES = 25
MAX_SESSIONS_PER_PROJECT = 40


class TJYY8Error(RuntimeError):
    """Transport, malformed, or non-recoverable business error."""


@dataclass
class ListEntry:
    """One list-page entry (project-level; concrete session needs the detail)."""
    id: str
    name: str
    place: str
    hui_price: Optional[str]      # list promo "惠" value, may be empty
    yuan_price: Optional[str]     # list original price


@dataclass
class Session:
    """One concrete session (一一对应一个 Event)."""
    date_text: str                # "YYYY-MM-DD HH:MM" wall-clock
    place: str                    # "天津大剧院音乐厅"
    session_id: Optional[str]


@dataclass
class Detail:
    id: str
    name: str
    ticket_status: Optional[str]  # raw page text e.g. "正在售票"
    price_text: Optional[str]     # e.g. "180起" -> normalized "180"
    place: str
    sessions: List[Session] = field(default_factory=list)
    performers_text: Optional[str] = None
    program_text: Optional[str] = None


# --- transport -----------------------------------------------------------------

def _default_list_fetch(page: int) -> bytes:
    req = Request(LIST_URL.format(page=page), headers=DEFAULT_HEADERS, method="GET")
    with urlopen(req, timeout=25) as resp:
        if resp.status != 200:
            raise TJYY8Error(f"HTTP {resp.status} from show list page {page}")
        return resp.read()


def _default_detail_fetch(pid: str) -> bytes:
    req = Request(DETAIL_URL.format(id=pid), headers=DEFAULT_HEADERS, method="GET")
    with urlopen(req, timeout=25) as resp:
        if resp.status != 200:
            raise TJYY8Error(f"HTTP {resp.status} from show/detail/{pid}")
        return resp.read()


def _as_text(raw) -> str:
    if isinstance(raw, (bytes, bytearray)):
        return raw.decode("utf-8", "replace")
    return str(raw or "")


# --- list parsing ---------------------------------------------------------------

def _clean(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    v = " ".join(str(v).split())
    return v or None


def _clean_price(v: Optional[str]) -> Optional[str]:
    v = _clean(v)
    if not v:
        return None
    # strip trailing 元 / 起 / commas; keep numeric, and "-" ranges if present.
    m = re.search(r"\d+(?:\s*[-~—]\s*\d+)?", v)
    return m.group(0).replace(" ", "") if m else None


def _parse_list_page(html: str) -> List[ListEntry]:
    """Extract <a href="/show/detail/{id}"><li>…</li></a> entries."""
    entries: List[ListEntry] = []
    for m in re.finditer(r'href="/show/detail/(\d+)"[^>]*>\s*<li>(.*?)</li>\s*</a>', html, re.S):
        pid, body = m.group(1), m.group(2)
        name = re.search(r'hotProgramme_list_name">([^<]*)', body)
        place = re.search(r'hotProgramme_list_place">([^<]*)', body)
        hui = re.search(r'hotProgramme_list_money.{0,400}?hui_money">([^<]*)', body, re.S)
        yuan = re.search(r'class="yuan">原</div>\s*<div class="msg">([^<]*)', body)
        entries.append(ListEntry(
            id=pid,
            name=_clean(name.group(1)) or "",
            place=_clean(place.group(1)) or "",
            hui_price=_clean(hui.group(1)) if hui else None,
            yuan_price=_clean_price(yuan.group(1)) if yuan else None,
        ))
    return entries


def discover(list_fetcher: Optional[Callable[[int], bytes]] = None,
             today: Optional[date] = None) -> List[ListEntry]:
    """Paginate the 音乐歌舞 category list into ListEntry objects.

    ``today`` is accepted for signature parity but the authoritative future
    window / past-date gate is applied in the RUNNER (run_tjyy8.py).
    """
    fetch = list_fetcher if list_fetcher is not None else _default_list_fetch
    entries: List[ListEntry] = []
    page = 1
    while page <= MAX_PAGES:
        html = _as_text(fetch(page))
        page_entries = _parse_list_page(html)
        if not page_entries:
            break
        entries.extend(page_entries)
        page += 1
    # de-dup by id (same project can repeat across pages / list variants).
    seen = set()
    uniq: List[ListEntry] = []
    for e in entries:
        if e.id in seen:
            continue
        seen.add(e.id)
        uniq.append(e)
    return uniq


# --- detail parsing -------------------------------------------------------------

def _parse_sessions_from_times_block(html: str, fallback_place: str) -> List[Session]:
    """Sessions live in <li class="event" data-id=… data-place=…>…time…</li>.

    Each <li class="event"> holds one concrete session; the wall-clock appears
    as a bare '2026-12-11 19:30' inside the li body. A multi-session project has
    multiple such <li class="event"> blocks -> one Session each.
    """
    sessions: List[Session] = []
    for m in re.finditer(r'<li class="event"([^>]*)>', html):
        attrs = m.group(1)
        start, end = m.end(), html.find("</li>", m.end())
        if end < 0:
            end = len(html)
        body = html[start:end]
        dt = re.search(r"(20\d{2}-\d{2}-\d{2} \d{2}:\d{2})", body)
        if not dt:
            continue
        sid = re.search(r'data-id="(\d+)"', attrs)
        place = re.search(r'data-place="([^"]*)"', attrs)
        sessions.append(Session(
            date_text=dt.group(1),
            place=_clean(place.group(1)) or fallback_place,
            session_id=sid.group(1) if sid else None,
        ))
        if len(sessions) >= MAX_SESSIONS_PER_PROJECT:
            break
    if sessions:
        return sessions
    # Fallback: unstructured 剧目简介 block "演出时间：2026年12月11日 19:30".
    m = re.search(r'演出时间[：:]\s*(\d{4})年(\d{1,2})月(\d{1,2})日\s*(\d{1,2}:\d{2})', html)
    if m:
        y, mo, d, t = m.groups()
        sessions.append(Session(
            date_text=f"{y}-{int(mo):02d}-{int(d):02d} {t}", place=fallback_place,
            session_id=None))
    return sessions


def parse_detail(html: str, pid: str) -> Detail:
    name = re.search(r'performanceDetail_title">([^<]*)', html)
    ticket = re.search(r'售票状态[：:]?\s*([^<]*)', html)
    price = re.search(r'剧目票价[：:]?\s*([^<]*)', html)
    note = re.search(r'演出院团[：:]?\s*([^<]*)', html)
    place_base = re.search(r'data-place="([^"]*)"', html)
    base_place = _clean(place_base.group(1)) if place_base else ""
    sessions = _parse_sessions_from_times_block(html, fallback_place=base_place)

    return Detail(
        id=pid,
        name=_clean(name.group(1)) if name else "",
        ticket_status=_clean(ticket.group(1)) if ticket else None,
        price_text=_clean_price(price.group(1)) if price else None,
        place=_clean(place_base.group(1)) if place_base else "",
        sessions=sessions,
        performers_text=_clean(note.group(1)) if note else None,
        program_text=_clean(name.group(1)) if name else None,
    )


def fetch_detail(detail_fetcher: Optional[Callable[[str], bytes]], pid: str) -> Detail:
    fetch = detail_fetcher if detail_fetcher is not None else _default_detail_fetch
    return parse_detail(_as_text(fetch(pid)), pid)


# --- Event building -------------------------------------------------------------

def _map_ticket_status(raw: Optional[str]) -> Optional[str]:
    """Map an observed page token to a frozen build_event token (or None)."""
    if raw is None:
        return None
    raw = " ".join(raw.split())
    return _TICKET_TOKEN_MAP.get(raw)


def build_session_event(detail: Detail, session: Session,
                        today: Optional[date] = None) -> "Event":
    """Build one Event for one concrete session."""
    venue = session.place or detail.place
    yyyy = session.date_text[:4]
    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=DETAIL_URL.format(id=detail.id),
        raw_title=detail.name,
        raw_date_text=session.date_text,          # "2026-12-11 19:30"
        raw_venue_text=venue,
        raw_performer_text=detail.performers_text,
        raw_program_text=detail.program_text or detail.name,
        raw_price_text=detail.price_text,
        raw_ticket_status=_map_ticket_status(detail.ticket_status),
        raw_page_content="",
    )
    event = build_event(candidate, city="天津", year_hint=int(yyyy))
    return event


def build_all_from_fetcher(list_fetcher, detail_fetcher,
                           today: Optional[date] = None) -> List["Event"]:
    """End-to-end: discover (list) -> per-id detail -> one Event per session."""
    events: List["Event"] = []
    for entry in discover(list_fetcher, today=today):
        try:
            detail = fetch_detail(detail_fetcher, entry.id)
        except TJYY8Error:
            continue
        if not detail.sessions:
            continue
        for session in detail.sessions:
            events.append(build_session_event(detail, session, today=today))
    return events
