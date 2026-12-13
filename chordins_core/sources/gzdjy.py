"""Guangzhou Grand Theatre (广州大剧院) official source adapter.

Discovery is a single ASMX WebService (`MService.asmx/searchV5`) shared with the
piaowutong white-label backend family (same transport family as SSO's
`/thvendor/...`). It returns the on-sale/pre-sale programme catalogue as an
ASMX-XML-wrapped JSON array, one row per programme, with Chinese date/venue
strings that this adapter splits into concrete single-session Events.

Contract facts (verified against live capture, 2026-12-02; see
``M7_GUANGZHOU_THEATRE_ADAPTER_IMPLEMENTATION_PLAN.md`` for the full trudge):
  * ``POST /MService.asmx/searchV5`` body must carry ``jsondata`` — a urlencoded
    JSON *string* (e.g. ``{"OrgId":"86","SiteId":"36","IsHistory":0,"PageIndex":1,
    "PageSize":5,"Keyword":""}``). Omitting ``jsondata`` raises
    ``System.InvalidOperationException: 缺少参数: jsondata``.
  * Response is HTTP 200 wrapped in ASMX XML::
        <?xml ...?><string xmlns="http://0368.com/">[ ...json... ]</string>
    The inner JSON is a one-element list whose [0] entry is the envelope list
    ``[total, pages, currentPage, pageSize, code, rows[]]``. Every string cell is
    URL-encoded in transit and must be ``urllib.parse.unquote``'d before use.
  * ``total`` is unreliable (it claims 21 while dedup by program id yields 16) and
    the last page can be partial/empty -> paginate with ``PageIndex`` until an
    empty page (never trust ``total``).
  * Row layout is a positional list (see ``_ROW_*`` indexes and ``parse_row``).
  * ``IsHistory`` 0 vs 1 both return the same future-dated rows, so past/future
    must be enforced CLIENT-SIDE by comparing the parsed date against ``today``
    (the source does not gate it reliably).
  * Detail page ``GET /piao/4/<id>.html`` (source_url) carries the structured
    ``演出曲目Programme`` block + performer bio prose + a clean ``票价：`` list,
    plus ``HidTicketId`` / ``HidStateId`` (1=预售, 2=正售, 3=停售) /
    ``HidPriceInfoId``.
  * Per-scene buy state (``MService.asmx/GetStrPriceInfoByTicketId``) returned an
    EMPTY array this session for both pre-sale and on-sale-labelled items, so
    per-scene ON_SALE is NOT verified. Consequence (Task A §8): ticket_status is
    kept UNKNOWN unless an explicit negative state (停售/已售罄) is seen; we never
    infer ON_SALE from prices or project-level markers.
"""
from __future__ import annotations

import html as _html
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import quote, unquote, urlencode
from urllib.request import Request, urlopen

from chordins_core.models.event import Event, DataStatus, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline import classify
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate

SOURCE_NAME = "gzdjy"
BASE_URL = "https://www.gzdjy.org"
SEARCH_BASE = "https://3w.gzdjy.org/MService.asmx/searchV5"
DETAIL_BASE = "https://www.gzdjy.org"
DEFAULT_HEADERS = {
    "User-Agent": "Chordins-Event-Crawler/1.0",
    "Content-Type": "application/x-www-form-urlencoded",
}

# Discovery row indexes (positional list from searchV5). Verified against live
# capture (2026-12-02) — see row[0..18] mapping below.
_ROW_DETAIL_URL = 0
_ROW_TITLE = 1
_ROW_DATE_TEXT = 2
_ROW_VENUE_HALL = 3
_ROW_PRICE_TEXT = 5
_ROW_ON_SALE = 6
_ROW_HID_STATE_ID = 7
_ROW_CATEGORY = 10
_ROW_PROGRAM_ID = 16

# Source category bucket used as the initial (coarse) screen; the frozen
# classifier remains the authoritative music_scope decision (Task A §4).
CONCERT_CATEGORY = "音乐会"

# Known Guangzhou Grand Theatre halls. ``split_venue`` in the frozen pipeline
# does not know these, so the adapter splits venue/hall itself and overrides the
# build_event-derived values (mirroring the SHOAC override pattern).
KNOWN_GZDJY_HALLS = ("实验剧场", "歌剧厅", "多功能厅")

# Default catalogue site id / org id (constants from the live capture).
_DEFAULT_JSONDATA = {
    "OrgId": "86",
    "SiteId": "36",
    "IsHistory": 0,
    "PageSize": 20,
}

# Verified working page size (M7-G Phase 3, live probes 2026-12-13):
#   searchV5 returns real rows for ``PageSize <= 19`` and a DEGENERATE EMPTY
#   envelope (rows=0, pages=0) for ``PageSize >= 20``. EMPIRICALLY, however, safe
#   COMPLETE multi-page enumeration is only reliable at ``PageSize == 5``:
#     * PS=5  -> pages 1..3 full, page 4 clean empty => 15 unique (COMPLETE)
#     * PS=10 -> page 1 full (10), page 2 DEGENERATE empty (pages=0) despite
#                total=20 => MISSES 5 programmes (24207/24243/24244/24248/24258)
#   So a value of 5 is the verified full-enumeration size (matching the Phase-2
#   baseline method). It is used for both the live ``fetch_discovery`` pagination
#   and the default payload, so a bare ``_post_search(page)`` is also safe.
_WORKING_PAGE_SIZE = 5


# ``searchV5`` envelope metadata needed to distinguish a genuine empty page from
# a degenerate/anomalous empty envelope (M7-G Phase 3). ``total``/``pages`` are
# deliberately NOT used to decide when enumeration is complete (the catalogue is
# read page-by-page until a clean empty page), but ``total`` is consulted to
# detect "first page empty while the catalogue claims records" — which is a read
# anomaly, NOT an empty catalogue, and must NOT be misreported as ok_zero.
@dataclass
class _SearchPage:
    rows: List[List[Any]]
    total: Optional[str] = None
    pages: Optional[str] = None
    page_index: Optional[str] = None
    page_size: Optional[str] = None


class GZDJYError(RuntimeError):
    """Transport, malformed, or non-recoverable business error."""


@dataclass
class DiscoveredProgram:
    program_id: str
    title: str
    date_text: Optional[str] = None
    venue_hall: Optional[str] = None
    price_text: Optional[str] = None
    on_sale: Optional[bool] = None
    category: Optional[str] = None
    hid_state_id: Optional[str] = None
    detail_url: Optional[str] = None
    source_url: Optional[str] = None


# ---------------------------------------------------------------------------
# Transport
# ---------------------------------------------------------------------------

def _post_search(page: int, page_size: int = None, keyword: str = "",
                 today: Optional[date] = None,
                 fetcher: Optional[Callable[[str], bytes]] = None
                 ) -> _SearchPage:
    """POST ``searchV5`` and return the decoded page (rows + envelope metadata).

    ``fetcher`` injectable for offline seams. Raises GZDJYError on transport or
    non-parseable response; an empty ``rows`` field in the returned
    ``_SearchPage`` is a legitimate candidate terminal page, and the caller
    decides whether it is a clean termination or an anomaly."""
    size = page_size or _WORKING_PAGE_SIZE
    jsondata = dict(_DEFAULT_JSONDATA)
    jsondata["PageIndex"] = page
    jsondata["PageSize"] = size
    jsondata["Keyword"] = keyword
    payload = json.dumps(jsondata, ensure_ascii=False, separators=(",", ":"))
    body = urlencode({"jsondata": payload}).encode("utf-8")

    def _default_fetch(req: Request) -> bytes:
        with urlopen(req, timeout=25) as resp:
            if resp.status != 200:
                raise GZDJYError(f"HTTP {resp.status} from searchV5")
            return resp.read()

    request = Request(SEARCH_BASE, data=body, headers=DEFAULT_HEADERS, method="POST")
    raw = (fetcher(payload) if fetcher else _default_fetch(request))
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    result = _parse_envelope(raw)
    # Preserve the exact requested page/size on the returned page (envelope
    # metadata may be degenerate; the caller needs the request values too).
    result.page_index = str(page)
    result.page_size = str(size)
    return result


def _parse_envelope(raw: bytes) -> _SearchPage:
    """Unwrap ASMX XML + URL-encoded JSON envelope -> ``_SearchPage``.

    Returns a ``_SearchPage`` carrying the decoded rows plus the envelope's
    ``total``/``pages``/``page_index``/``page_size`` metadata. Raises
    ``GZDJYError`` on transport-like or malformed responses (a malformed payload
    is a read failure, not a legitimate empty page)."""
    try:
        text = raw.decode("utf-8", "replace")
    except Exception as exc:  # pragma: no cover - decode is lenient
        raise GZDJYError(f"searchV5 decode failed: {exc}") from exc
    match = re.search(r"<string[^>]*>(.*)</string>", text, re.S)
    if not match:
        raise GZDJYError("searchV5: no <string> envelope in response")
    try:
        inner = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        raise GZDJYError(f"searchV5: inner JSON parse failed: {exc}") from exc
    # inner is a one-element list whose [0] is [total,pages,cur,size,code,rows[]]
    if not isinstance(inner, list) or not inner:
        raise GZDJYError("searchV5: unexpected envelope shape")
    envelope = inner[0]
    if not isinstance(envelope, list) or len(envelope) < 6:
        raise GZDJYError("searchV5: unexpected envelope structure")
    rows_raw = envelope[5]
    if not isinstance(rows_raw, list):
        raise GZDJYError("searchV5: rows is not a list")
    rows = [[_decode_cell(cell) for cell in row] for row in rows_raw
            if isinstance(row, list)]
    return _SearchPage(
        rows=rows,
        total=str(envelope[0]) if envelope[0] is not None else None,
        pages=str(envelope[1]) if envelope[1] is not None else None,
        page_index=str(envelope[2]) if envelope[2] is not None else None,
        page_size=str(envelope[3]) if envelope[3] is not None else None,
    )


def _decode_cell(cell: Any) -> Any:
    if isinstance(cell, str):
        try:
            return unquote(cell)
        except Exception:
            return cell
    return cell


def get_now_timestamp(fetcher: Optional[Callable[[], str]] = None) -> date:
    """Server clock via ``MService.asmx/GetNowTimeStamp`` (fallback: local today)."""
    if fetcher is not None:
        raw = fetcher()
    else:
        body = urlencode({}).encode()
        request = Request(
            "https://3w.gzdjy.org/MService.asmx/GetNowTimeStamp",
            data=body, headers=DEFAULT_HEADERS, method="POST",
        )
        try:
            with urlopen(request, timeout=25) as resp:
                raw = resp.read().decode("utf-8", "replace")
        except Exception:
            return date.today()
    match = re.search(r"(\d{4})/(\d{1,2})/(\d{1,2})", raw)
    if not match:
        return date.today()
    try:
        return date(*map(int, match.groups()))
    except ValueError:
        return date.today()


# ---------------------------------------------------------------------------
# Discovery parsing
# ---------------------------------------------------------------------------

def parse_row(row: List[Any]) -> Optional[DiscoveredProgram]:
    """Map one decoded searchV5 row -> DiscoveredProgram (None if no program id)."""
    if len(row) <= _ROW_PROGRAM_ID:
        return None
    program_id = str(row[_ROW_PROGRAM_ID] or "").strip()
    if not program_id:
        return None
    detail_url = str(row[_ROW_DETAIL_URL] or "")
    source_url = f"{DETAIL_BASE}{detail_url}" if (
        detail_url.startswith("/") or detail_url.startswith("http")) else (detail_url or None)
    on_sale_raw = str(row[_ROW_ON_SALE] or "").strip().lower()
    return DiscoveredProgram(
        program_id=program_id,
        title=str(row[_ROW_TITLE] or ""),
        date_text=str(row[_ROW_DATE_TEXT] or "") or None,
        venue_hall=str(row[_ROW_VENUE_HALL] or "") or None,
        price_text=str(row[_ROW_PRICE_TEXT] or "") or None,
        on_sale=on_sale_raw in {"true", "1"},
        category=str(row[_ROW_CATEGORY] or "") or None,
        hid_state_id=str(row[_ROW_HID_STATE_ID] or "") or None,
        detail_url=detail_url,
        source_url=source_url,
    )


def discover(rows: List[List[Any]]) -> List[DiscoveredProgram]:
    """Parse a batch of decoded rows into programs (all categories kept)."""
    programs: List[DiscoveredProgram] = []
    for row in rows:
        program = parse_row(row)
        if program is not None:
            programs.append(program)
    return programs


def is_concert_category(program: DiscoveredProgram) -> bool:
    """Coarse initial screen: keep the venue's ``音乐会`` bucket (Task A §4).

    The authoritative music_scope is still the frozen classifier; this only
    narrows which programmes proceed to detail-fetch + classification."""
    return (program.category or "") == CONCERT_CATEGORY


# ---------------------------------------------------------------------------
# Chinese date / multi-session parsing (conservative, no guessing)
# ---------------------------------------------------------------------------

_TIME_RE = re.compile(r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])")


def _strip_weekday(text: str) -> str:
    text = re.sub(r"[（(](?:周|星期)[一二三四五六日天][）)]", "", text)
    return text


def _first_year(text: str) -> Optional[int]:
    match = re.search(r"(\d{4})年", text)
    return int(match.group(1)) if match else None


def _first_month(text: str) -> Optional[int]:
    match = re.search(r"(\d{1,2})月", text)
    return int(match.group(1)) if match else None


def _parse_times(text: str) -> List[str]:
    return [f"{int(h):02d}:{m}" for h, m in _TIME_RE.findall(text)]


def _days_in_month(year: int, month: int) -> int:
    if not (1 <= month <= 12):
        return 0  # impossible month -> drops any session under it (no guessing)
    if month == 2:
        leap = (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)
        return 29 if leap else 28
    return 31 if month in {1, 3, 5, 7, 8, 10, 12} else 30


def _resolve_year(year: Optional[int], month: int, day: int, day_part: int,
                  today: date) -> Optional[int]:
    """Anchor the year. Explicit year wins; else infer a plausible year from
    ``today`` so a bare ``M月D日`` still resolves without inventing a date.
    Returns None if no safe anchor exists."""
    if year is not None:
        return year
    # No explicit year: use today's year, rolling forward if already passed.
    candidate = today.year
    if date(candidate, month, day) < today and today.year - candidate < 10:
        candidate = today.year + 1
    # Guard: if even next-year candidate is wildly past, treat as unusable.
    if date(candidate, month, day) > today + timedelta(days=400):
        return None
    return candidate


def split_sessions(date_text: Optional[str], today: Optional[date] = None
                   ) -> List[Tuple[str, str]]:
    """Split a Chinese performance-date string into concrete ``(YYYY-MM-DD, HH:MM)``
    sessions. Conservative: any session we cannot resolve into a concrete day +
    at least one concrete time is dropped (no guessing). An explicit ``today``
    (default becomes the source-free local date) is used for year rollover only.

    Handled forms (verified against live captures):
      * single:       ``2026年12月18日（周五）19:30``
      * multi-time:   ``2026年12月31日（周四）+19:30。22:30``
      * multi-day:    ``2027年1月2日（周六）19:30，3日（周日）14:30+19:30``
      * day range:    ``2026年12月18-20日（周五-日）19:30``
    """
    if not date_text:
        return []
    base = today or date.today()
    text = _strip_weekday(date_text).strip()
    text = text.replace("＋", "+").replace("，", ",").replace("。", ",")
    text = text.replace("；", ",").replace("、", ",")

    year = _first_year(text)
    month = _first_month(text)
    if month is None:
        return []  # no month anchor -> cannot resolve a date

    # day clauses: single ``D日`` or range ``D1-D2日``
    day_matches = list(re.finditer(r"(\d{1,2})(?:-(\d{1,2}))?日", text))
    if not day_matches:
        return []

    sessions: List[Tuple[str, str]] = []
    for idx, match in enumerate(day_matches):
        end = match.end()
        next_start = day_matches[idx + 1].start() if idx + 1 < len(day_matches) else len(text)
        region = text[end:next_start]
        times = _parse_times(region)
        day1 = int(match.group(1))
        day2 = int(match.group(2)) if match.group(2) else day1
        if day2 < day1:
            continue
        # also include any time that sits between this day and the NEXT date's
        # weekday phrase (region already starts after this day closure).
        resolved_year = _resolve_year(year, month, day1, day1, base)
        if resolved_year is None:
            continue
        for day in range(day1, day2 + 1):
            if not (1 <= day <= _days_in_month(resolved_year, month)):
                continue
            if not times:
                continue  # no concrete time -> no-guess, drop session
            event_date = f"{resolved_year:04d}-{month:02d}-{day:02d}"
            for time_ in times:
                sessions.append((event_date, time_))
    return sessions


# ---------------------------------------------------------------------------
# Detail parsing (source_url page)
# ---------------------------------------------------------------------------

def _clean_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    text = re.sub(r"<[^>]+>", "", value)
    text = _html.unescape(text)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text)
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return text or None


def _clean_inline(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    text = re.sub(r"<[^>]+>", "", value)
    text = _html.unescape(text)
    text = " ".join(text.split())
    return text or None


def _extract_field(html_text: str, label: str) -> Optional[str]:
    match = re.search(
        re.escape(label) + r"\s*[:：]\s*([^<\n]+)", html_text)
    return _clean_inline(match.group(1)) if match else None


def _extract_hidden(html_text: str, hid_id: str) -> Optional[str]:
    match = re.search(
        r'id\s*=\s*"' + re.escape(hid_id) + r'"[^>]*value\s*=\s*"([^"]*)"',
        html_text)
    if match:
        return match.group(1).strip() or None
    return None


_PROGRAMME_FOOTER_MARKERS = (
    "曲目以演出当日为准",
    "演出曲目及顺序以现场实际为准",
    "subject to change",
    "作品简介",
    "艺术家简介",
    "活动支持",
)


def _extract_programme(html_text: str) -> Optional[str]:
    """Extract the repertoire block (CN+EN) and stop cleanly at its footer.

    The repertoire heading on the venue's detail pages is the literal string
    ``演出节目单`` — NOT the bare ``演出曲目``, which only appears in the
    mandatory footer caveat "以上演出曲目及顺序以现场实际为准" (and in the
    24246-style ``演出曲目Programme`` heading). Anchoring on the bare
    ``演出曲目`` (Task A / real-run verification) first hit the footer caveat and
    captured the ticket-meta/JS boilerplate instead of the real repertoire.
    Prefer ``演出节目单``; fall back to ``演出曲目`` for pages that use it as a
    true heading (24246).
    """
    start = html_text.find("演出节目单")
    if start < 0:
        start = html_text.find("演出曲目")
    if start < 0:
        return None
    seg = html_text[start:]
    for marker in _PROGRAMME_FOOTER_MARKERS:
        pos = seg.find(marker, 1)  # start at 1 so the heading itself never matches
        if pos >= 0:
            # The footer caveat often follows a leading "*以上"; back up past it
            # so the page-footer text never leaks into the repertoire.
            seg = seg[:pos]
            break
    text = _clean_text(seg)
    if not text:
        return None
    # Trim a residual leading footer fragment ("*以上" / "＊以上") if the footer
    # marker itself was not present to cut on.
    text = re.sub(r"\s*[＊*]\s*以上\s*$", "", text)
    return text


# Personnel role tokens used to build a compact performers value for pages whose
# ``page-text`` block is a single unclosed <div> (no <div>...</div> pairings).
_PERFORMER_ROLE_WORDS = (
    "总导演", "执行导演", "副导演", "导演", "指挥", "音乐总监",
    "钢琴艺术指导", "声乐艺术指导", "艺术指导", "歌剧指导", "主演",
    "领衔主演", "舞美设计", "灯光设计", "服装设计", "编舞", "编剧", "作曲",
)


def _extract_personnel_names(seg_text: str) -> Optional[str]:
    """Compact performers value from the ``主创主演介绍`` block.

    Matches stable personnel lines found on the venue detail pages:
    * bare-role lines:   ``总导演 张海庆`` / ``指挥 黄敬一`` / ``钢琴艺术指导 符瀛``
    * cast lines:        ``徐志摩饰演者 孙越 （男高音）``

    Returns a compact ``名字（角色）`` list or None if no personnel signal found.
    """
    role_re = "|".join(_PERFORMER_ROLE_WORDS)
    pieces: list[str] = []
    # (a) cast lines: <role>饰演者 <name>
    for m in re.finditer(
            r"([一-龥、·A-Za-z]{1,16})饰演者\s*([一-龥·]{1,8})",
            seg_text):
        role, name = m.group(1), m.group(2)
        entry = f"{name}（{role}饰演者）"
        if entry not in pieces:
            pieces.append(entry)
    # (b) bare-role lines: <role> <name>  (skip already-captured names)
    cast_names = {n for _, n in
                  re.findall(r"([一-龥、·A-Za-z]{1,16})饰演者\s*([一-龥·]{1,8})",
                             seg_text)}
    for m in re.finditer(
            rf"({role_re})\s+([一-龥·]{{1,8}})", seg_text):
        role, name = m.group(1), m.group(2)
        if name in cast_names:
            continue
        entry = f"{name}（{role}）"
        if entry not in pieces:
            pieces.append(entry)
    if pieces:
        return " | ".join(pieces)
    return None


def _extract_performer_intro(html_text: str) -> Optional[str]:
    """Best-effort performer line: ``performers`` is the artist/performer bio.

    The bio lives in the ``<li id="page-text">`` section before the repertoire
    block. Two DOM shapes appear across the venue's pages:

    * 24246-style: the section holds well-formed ``<div>...</div>`` paragraphs;
      take the first substantive one (skipping ticket-meta blocks that live in
      an earlier section).
    * 24244-style: the section is a single giant UNCLOSED ``<div>`` (1 open, 0
      close), so the div-pairing regex yields nothing; fall back to a compact
      personnel summary (主创主演介绍: 导演/指挥/艺术指导/演员), then to the
      leading prose.
    """
    anchor = html_text.find('id="page-text"')
    if anchor < 0:
        anchor = html_text.find('page-text')
    if anchor < 0:
        return None
    seg = html_text[anchor:]
    cut = seg.find("演出节目单")
    if cut < 0:
        cut = seg.find("演出曲目")
    if cut >= 0:
        seg = seg[:cut]
    # 1) well-formed <div> paragraphs (24246-style): first substantive bio line.
    divs = re.findall(r"<div[^>]*>(.*?)</div>", seg, re.S)
    skip = ("开票时间", "演出时长", "每人一券", "每人限购", "温馨提示", "注意事项",
            "选择日期查询当天演出节目")
    for div in divs:
        text = _clean_inline(div)
        if not text:
            continue
        if any(token in text for token in skip):
            continue
        if 20 < len(text) <= 400:
            return text
    # 2) single-unclosed-<div> page: compact personnel summary, else lead prose.
    text = _clean_text(seg)
    if text:
        names = _extract_personnel_names(text)
        if names:
            return names
        return text[:400]
    return None


class _Detail:
    __slots__ = ("title", "program", "performers", "price_text", "venue_hall",
                 "date_text", "hid_state_id", "hid_price_info_id")

    def __init__(self, title, program, performers, price_text, venue_hall,
                 date_text, hid_state_id, hid_price_info_id):
        self.title = title
        self.program = program
        self.performers = performers
        self.price_text = price_text
        self.venue_hall = venue_hall
        self.date_text = date_text
        self.hid_state_id = hid_state_id
        self.hid_price_info_id = hid_price_info_id


def parse_detail(html_text: str) -> _Detail:
    """Parse the `/piao/4/<id>.html` page into a lightweight detail object."""
    title = _extract_hidden(html_text, "HidName")
    if not title:
        tm = re.search(r'<ol[^>]*id="ticketname"[^>]*>(.*?)</ol>', html_text, re.S)
        title = _clean_inline(tm.group(1)) if tm else None
    program = _extract_programme(html_text)
    performers = _extract_performer_intro(html_text)
    price = _extract_field(html_text, "票价")
    venue_hall = _extract_field(html_text, "地点")
    date_text = _extract_field(html_text, "时间")
    hid_state = _extract_hidden(html_text, "HidStateId")
    hid_price = _extract_hidden(html_text, "HidPriceInfoId")
    return _Detail(title, program, performers, price, venue_hall, date_text,
                   hid_state, hid_price)


def split_venue_hall(venue_hall_text: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """Split ``广州大剧院 实验剧场``/``广州大剧院+实验剧场``/``歌剧厅`` -> (venue, hall).

    The frozen ``normalize.split_venue`` ignores these halls, so gzdjy splits
    itself. Discovery rows separate venue and hall with ``+``; detail pages with a
    space. Defaults venue to ``广州大剧院`` for anything under its catalogue.
    """
    if not venue_hall_text:
        return None, None
    text = venue_hall_text.strip()
    for hall in KNOWN_GZDJY_HALLS:
        if text.endswith(hall):
            base = text[: -len(hall)].rstrip(" +-–")
            return (base or "广州大剧院"), hall
    return text.rstrip(" +-–") or None, None


def _map_ticket_status(hid_state_id: Optional[str], on_sale: Optional[bool],
                       price_text: Optional[str]) -> str:
    """Conservative ticket mapping (Task A §8): never infer ON_SALE without a
    verified per-scene buy state. Per-scene ``GetStrPriceInfoByTicketId`` is
    empty this session, so only explicit negative states map; everything else
    stays UNKNOWN."""
    # Explicit negative states from the source text / state id.
    if hid_state_id in {"3"}:  # 停售
        return TicketStatus.NOT_ON_SALE
    # Pre-sale (1) / on-sale (2) labels are project-level markers and do not
    # establish a verified per-scene buy state here -> UNKNOWN, not ON_SALE.
    return TicketStatus.UNKNOWN


# ---------------------------------------------------------------------------
# Build events
# ---------------------------------------------------------------------------

def _dedup_parallel_sessions(sessions: List[Tuple[str, str]]) -> List[Tuple[str, str]]:
    """Remove exact duplicate (date, time) pairs within one programme's split so
    each concrete session is emitted once (F-id identity is per session)."""
    seen = set()
    out = []
    for pair in sessions:
        if pair not in seen:
            seen.add(pair)
            out.append(pair)
    return out


def build_program_events(program: DiscoveredProgram, today: Optional[date] = None
                         ) -> List[Event]:
    """Build one Event per concrete session from Discovery row data only.

    Uses the discovery row's date_text (client-side filtered against ``today``),
    category prefilter applied upstream. ticket_status stays UNKNOWN (per-scene
    state not verified). Detail fetch is optional enrichment (see
    ``build_events_from_detail``); this path is used by the offline discovery
    fixture when no detail page is needed.
    """
    base = today or date.today()
    sessions = _dedup_parallel_sessions(split_sessions(program.date_text, base))
    events: List[Event] = []
    for event_date, start_time in sessions:
        if event_date < base.isoformat():
            continue  # client-side past gate (IsHistory is unreliable)
        candidate = RawCandidate(
            source=SOURCE_NAME,
            source_url=program.source_url,
            raw_title=program.title,
            raw_date_text=f"{event_date} {start_time}",
            raw_venue_text=program.venue_hall,
            raw_performer_text=None,
            raw_program_text=None,
            raw_price_text=program.price_text,
            raw_ticket_status=None,
            raw_page_content="",
        )
        event = build_event(candidate, city="广州", year_hint=int(event_date[:4]))
        _apply_gzdjy_overrides(event)
        events.append(event)
    return events


def build_events_from_detail(program: DiscoveredProgram, detail: _Detail,
                             today: Optional[date] = None) -> List[Event]:
    """Build one Event per concrete session using the detail page enrichment
    (programme, performer bio, clean price) plus the discovery row for the rest.

    The venue/hall and price come from the detail page when present (cleaner
    than discovery text); the date/session structure comes from the detail page's
    ``时间：`` when it matches the row, else the discovery ``date_text``.
    """
    base = today or date.today()
    # Prefer the detail ``时间：`` (single primary session, may be multi-session),
    # else fall back to the discovery row's date_text.
    source_date_text = detail.date_text or program.date_text
    sessions = _dedup_parallel_sessions(split_sessions(source_date_text, base))
    venue, venue_hall = split_venue_hall(detail.venue_hall or program.venue_hall)
    price = detail.price_text or program.price_text
    events: List[Event] = []
    for event_date, start_time in sessions:
        if event_date < base.isoformat():
            continue
        candidate = RawCandidate(
            source=SOURCE_NAME,
            source_url=program.source_url,
            raw_title=detail.title or program.title,
            raw_date_text=f"{event_date} {start_time}",
            raw_venue_text=(venue or "") + " " + (venue_hall or ""),
            raw_performer_text=detail.performers,
            raw_program_text=detail.program,
            raw_price_text=price,
            raw_ticket_status=None,
            raw_page_content="",
        )
        event = build_event(candidate, city="广州", year_hint=int(event_date[:4]))
        # Override venue/hall with the split values, regen event_id so the
        # fingerprint reflects the FINAL venue (mirrors SHOAC), re-validate.
        event.venue = venue
        event.venue_hall = venue_hall
        event.ticket_status = _map_ticket_status(
            detail.hid_state_id, program.on_sale, price)
        event.event_id = make_event_id(
            event.city or "", event.event_date or "", event.start_time or "",
            event.venue or "", event.event_name or "",
            source=event.source or "", source_url=event.source_url or "",
        )
        validate(event)
        apply_lifecycle(event, discovery_title=event.event_name)
        events.append(event)
    return events


def _apply_gzdjy_overrides(event: Event) -> None:
    """Non-detail build path: split venue/hall + conservative ticket state."""
    venue, venue_hall = split_venue_hall(event.venue)
    event.venue = venue
    event.venue_hall = venue_hall
    event.ticket_status = TicketStatus.UNKNOWN
    event.event_id = make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
        source=event.source or "", source_url=event.source_url or "",
    )
    validate(event)
    apply_lifecycle(event, discovery_title=event.event_name)


# ---------------------------------------------------------------------------
# Live fetch (real mode)
# ---------------------------------------------------------------------------

def fetch_discovery(today: Optional[date] = None,
                    fetcher: Optional[Callable[[str], bytes]] = None
                    ) -> List[DiscoveredProgram]:
    """Fetch the full catalogue using a verified working page size and return
    all unique programmes (paginate-until-clean-empty).

    ``fetcher`` mirrors ``_post_search``'s seam (a ``payload -> bytes`` callable)
    so tests can inject page responses offline; defaults to the live endpoints.

    Read protocol (M7-G Phase 3):
      * Each page uses ``_WORKING_PAGE_SIZE == 5`` — the empirically verified
        COMPLETE-enumeration size (PS=10 page-2 returns a degenerate empty
        envelope and MISSES programmes; PS>=20 already fails on page 1). The old
        default of 20 silently produced ok_zero.
      * Enumeration stops ONLY on a clean empty page or a page with no NEW unique
        programme id — it never trusts ``total``/``pages`` to decide when to stop.
      * A page-1 empty response whose envelope still claims ``total > 0`` is a
        DEGENERATE/anomalous read (not a real empty catalogue): it is raised as
        ``GZDJYError`` so the caller reports a read failure (State A) instead of
        misreporting a false ``ok_zero``.
      * Stability of dedup is by ``program_id`` (the discovery identity), so
        repeated pages / repeated programmes never produce duplicate Events.
    """
    programs: List[DiscoveredProgram] = []
    seen: set = set()
    page = 1
    while True:
        result = _post_search(
            page, page_size=_WORKING_PAGE_SIZE, fetcher=fetcher)
        rows = result.rows
        # Honest anomaly guard: an empty first page while the catalogue claims
        # records is a read defect, not an empty catalogue.
        if page == 1 and not rows:
            total = int(result.total) if _is_int(result.total) else 0
            if total > 0:
                raise GZDJYError(
                    "searchV5: page-1 returned 0 rows while total="
                    f"{total} (degenerate empty envelope / pagination anomaly); "
                    "refusing to report an empty catalogue")
        if not rows:
            break  # clean terminal page (after data seen)
        new = 0
        for program in discover(rows):
            if program.program_id in seen:
                continue
            seen.add(program.program_id)
            programs.append(program)
            new += 1
        if new == 0:
            break  # repeated page with no new unique programme -> stop
        page += 1
    return programs


def _is_int(value: Optional[str]) -> bool:
    if value is None:
        return False
    try:
        int(value)
        return True
    except (TypeError, ValueError):
        return False


def fetch_detail_page(program: DiscoveredProgram) -> Optional[_Detail]:
    """Fetch + parse the per-program detail page; returns None if no url or not 200."""
    if not program.detail_url:
        return None
    url = program.source_url or f"{DETAIL_BASE}{program.detail_url}"
    request = Request(url, headers={"User-Agent": DEFAULT_HEADERS["User-Agent"]},
                      method="GET")
    try:
        with urlopen(request, timeout=25) as resp:
            if resp.status != 200:
                return None
            html_text = resp.read().decode("utf-8", "replace")
    except Exception:
        return None
    return parse_detail(html_text)
