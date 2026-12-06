"""
SHOAC (上海东方艺术中心 / Shanghai Oriental Art Center) adapter — the second
source for the ChordinEngine Event Crawler.

The SHOAC public frontend API was API-verified against the live site before
this adapter was written (see the repo-level `dongyi_probe.py` / probe result).
Confirmed endpoints:

    POST /good/theater/dongyi-products                      (Discovery)
        body = {"page":1,"size":100,"calendar":False,"timeSort":True,"venueId":""}
        -> data.records[]; each record carries BOTH `productId` and `projectId`
    GET  /good/shows/old/{projectId}                        (Show / session detail)
        -> data.showInfoDetailList[]  (one entry per concrete performance session)
    GET  /good/project/detail/old/{projectId}               (Project detail:
        -> data.projectDesp HTML prose; the repertoire (曲目) block is extracted
        into Event.program. This endpoint is polled separately from sessions.)

ID-namespace rule (verified against the live API — do not "fix"):
    /good/shows/old/{id} REQUIRES the `projectId`. Using the `productId` in its
    place returns HTTP 200 but business code 1002 ("项目不存在或未上架"). The two
    ids are different namespaces, so Discovery must retain both and the
    show-detail path must only ever pass the project_id. That invariant is
    enforced structurally by this module: the show-detail entry point only
    accepts a `DiscoveredShow` (or an explicit project_id), never a product_id.

Music-metadata data boundary (M6 program enrichment):
    The session (show-detail) API carries date/time/venue/hall/price/ticket/status
    but NO program/performers. The project-detail API's `projectDesp` HTML carries
    a repertoire (曲目) block plus free prose (作品简介/艺术家简介). We extract ONLY
    the clearly-marked 曲目 block into Event.program via ``extract_program`` —
    never the 作品简介/艺术家简介 prose, and never guessed performers. When either
    endpoint lacks the field or the structure is ambiguous, program stays empty
    (honest); performers/conductor/soloists are still NOT exposed by the source.

This module is split the same way as sources/ncpa.py: parsing functions take
already-fetched JSON dicts (so unit tests run against fixtures with no network),
and thin fetch functions do real HTTP (used only by the smoke script / manual
validation, never by default pytest).
"""
from dataclasses import dataclass
from html.parser import HTMLParser
import re
from typing import Any, Dict, List, Optional

import requests

from chordins_core.models.event import Event
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate

SOURCE_NAME = "SHOAC"

# Public frontend headers — plain app-routing values a normal browser client of
# shoac.com.cn sends. No login, no tokens, no cookies, no captcha bypass.
HEADERS = {
    "Channel": "theatre_pc",
    "Location": "121.458563,31.250315",
    "Theater": "1323",
    "Flagship-Store": "true",
    "Referer": "https://www.shoac.com.cn/",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
}
BASE_URL = "https://www.shoac.com.cn"
DISCOVERY_URL = f"{BASE_URL}/platform-backend/good/theater/dongyi-products"

DISCOVERY_BODY = {
    "page": 1,
    "size": 100,
    "calendar": False,   # MUST be a boolean; a month-string ("2026-09") is rejected
    "timeSort": True,
    "venueId": "",
}


@dataclass
class DiscoveredShow:
    """One discovery listing row. Keeps BOTH id namespaces because they are
    different (project_id drives show detail; product_id does not)."""
    project_id: str
    product_id: str
    title: str
    category_name: Optional[str] = None
    product_show_time: Optional[str] = None


# --- Discovery ---------------------------------------------------------------

def discover(discovery_json: Dict[str, Any]) -> List[DiscoveredShow]:
    """Parse a Discovery response into DiscoveredShow objects.

    Tolerates missing/absent records (returns empty list) so a changing
    response shape degrades gracefully instead of raising.
    """
    data = discovery_json.get("data") or {}
    records = data.get("records") or []
    shows: List[DiscoveredShow] = []
    for r in records:
        shows.append(
            DiscoveredShow(
                project_id=str(r.get("projectId") or ""),
                product_id=str(r.get("productId") or ""),
                title=r.get("productNameShort") or r.get("productName") or "",
                category_name=r.get("categoryName"),
                product_show_time=r.get("productShowTime"),
            )
        )
    return shows


# --- Show detail -> Events ----------------------------------------------------

def _parse_show_datetime(show_time: str) -> Optional[str]:
    r"""Parse a SHOAC session `showTime` like '2026.12.31 星期四 22:30' into the
    'YYYY/MM/DD HH:MM' form the shared build_event date parser already handles
    (its `(\d{4})[/-](\d{2})[/-](\d{2})(?:[ T](\d{2}:\d{2}))?` branch).

    The Chinese weekday token (星期四 etc.) and any unknown suffix are dropped.
    Returns None if no parseable YYYY.MM.DD prefix is found. No guessing:
    a present-but-unparseable string yields None, not a made-up date.
    """
    if not show_time:
        return None
    text = show_time.strip()
    # '2026.12.31 星期四 22:30' -> year/month/day + optional HH:MM
    parts = text.split()
    if not parts:
        return None
    date_token = parts[0]
    try:
        year, month, day = date_token.split(".")
        date_iso = f"{year}/{month}/{day}"   # zero-padded already in source
    except ValueError:
        return None
    time_token = ""
    for p in parts[1:]:
        if ":" in p:
            time_token = p.strip()
            break
    return f"{date_iso} {time_token}".strip() if time_token else date_iso


def _format_price_range(ticket_price_list: Optional[List[Dict[str, Any]]]) -> Optional[str]:
    """Collapse ticketPriceList[].price into the existing '¥{min}-{max}' string
    shape the pipeline already uses (same as NCPA's raw_price_text, e.g. ¥100-680).
    Single distinct price -> '¥680'. No distinct prices -> None."""
    if not ticket_price_list:
        return None
    prices = {p.get("price") for p in ticket_price_list if p.get("price") is not None}
    if not prices:
        return None
    lo, hi = min(prices), max(prices)
    lo_i, hi_i = int(lo), int(hi)
    if lo_i == hi_i:
        return f"¥{lo_i}"
    return f"¥{lo_i}-{hi_i}"


# --- Project-detail program extraction (M6 enrichment) ------------------------
#
# The project-detail response's ``data.projectDesp`` is free-running HTML prose.
# It carries a clearly-marked repertoire block headed by a standalone ``曲目`` /
# ``演出曲目`` line, followed by the repertoire list, then (in some projects)
# 作品简介 / 艺术家简介 prose. We extract ONLY the repertoire lines up to the
# first section boundary or the first asterisked notice; we never include the
# 作品简介 / 艺术家简介 prose)Skip, and we never guess. HTML structure that does not
# present a clear repertoire heading yields None (honest, no fabrication).

# Lines that mark the end of the repertoire block (next section/prose marker).
_PROGRAM_SECTION_STOPS = frozenset({
    "作品简介", "艺术家简介", "演出简介", "音乐会简介", "作品介绍",
    "演出介绍", "购票细则", "温馨提示", "演出时长", "主办方",
})


class _ReadableSHOACHTML(HTMLParser):
    """Minimal HTML -> readable paragraphs (one per block element). Mirrors the
    pattern already used by the Shanghai Music Hall adapter; kept local to SHOAC
    so this source stays self-contained."""
    def __init__(self) -> None:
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


def _readable_html(value: Any) -> Optional[str]:
    if value is None:
        return None
    parser = _ReadableSHOACHTML()
    parser.feed(str(value))
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(parser.parts))
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    return text or None


def _is_program_heading(line: str) -> bool:
    """Whole-line repertoire heading: a line that is exactly ``曲目`` or
    ``演出曲目`` (trailing full-width/half-width colon tolerated). A notice like
    ``曲目及入场以现场为准`` or a cast line is NOT a heading."""
    base = line.rstrip(":：").strip()
    return base in ("曲目", "演出曲目")


def extract_program(project_detail: Optional[Dict[str, Any]]) -> Optional[str]:
    """Extract the repertoire (曲目) block from a SHOAC project-detail response's
    ``data.projectDesp`` HTML.

    - prefers a ``演出曲目`` heading over a bare ``曲目`` (the former is the
      explicit repertoire list in cast-led projects);
    - collects the lines after the heading up to the first section boundary
      (作品简介 / 艺术家简介 / …) or the first asterisked notice (``*...``);
    - returns None when no clear repertoire heading exists, when the block is
      empty, or when the HTML is missing/malformed. Never fabricates program.
    """
    if not isinstance(project_detail, dict):
        return None
    data = project_detail.get("data")
    if not isinstance(data, dict):
        return None
    text = _readable_html(data.get("projectDesp"))
    if not text:
        return None
    lines = text.split("\n")

    start = None
    # Prefer the explicit repertoire-list heading.
    for i, ln in enumerate(lines):
        if _is_program_heading(ln) and ln.strip().startswith("演出"):
            start = i
            break
    if start is None:
        for i, ln in enumerate(lines):
            if _is_program_heading(ln) and ln.strip() == "曲目":
                start = i
                break
    if start is None:
        return None

    collected: List[str] = []
    for ln in lines[start + 1:]:
        line = ln.strip()
        if not line:
            continue
        # A next prose/section heading ends the repertoire block.
        if _is_program_heading(line):
            continue  # repeated 曲目 headings within will be re-headed below
        base = line.rstrip(":：").strip()
        if base in _PROGRAM_SECTION_STOPS or base.endswith("简介"):
            break
        # Asterisked notices (e.g. "*曲目以现场实际演唱为准") end the list.
        if line.startswith("*"):
            break
        collected.append(line)
    if not collected:
        return None
    return "\n".join(collected)


def parse_show_detail_to_events(
    show_detail_json: Dict[str, Any], discovered: DiscoveredShow,
    *, program: Optional[str] = None,
) -> List[Event]:
    """Turn a Show-detail response into one Event per concrete session
    (showInfoDetailList item). 1 session -> 1 Event, never one Event per project.

    Music metadata: performers/conductor/soloists are NOT exposed by this API and
    stay empty via the shared pipeline (we never guess them). ``program`` is an
    OPTIONAL enrichment produced by ``extract_program(project_detail)`` (the
    repertoire block of the project-detail response); when None it stays empty.
    Adding ``program`` does not change event_id / F-id / recommendation (program
    is not part of the identity fingerprint).
    """
    data = show_detail_json.get("data") or {}
    sessions = data.get("showInfoDetailList") or []
    events: List[Event] = []

    for s in sessions:
        raw_datetime = _parse_show_datetime(s.get("showTime"))
        # Minimal city normalization (M7-SHOAC integration): SHOAC's detail API
        # returns ``cityName="上海市"``, but the frozen product filter
        # (``recommendation_filter.CITY_TZ``) and every other Shanghai source
        # (SSO / 上海音乐厅 / meet-in-shanghai) use the exact literal ``上海``.
        # Without normalization every SHOAC event would land NEEDS_REVIEW
        # ("未知城市") instead of INCLUDED. This maps any 上海* value to the
        # established ``上海`` literal; it does not change the Event Schema,
        # identity, dedup, or the classifier (which is unchanged).
        city = "上海" if str(s.get("cityName") or "").startswith("上海") \
            else (s.get("cityName") or "上海")

        candidate = RawCandidate(
            source=SOURCE_NAME,
            # Official PC project-detail route (verified route/query in the M7
            # preflight): /detail?projectId={projectId}. Uses the Discovery
            # projectId namespace (NOT productId, which drives the seat-ticket
            # purchase flow, not the event page). See sources/shoac.py header.
            source_url=f"{BASE_URL}/detail?projectId={discovered.project_id}",
            raw_title=discovered.title,
            raw_date_text=raw_datetime,
            raw_venue_text=s.get("placeCname"),
            raw_performer_text=None,
            raw_program_text=program,
            raw_price_text=_format_price_range(s.get("ticketPriceList")),
            raw_ticket_status=s.get("showStatusName"),  # raw CN; mapped in build_event
            raw_page_content="",
        )
        event = build_event(candidate, city=city or "上海")

        # Schema mapping (task §7): venue <- placeCname, venue_hall <- venueName.
        # build_event derives these from raw_venue_text with NCPA-specific hall
        # splitting, which can't separate SHOAC's already-structured venue/hall.
        # Override with the structured values, regenerate event_id so the
        # fingerprint reflects the FINAL venue, then re-validate so data_status
        # reflects the final fields.
        event.venue = s.get("placeCname")
        event.venue_hall = s.get("venueName")
        event.event_id = make_event_id(
            event.city or "", event.event_date or "", event.start_time or "",
            event.venue or "", event.event_name or "",
            source=event.source or "", source_url=event.source_url or "",
        )
        validate(event)
        # HR-3: a discovery-layer cancel marker in the title (e.g. "取消 未来大师…")
        # must NOT mark the event CANCELLED; apply_lifecycle only downgrades
        # data_status to NEEDS_CHECK (event_status stays NORMAL). Mirrors Le You.
        apply_lifecycle(event, discovery_title=event.event_name)

        events.append(event)
    return events


# --- Live fetch (smoke / manual validation only, not used by default tests) ---

def fetch_discovery(session: Optional[requests.Session] = None,
                    page: int = 1, size: int = 100) -> Dict[str, Any]:
    http = session or requests.Session()
    resp = http.post(
        DISCOVERY_URL,
        headers={**HEADERS, "Content-Type": "application/json"},
        json={**DISCOVERY_BODY, "page": page, "size": size},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def fetch_show_detail(project_id: str,
                      session: Optional[requests.Session] = None) -> Dict[str, Any]:
    """Fetch Show detail for a project. Takes ONLY a project_id (see module
    docstring / ID-namespace note)."""
    url = f"{BASE_URL}/platform-backend/good/shows/old/{project_id}"
    params = {"distributionSeriesId": "", "distributionChannelId": ""}
    http = session or requests.Session()
    resp = http.get(url, headers=HEADERS, params=params, timeout=15)
    resp.raise_for_status()
    return resp.json()


def fetch_project_detail(project_id: str,
                         session: Optional[requests.Session] = None) -> Dict[str, Any]:
    """Fetch Project detail for a project (source of the repertoire block).
    Takes ONLY a project_id (same ID-namespace contract as ``fetch_show_detail``).
    Raises on transport/HTTP error so callers can isolate/keep the session events
    when project-detail is unavailable (program simply stays empty)."""
    url = f"{BASE_URL}/platform-backend/good/project/detail/old/{project_id}"
    http = session or requests.Session()
    resp = http.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    return resp.json()
