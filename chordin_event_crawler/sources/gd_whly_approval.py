"""广东省文旅厅 官方审批（营业性演出准予许可）候选信息最小解析 (Task D).

Reads the 广东省文化和旅游厅 审批结果公告 (`https://whly.gd.gov.cn/audit_newspjggg/`)
— a stable, paginated (≥113 pages, 20 rows/page) official catalogue — and
parses each 营业性演出准予许可决定 into an **approval candidate record**.
This is a *candidate / early-lead* layer for Guangdong (Shenzhen / Guangzhou /
Foshan…), intentionally NOT an Event source:

  * An ApprovalCandidate is NEVER built into a pipeline Event and NEVER enters a
    recommendation — approval ≠ confirmed performance (可变更/取消), and the
    page carries no programme/ticket/performer/session-time structure.
  * Every field is taken from the page evidence; anything not present is left
    missing. URLs come from hrefs literally on the page (index detail links and
    ``index_N.html`` page links) — nothing is guessed or concatenated.
  * The city is read from the ``演出场所`` address prefix (e.g. "广东省深圳市…")
    against a bounded known-city set; an unknown city stays None (no guessing).
  * ``maybe_classical`` is an informational keyword hint for candidate triage,
    never an authoritative music_scope and never feeds recommendation logic.

Boundaries: zero Frozen Core changes; zero current_run.json / delivery writes;
no auto-merge with first-party Events (SZYYT/SZSO/SZBO later); minimal surface,
not a general approval-platform crawler.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field as dc_field
from typing import Callable, Dict, List, Optional, Tuple
from urllib.parse import urljoin

from urllib.request import Request, urlopen

SOURCE_NAME = "gd_whly_approval"          # 广东省级官方地区 (not Guangzhou-specific)
SOURCE_REGION = "广东"
PAGE_SIZE = 20
INDEX_URL = "https://whly.gd.gov.cn/audit_newspjggg/index.html"
DEFAULT_HEADERS = {"User-Agent": "Mozilla/5.0 (Chordins gd-whly-approval minimal parser)"}

# A 营业性演出 decision detail post is titled with this fixed prefix.
_PERFORMANCE_PREFIX = "广东省营业性演出准予许可决定"

# Bounded known Guangdong admin cities (prefecture-level + common county-level
# that appear). Extraction matches "广东省<city>" at the start of the address;
# unknown city -> None (never guessed).
_GD_CITIES = (
    "广州", "深圳", "珠海", "汕头", "佛山", "韶关", "湛江", "肇庆", "江门",
    "茂名", "惠州", "梅州", "汕尾", "河源", "阳江", "清远", "东莞", "中山",
    "潮州", "揭阳", "云浮", "顺德",
)

# Informational classical keyword hint (NOT a classifier; candidate triage only).
_CLASSICAL_KEYWORDS = (
    "交响", "音乐会", "独奏", "室内乐", "管弦", "乐团", "钢琴", "弦乐",
    "重奏", "新年音乐会", "歌剧", "协奏曲", "咏叹调",
)


@dataclass(frozen=True)
class IndexEntry:
    """One detail link on an index page."""
    post_id: str
    title: str
    url: str                     # absolute content URL (from the page href)
    is_performance: bool         # title starts with 广东省营业性演出准予许可决定


@dataclass(frozen=True)
class IndexPage:
    entries: Tuple[IndexEntry, ...]
    page_number: Optional[int]   # current page (1-based), None if unknown
    page_urls: Tuple[str, ...]   # absolute index_N.html urls literally on the page
    next_page_url: Optional[str]


@dataclass(frozen=True)
class ApprovalCandidate:
    """One 营业性演出准予许可决定, as a candidate record (never an Event)."""
    approval_id: Optional[str]              # 证号
    project_name: Optional[str]             # 演出名称
    organizer: Optional[str]                # 举办单位
    city: Optional[str]                     # 举办城市 (from 演出场所 address prefix)
    venue_address: Optional[str]            # 演出场所 (raw)
    local_show_date: Optional[str]          # 本地演出日期 (ISO YYYY-MM-DD)
    approval_date: Optional[str]            # 审批日期 (decision date)
    performer_count: Optional[str]          # 演员人数   e.g. "128（人）"
    decision_kind: Optional[str]            # 许可/备案事项
    entry_stay: Optional[str]               # 入境停留日期 (optional, raw)
    source_url: str                         # detail page url (real, from index href)
    maybe_classical: bool = False           # informational keyword hint only


# ---------------------------------------------------------------------------
# Index parsing
# ---------------------------------------------------------------------------

_DETAIL_RE = re.compile(r"/audit_newspjggg/content/post_(\d+)\.html[^>]*>(.*?)</a>",
                        re.S)
# Pagination anchors are explicit on the real pages:
#   <a class="current" href=".../index.html">1</a>
#   <a class="next"    href=".../index_2.html">下一页</a>
#   <a class="last"    href=".../index_113.html">最后一页</a>
_CURRENT_RE = re.compile(r'<a\s+class="current"[^>]*href="([^"]*)"[^>]*>\s*(\d+)\s*</a>')
_NEXT_RE = re.compile(r'<a\s+class="next"[^>]*href="([^"]*)"[^>]*>')
_LAST_RE = re.compile(r'<a\s+class="last"[^>]*href="([^"]*)"[^>]*>')


def parse_index(html: str, base_url: str) -> IndexPage:
    """Parse an audit index page into detail entries + page-navigation links.

    Detail links come from ``post_<id>.html`` hrefs; only entries whose title
    starts with the 营业性演出 prefix are flagged ``is_performance``. The current
    page number and the ``下一页`` target are read from the explicit
    ``class="current"`` / ``class="next"`` anchors — never guessed or
    concatenated.
    """
    entries: List[IndexEntry] = []
    seen: set = set()
    for match in _DETAIL_RE.finditer(html or ""):
        pid = match.group(1)
        title = _clean_inline(match.group(2))
        url = urljoin(base_url, f"/audit_newspjggg/content/post_{pid}.html")
        if pid in seen:
            continue
        seen.add(pid)
        entries.append(IndexEntry(
            post_id=pid, title=title, url=url,
            is_performance=title.startswith(_PERFORMANCE_PREFIX),
        ))

    cur_anchors = _CURRENT_RE.findall(html or "")
    cur = int(cur_anchors[0][1]) if cur_anchors else 1
    next_href = _NEXT_RE.search(html or "")
    next_url = urljoin(base_url, next_href.group(1)) if next_href else None
    last_anchors = _LAST_RE.findall(html or "")
    last_url = urljoin(base_url, last_anchors[0]) if last_anchors else None

    return IndexPage(
        entries=tuple(entries),
        page_number=cur,
        page_urls=(last_url,) if last_url else (),
        next_page_url=next_url,
    )


# ---------------------------------------------------------------------------
# Detail parsing
# ---------------------------------------------------------------------------

# The detail body renders as a definition block of label/value pairs. We parse
# from the cleaned text where a label line is immediately followed by its value.
_DETAIL_FIELDS = ("演出名称", "举办单位", "证号", "演员人数", "本地演出日期",
                  "演出场所", "许可/备案事项", "入境停留日期")


def _clean_inline(text: Optional[str]) -> str:
    if not text:
        return ""
    import html as _html
    text = _html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _detail_lines(html: str) -> List[str]:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html or "", flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", "\n", text)
    text = text.replace("&nbsp;", " ")
    return [re.sub(r"\s+", " ", ln).strip() for ln in text.split("\n")
            if ln.strip()]


def extract_city(venue_address: Optional[str]) -> Optional[str]:
    """City from the venue-address prefix ``广东省<市>…``; None if unknown."""
    if not venue_address:
        return None
    addr = venue_address.strip()
    if addr.startswith("广东省"):
        rest = addr[len("广东省"):]
        for city in _GD_CITIES:
            if rest.startswith(city):
                return city
    return None


def is_maybe_classical(project_name: Optional[str]) -> bool:
    """Informational classical keyword hint (candidate triage only, NOT scope)."""
    if not project_name:
        return False
    return any(kw in project_name for kw in _CLASSICAL_KEYWORDS)


def parse_detail(html: str, source_url: str) -> Optional[ApprovalCandidate]:
    """Parse one 营业性演出准予许可决定 detail page.

    Returns None when the page is not a recognised performance decision (e.g.
    文物局 relic-approval notices that share the same content/list surface).
    """
    title = _detail_title(html)
    if title is None or not title.startswith(_PERFORMANCE_PREFIX):
        return None

    lines = _detail_lines(html)
    values: Dict[str, Optional[str]] = {}
    for i, ln in enumerate(lines):
        if ln in _DETAIL_FIELDS and i + 1 < len(lines):
            v = lines[i + 1]
            if not _looks_like_value(v):
                continue
            values[ln] = _clean_inline(v)

    approval_date = _find_approval_date(lines)
    venue_address = values.get("演出场所")
    project_name = values.get("演出名称")
    return ApprovalCandidate(
        approval_id=_clean_inline(values.get("证号")) or None,
        project_name=project_name,
        organizer=_clean_inline(values.get("举办单位")) or None,
        city=extract_city(venue_address),
        venue_address=venue_address,
        local_show_date=_normalize_iso_date(values.get("本地演出日期")),
        approval_date=approval_date,
        performer_count=_clean_inline(values.get("演员人数")) or None,
        decision_kind=_clean_inline(values.get("许可/备案事项")) or None,
        entry_stay=_clean_inline(values.get("入境停留日期")) or None,
        source_url=source_url,
        maybe_classical=is_maybe_classical(project_name),
    )


def _detail_title(html: str) -> Optional[str]:
    m = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.S)
    if not m:
        return None
    title = _clean_inline(m.group(1))
    # title is "<post title>_审批结果公告_广东省文化和旅游厅"; keep the prefix.
    return title.split("_审批结果公告_")[0] if "_审批结果公告_" in title else title


def _looks_like_value(text: str) -> bool:
    """A value line is a real value, not a nav/label/footer fragment."""
    if not text:
        return False
    if text in _DETAIL_FIELDS:
        return False
    if text.startswith(("广东省文化和旅游厅", "时间", "来源", "长者助手")):
        return False
    return True


def _find_approval_date(lines: List[str]) -> Optional[str]:
    """The decision date is the ISO date line immediately AFTER the authority
    signature line ``广东省文化和旅游厅`` (e.g. the ``2026-11-06`` that follows
    the venue/footer block). Source evidence, not a guess."""
    for i, ln in enumerate(lines):
        if ln == "广东省文化和旅游厅" and i + 1 < len(lines):
            nxt = lines[i + 1]
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", nxt):
                return nxt
    return None


_YYYYMMDD = re.compile(r"(\d{4}-\d{2}-\d{2})")


def _normalize_iso_date(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    m = _YYYYMMDD.search(text)
    return m.group(1) if m else None


# ---------------------------------------------------------------------------
# Fetching (standard urllib, GET of SSR html)
# ---------------------------------------------------------------------------

def fetch_index(page_url: str = INDEX_URL,
                fetcher: Optional[Callable[[str], str]] = None) -> str:
    if fetcher:
        return fetcher(page_url)
    req = Request(page_url, headers=DEFAULT_HEADERS, method="GET")
    with urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8", "replace")


def fetch_detail(url: str,
                 fetcher: Optional[Callable[[str], str]] = None) -> str:
    if fetcher:
        return fetcher(url)
    req = Request(url, headers=DEFAULT_HEADERS, method="GET")
    with urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8", "replace")
