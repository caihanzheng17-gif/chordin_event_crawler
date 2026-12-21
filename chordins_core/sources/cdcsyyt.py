"""Chengdu 城市音乐厅 (成都城市音乐厅) — official Adapter (M7-CDC-H, 成都来源专项).

Official site  https://cdcsyyt.com  (Nuxt 3 SSR on 番知云 fanzhi.cn SaaS).
ICP 蜀ICP备2021025108号 — 成都城市音乐厅运营管理有限责任公司. Owned/verified by the
成都城市音乐厅 cdcsyyt.com 官方域专项 investigation (2026-12-20/21) → Adapter Candidate
→ Owner-authorized formal Adapter build + integration + publish (2026-12-21).

Discovery contract (verified live 2026-12-21, `_cdcsyyt_investigate/api_samples/`):
    GET https://api.fanzhi.cn/consumer/project/items
        headers:    gw-request-shop-id: 654813
                    gw-request-organize-id: 33504
        query:      _page, _limit, organizeId=33504, unsetShopId=1, website=1
    -> {code:10000, data:{pagination:{total,lastPage}, data:[ {
           projectId, projectName, projectType, industryType/Name, startDate
           ("2026.12.26 19:30"), endDate, projectAddress, venueName
           ("成都城市音乐厅 歌剧厅"), projectCity ("成都市"), prices{}, isLongTerm } ] }}
    Total = 43 active projects (4 pages). The organizer id 33504 + shop 654813 were
    resolved from __NUXT__.config at runtime; the official SSR also embeds a larger
    (408) historical set, but the active listing is the discovery-relevant surface.

Detail contract (verified live 2026-12-21):
    GET https://api.fanzhi.cn/consumer/project/item/simpleInfo?projectId=N
        (same gw headers)
    -> {code:10000, data:{
           projectId, projectName, posterUrl, city:{name:"成都市",id:510100},
           venue:{name:"成都城市音乐厅 室内音乐厅", address, longitude, latitude},
           organizer, startDate ("2026-12-26T19:30:00+08:00"), endDate,
           timezone ("Asia/Shanghai"), isLongTerm, priceRange[],
           processState/processBtnName, qrcodeList, list:[ {
             descType:1 -> HTML 项目介绍 (曲目单/program text)
             descType:3 -> personnel (performers)
             descType:4 -> 购票须知 } ] }}

Scope / honesty (per task §四):
  * Pagination interface IS resolved: all 43 active projects are fetched across
    4 pages — never just page 1.
  * Production URLs are built from the rendered href `https://cdcsyyt.com/detail/ticket?projectId={id}`
    — NOT the JSON-LD/og:url which point to the test domain (chengduyinyueting-site.test.fanzhi.cn).
  * One Event per project, anchored at the project's concrete first session
    `startDate` (which carries the real wall-clock start). For multi-day projects
    (e.g. 卡门 2026-12-25→2027-01-02) the web `simpleInfo` exposes only the first
    session's datetime; intermediate daily sessions live in the WeChat mini-program
    and are NOT fabricated here. This is honest and matches the "先发现，后完善" rule.
  * `venue.name` is split into the frozen standard venue + hall via the Chengdu
    whitelist (成都城市音乐厅 + {音乐厅,歌剧厅,戏剧厅,室内音乐厅,小音乐厅}).
  * `ticket_status` is set ONLY from first-party evidence: processBtnName
    `立即选座/立即购买` -> ON_SALE, `售罄` -> SOLD_OUT, `未开售/敬请期待` ->
    NOT_ON_SALE, else UNKNOWN.
  * The FROZEN classifier (pipeline.classify) remains the authoritative music_scope
    decision — this adapter never claims CLASSICAL itself (non-classical ones fall
    to NEEDS_CHECK / None scope downstream).
  * All datetimes are Asia/Shanghai (the detail API's timezone field confirms
    Asia/Shanghai; CITY_TZ['成都']=Asia/Shanghai).

Frozen building blocks reused UNCHANGED: pipeline.build_event / validate /
dedup.make_event_id / lifecycle / classify / audit_log / sqlite_store. Frozen
Core / classifier word-list untouched. Only the City spec additions (CITY_TZ +
_CITY_CANONICAL) and the Chengdu venue/hall split in `pipeline/normalize.py`
(owner-approved) were made.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from typing import Callable, List, Optional, Tuple
from urllib.request import Request, urlopen, HTTPError

from chordins_core.pipeline.build_event import build_event, RawCandidate
from chordins_core.pipeline import normalize
from chordins_core.models.event import TicketStatus

SOURCE_NAME = "cdcsyyt"

LIST_API = "https://api.fanzhi.cn/consumer/project/items"
DETAIL_API = "https://api.fanzhi.cn/consumer/project/item/simpleInfo"
# Rendered production detail URL (NOT the test-domain JSON-LD/og url).
DETAIL_PATH = "https://cdcsyyt.com/detail/ticket?projectId={id}"
HOME_URL = "https://cdcsyyt.com/"

ORGANIZE_ID = "33504"
SHOP_ID = "654813"

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chordins-m7-cdcsyyt/1.0",
    "Accept": "application/json, text/plain, */*",
    "gw-request-shop-id": SHOP_ID,
    "gw-request-organize-id": ORGANIZE_ID,
}

PAGE_SIZE = 12  # site default; 43 total -> 4 pages

# First-party ticket-state evidence (per task §四: set only with evidence).
_TICKET_BY_BTN = {
    "立即选座": TicketStatus.ON_SALE,
    "立即购买": TicketStatus.ON_SALE,
    "在线选座": TicketStatus.ON_SALE,
    "已售罄": TicketStatus.SOLD_OUT,
    "售罄": TicketStatus.SOLD_OUT,
    "未开售": TicketStatus.NOT_ON_SALE,
    "敬请期待": TicketStatus.NOT_ON_SALE,
    "暂未开售": TicketStatus.NOT_ON_SALE,
    "即将开售": TicketStatus.NOT_ON_SALE,
}


class CDCSYYTError(RuntimeError):
    """Transport, malformed, or non-recoverable business error."""


@dataclass
class Project:
    """One discovery-level project (project-level; the concrete first session is
    the anchored event)."""
    project_id: str
    name: str
    start_date: str          # "2026.12.26 19:30" (first-session wall-clock)
    end_date: Optional[str]  # "2026.12.26 21:00" / run end
    venue_text: str          # "成都城市音乐厅 歌剧厅"
    city_text: str           # "成都市"
    is_long_term: Optional[int]
    price_text: Optional[str]
    industry_name: Optional[str]


@dataclass
class Detail:
    """Detail-layer enrichment (best-effort, per projectId)."""
    start_date_iso: Optional[str]    # "2026-12-26T19:30:00+08:00"
    end_date_iso: Optional[str]
    venue: Optional[str]             # authoritative venue.name
    organizer: Optional[str]
    program_text: Optional[str]      # descType=1 HTML -> text (曲目单)
    performer_text: Optional[str]    # descType=3 personnel
    price_text: Optional[str]        # joined priceRange
    process_btn: Optional[str]       # ticket evidence (立即选座 etc.)


def _fetch(url: str, timeout: int = 25) -> bytes:
    req = Request(url, headers=DEFAULT_HEADERS, method="GET")
    try:
        with urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                raise CDCSYYTError(f"HTTP {resp.status} from {url}")
            return resp.read()
    except HTTPError as exc:
        raise CDCSYYTError(f"HTTP {exc.code} from {url}") from exc
    except OSError as exc:
        raise CDCSYYTError(f"network error from {url}: {exc}") from exc


def _json_bytes(raw) -> dict:
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    return json.loads(raw.decode("utf-8", "replace"))


def _discovery_page(page: int,
                    fetcher: Optional[Callable[[int, int], bytes]] = None
                    ) -> Tuple[list, int]:
    """One discovery page -> (items, last_page) (raises on hard failure)."""
    def _default(p: int, limit: int) -> bytes:
        url = (f"{LIST_API}?_page={p}&_limit={limit}&organizeId={ORGANIZE_ID}"
               f"&unsetShopId=1&website=1")
        return _fetch(url)

    raw = fetcher(page, PAGE_SIZE) if fetcher is not None else _default(page, PAGE_SIZE)
    doc = _json_bytes(raw)
    if doc.get("code") != 10000:
        raise CDCSYYTError(f"list code != 10000: {doc.get('message') or doc.get('code')}")
    data = doc.get("data") or {}
    if not isinstance(data.get("data"), list):
        raise CDCSYYTError("list data.data missing/not a list")
    pagination = data.get("pagination") or {}
    last_page = _to_int(pagination.get("lastPage"))
    return data.get("data"), last_page


def _parse_list_datetime(value, has_time: bool = True) -> Optional[str]:
    """'2026.12.26 19:30' -> 'YYYY/MM/DD HH:MM' (or 'YYYY/MM/DD' when no time)."""
    s = str(value or "").strip()
    if not s:
        return None
    m = re.match(r"(\d{4})\.(\d{1,2})\.(\d{1,2})(?:\s+(\d{1,2}:\d{2}))?", s)
    if not m:
        return None
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    t = m.group(4)
    date_part = f"{y:04d}/{mo:02d}/{d:02d}"
    return f"{date_part} {t}" if (has_time and t) else date_part


def _parse_iso_datetime(value) -> Optional[str]:
    """"2026-12-26T19:30:00+08:00" -> "YYYY/MM/DD HH:MM" (detail form)."""
    s = str(value or "").strip()
    if not s:
        return None
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}:\d{2})", s)
    if not m:
        return None
    y, mo, d, t = m.groups()
    return f"{y}/{mo}/{d} {t}"


def _html_to_text(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"&nbsp;|&middot;|&mdash;|&emsp;|&ensp;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&#?\w+;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def discover(fetcher: Optional[Callable[[int, int], bytes]] = None) -> List[Project]:
    """Paginate the FULL active listing (all pages) into Projects."""
    projects: List[Project] = []
    page = 1
    last_page = None
    while True:
        items, last_page = _discovery_page(page, fetcher)
        for it in items:
            pid = str(it.get("projectId") or "").strip()
            name = str(it.get("projectName") or "").strip()
            if not pid or not name:
                continue
            prices = it.get("prices") or {}
            projects.append(Project(
                project_id=pid,
                name=name,
                start_date=_parse_list_datetime(it.get("startDate")) or "",
                end_date=_parse_list_datetime(it.get("endDate"), has_time=False),
                venue_text=str(it.get("venueName") or "").strip(),
                city_text=str(it.get("projectCity") or "").strip(),
                is_long_term=_to_int(it.get("isLongTerm")),
                price_text=_price_text(prices),
                industry_name=str(it.get("industryName") or "").strip(),
            ))
        # Stop when we've served the final page (pagination.lastPage), on an empty
        # page, or at a defensive cap. `last_page` may be None for a single-page
        # or non-conforming offline seam.
        if (last_page is not None and page >= last_page) or not items or page >= 50:
            break
        page += 1
    return projects


def _price_text(prices: dict) -> Optional[str]:
    lo = _to_int(prices.get("minPrice"))
    hi = _to_int(prices.get("maxPrice"))
    if lo is None and hi is None:
        return None
    low = None if lo is None else f"{lo:g}"
    high = None if hi is None else f"{hi:g}"
    if low is None:
        return high
    if high is None or low == high:
        return low
    return f"{low}-{high}"


def _to_int(v) -> Optional[int]:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _fetch_detail(project_id: str,
                  fetcher: Optional[Callable[[str], bytes]] = None) -> Optional[Detail]:
    """Best-effort detail; Detail=None when the call/fixture fails or is missing."""
    def _default(pid: str) -> bytes:
        return _fetch(f"{DETAIL_API}?projectId={pid}")

    if fetcher is not None:
        raw = fetcher(project_id)
        if raw is None:
            return None
    else:
        try:
            raw = _default(project_id)
        except Exception:
            return None  # per-project failure is non-fatal (discovery stays)
    try:
        doc = _json_bytes(raw)
    except Exception:
        return None
    data = doc.get("data") if isinstance(doc, dict) else None
    if not isinstance(data, dict) or not data.get("projectId"):
        return None

    program_text = performer_text = None
    for blk in data.get("list") or []:
        dt = _to_int(blk.get("descType"))
        if dt == 1 and isinstance(blk.get("desc"), str) and blk.get("desc").strip():
            program_text = _html_to_text(blk["desc"])
        elif dt == 3 and isinstance(blk.get("personnelList"), list):
            names = [str(p.get("userName") or "").strip()
                     for p in blk["personnelList"] if p.get("userName")]
            performer_text = "、".join(n for n in names if n) or None

    venue = data.get("venue") or {}
    price_range = data.get("priceRange")
    price_text = None
    if isinstance(price_range, list) and price_range:
        vals = [str(x) for x in price_range if str(x).strip()]
        if vals:
            price_text = "/".join(vals)

    return Detail(
        start_date_iso=_parse_iso_datetime(data.get("startDate")),
        end_date_iso=_parse_iso_datetime(data.get("endDate")),
        venue=str(venue.get("name") or "").strip() or None,
        organizer=str(data.get("organizer") or "").strip() or None,
        program_text=program_text,
        performer_text=performer_text,
        price_text=price_text,
        process_btn=str(data.get("processBtnName") or "").strip() or None,
    )


def build_all(
    list_fetcher: Optional[Callable[[int, int], bytes]] = None,
    detail_fetcher: Optional[Callable[[str], bytes]] = None,
    today: Optional[date] = None,
) -> List["Event"]:
    """Discover all pages -> per-project detail enrichment -> one Event each."""
    projects = discover(list_fetcher)
    base = (today or date.today()).isoformat()
    events: List["Event"] = []
    for project in projects:
        detail = _fetch_detail(project.project_id, detail_fetcher)
        event = _build_event(project, detail)
        if event is None:
            continue
        # conservative client-side past gate (authoritative window is downstream)
        if event.event_date and event.event_date < base:
            continue
        events.append(event)
    return events


def _build_event(project: Project, detail: Optional[Detail]) -> Optional["Event"]:
    """Build one Event anchored at the project's concrete first-session datetime.

    Detail is best-effort: date/time and venue always come from the project's own
    discovery record; when `detail` is present, program/performers/ticket/price/
    authoritative venue enrich it (the frozen classifier still decides scope).
    We deliberately build ONE Event per project — the web API exposes the first
    session's concrete datetime only; intermediate multi-day sessions are not
    fabricated (task §四).
    """
    # Authoritative first-session datetime: prefer detail ISO, else list "YYYY.M.D HH:MM".
    raw_date = (detail.start_date_iso if (detail and detail.start_date_iso)
                else project.start_date)
    if not raw_date:
        return None

    venue_text = (detail.venue if (detail and detail.venue) else project.venue_text)
    price_text = (detail.price_text if (detail and detail.price_text)
                  else project.price_text)
    program_text = detail.program_text if detail else None
    performer_text = detail.performer_text if detail else None
    process_btn = detail.process_btn if detail else None

    city = normalize.normalize_city(project.city_text or "成都") or \
        normalize.normalize_city("成都")

    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=DETAIL_PATH.format(id=project.project_id),
        raw_title=project.name,
        raw_date_text=raw_date,          # "YYYY/MM/DD HH:MM" -> date + start_time
        raw_venue_text=venue_text,
        raw_performer_text=performer_text,
        raw_program_text=program_text or project.name,
        raw_price_text=price_text,
        raw_ticket_status=None,          # set explicitly below from evidence
        raw_page_content="",
    )
    event = build_event(candidate, city=city, year_hint=None)
    if event is None:
        return None

    # Split the Chengdu venue into canonical venue + hall (frozen whitelist).
    if venue_text:
        v, h = normalize.split_venue(venue_text)
        if v:
            event.venue = v
            event.venue_hall = h

    # ticket_status from first-party evidence (unchanged UNKNOWN when no evidence).
    if process_btn:
        status = _TICKET_BY_BTN.get(process_btn.strip())
        if status is not None:
            event.ticket_status = status
    return event
