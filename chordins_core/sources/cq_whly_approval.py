"""重庆市文化和旅游发展委员会 官方演出审批候选信息最小解析（Discovery 层，Work Line B）。

Reads the 重庆市文化和旅游发展委员会「文化/行政许可结果」栏目
(`https://whlyw.cq.gov.cn/zwgk_221/fdzdgknr/xzxk/xzxkjg/whxzxkjg/`)
— a stable, weekly-updated, SSR-rendered, paginated official catalogue (404
records, ~2023-07 ~ 2026-12) — and parses each **演出（营业性演出）行政许可批次**
into an :class:`ApprovalCandidate` record.

This is a *candidate / early-lead* (DISCOVERY_ONLY) layer for Chongqing —
**deliberately NOT an Event source**:

  * An ApprovalCandidate is **NEVER** built into a pipeline Event and NEVER
    enters a recommendation — approval ≠ confirmed performance (可变更/取消), and
    the page carries **no wall-clock start time**（详情全文正则扫描 ``\\d{1,2}[:：]\\d{2}``/
    ``开演``/``\\d+时\\d+分`` 均 0 命中）.
  * The only 演出时间 field on the page is a **date区间 or 单日** (e.g.
    ``2026/12/19 至 2026/12/20``, ``2026/12/07 至 2027/06/04``). We record it as
    **date-range semantics only** — we do NOT fabricate a single show date and we
    NEVER fabricate a start_time. Cannot produce Events/M4.
  * Everything is read from the page evidence (index hrefs, table cells); nothing
    is guessed or concatenated.
  * ``maybe_classical`` is an informational keyword hint for candidate triage
    (identifies 国泰艺术中心 independene symphonies), NEVER an authoritative
    music_scope and NEVER feeds recommendation logic.

Index (文化/行政许可结果) -> batch posts: the batch *title* encodes the 行政许可
kind, e.g. ``2026年12月行政许可事项（演出）（11.27-12.3）`` vs 演出机构 / 网文 /
艺术品. We keep only **演出**-kind batches (title matches ``（演出）``).

Batch detail -> table with header
``序号|许可编号|许可对象|许可事项|演出地址|演出时间|许可日期|许可机关``;
each data row is one ApprovalCandidate.

Boundaries (mirror gd_whly_approval): zero Frozen Core changes; zero
current_run.json / delivery writes; no auto-merge with first-party Events
(cqdjy / whqt); minimal surface, not a general approval-platform crawler.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field as dc_field
from typing import Callable, Dict, List, Optional, Tuple
from urllib.parse import urljoin
from urllib.request import Request, urlopen

SOURCE_NAME = "cq_whly_approval"          # 重庆市文旅委 官方审批
SOURCE_REGION = "重庆"
INDEX_URL = ("https://whlyw.cq.gov.cn/zwgk_221/fdzdgknr/xzxk/xzxkjg/whxzxkjg/"
             "index.html")
DEFAULT_HEADERS = {"User-Agent": "Mozilla/5.0 (Chordins cq-whly-approval minimal parser)"}

# 渲染演出类的批次标题前缀（如「2026年12月行政许可事项（演出）（11.27-12.3）」）。
# 与 演出机构/网文/艺术品 区分——只保留「演出」批次。
_BATCH_PERFORMANCE_PATTERN = re.compile(r"行政许可事项（演出）")

# 批次详情正文里的演出表列头（真实页面，见 _phase2_approval/evidence/cq_*batch.html）。
_TABLE_HEADER = ("序号", "许可编号", "许可对象", "许可事项", "演出地址",
                 "演出时间", "许可日期", "许可机关")

# 演出时间列是「日期区间」或「单日」，斜杠格式：2026/12/19 至 2026/12/20。
# 仅作日期区间语义记录，绝不猜钟点。
_DATE_RANGE_SPLIT = re.compile(r"至|——|-|~", re.I)
_SLASH_DATE = re.compile(r"(\d{4})/(\d{1,2})/(\d{1,2})")

# Informational classical keyword hint (candidate triage only, NOT a classifier).
_CLASSICAL_KEYWORDS = (
    "交响", "音乐会", "独奏", "室内乐", "管弦", "乐团", "钢琴", "弦乐",
    "重奏", "新年音乐会", "歌剧", "协奏曲", "咏叹调", "爱乐",
)

# 分页：站点用 JS createPage(_nPageCount, _nCurrIndex, "index", "html") 渲染，
# 页码 URL = index.html（第1页）、index_2.html ... index_N.html。
_PAGECOUNT_RE = re.compile(r"total[^\d]*(\d+)|createPage\(\s*(\d+)\s*,\s*(\d+)\s*,\s*\"(index)\"")
_NO_PAGE_LINK_WRAP = True


@dataclass(frozen=True)
class IndexEntry:
    """一条批次详情链接。"""
    post_id: str
    title: str
    url: str                     # absolute content URL (from the page href)
    is_performance_batch: bool   # title matches （演出）


@dataclass(frozen=True)
class IndexPage:
    entries: Tuple[IndexEntry, ...]
    total_records: Optional[int]     # 总记录（wcm 分页注释）
    total_pages: Optional[int]       # 总页数（createPage 第一参数）
    current_page: Optional[int]      # 1-based（createPage 第三参数+1）

    def next_page_url(self, base_url: str) -> Optional[str]:
        """index_N.html 分页（第1页 index.html，后续 index_2..index_N.html）。

        仅当存在明确的 page count 且当前页 < 总页数时才构造——否则返回 None（不猜）。
        """
        if self.total_pages is None or self.current_page is None:
            return None
        if self.current_page >= self.total_pages:
            return None
        n = self.current_page + 1
        if n == 1:
            return urljoin(base_url, "index.html")
        return urljoin(base_url, f"index_{n}.html")


@dataclass(frozen=True)
class ApprovalCandidate:
    """一条 营业性演出 行政许可记录，作为候选线索（绝不建 Event）。"""
    approval_id: Optional[str]            # 许可编号
    project_name: Optional[str]           # 许可事项（演出名）
    organizer: Optional[str]              # 许可对象（举办单位）
    venue_address: Optional[str]          # 演出地址（raw，含场馆）
    show_date_range: Optional[str]        # 演出时间原始（日期区间/单日；不猜钟点）
    approval_date: Optional[str]          # 许可日期（ISO YYYY-MM-DD）
    authority: Optional[str]              # 许可机关
    source_url: str                       # 批次详情页 url（真实，从 index href 而来）
    row_seq: str                          # 表内序号
    maybe_classical: bool = False         # informational keyword hint only


# ---------------------------------------------------------------------------
# Index parsing
# ---------------------------------------------------------------------------

# 批次详情链接形如 ./202612/t20261208_16548129.html
_BATCH_RE = re.compile(r"href=\"([^\"]*?/(\d{6})/t(\d+)_(\d+)\.html)\"[^>]*>\s*"
                       r"(.*?)\s*</a>", re.S)


def _clean_inline(text: Optional[str]) -> str:
    if not text:
        return ""
    import html as _html
    text = _html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def parse_index(html: str, base_url: str) -> IndexPage:
    """解析「文化/行政许可结果」索引 → 批次条目 + 分页信息。"""
    entries: List[IndexEntry] = []
    seen: set = set()
    for m in _BATCH_RE.finditer(html or ""):
        href, pid = m.group(1), m.group(4)
        title = _clean_inline(m.group(5))
        if pid in seen:
            continue
        seen.add(pid)
        url = urljoin(base_url, href)
        entries.append(IndexEntry(
            post_id=pid,
            title=title,
            url=url,
            is_performance_batch=bool(_BATCH_PERFORMANCE_PATTERN.search(title)),
        ))

    total_records = None
    m = re.search(r"//wcm分页，总记录：\s*(\d+)", html or "")
    if m:
        total_records = int(m.group(1))
    total_pages = None
    current_page = None
    m = re.search(r"createPage\(\s*(\d+)\s*,\s*(\d+)\s*,\s*\"index\"", html or "")
    if m:
        total_pages = int(m.group(1))
        current_page = int(m.group(2)) + 1   # 0-based -> 1-based

    return IndexPage(
        entries=tuple(entries),
        total_records=total_records,
        total_pages=total_pages,
        current_page=current_page,
    )


# ---------------------------------------------------------------------------
# Batch detail parsing
# ---------------------------------------------------------------------------

def _find_approval_table(html: str) -> List[List[str]]:
    """从批次详情正文找到演出表（列头==_TABLE_HEADER）并返回所有数据行 cells。"""
    for tbl in re.findall(r"<table[^>]*>(.*?)</table>", html or "", re.S):
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", tbl, re.S)
        parsed = [_row_cells(r) for r in rows]
        if parsed and parsed[0] == list(_TABLE_HEADER):
            return parsed[1:]
    return []


def _row_cells(row_html: str) -> List[str]:
    cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row_html, re.S)
    out = []
    for c in cells:
        c = re.sub(r"<[^>]+>", " ", c)      # 单元格内常包 <p><span> 等，先剥标签
        out.append(_clean_inline(c))
    return out


def _iso_approval_date(text: Optional[str]) -> Optional[str]:
    """许可日期 '2026/11/27' -> '2026-11-27'；非斜杠 ISO 原样。"""
    if not text:
        return None
    text = text.strip()
    m = _SLASH_DATE.match(text)
    if m:
        y, mo, d = m.groups()
        return f"{y}-{int(mo):02d}-{int(d):02d}"
    m2 = re.fullmatch(r"(\d{4}-\d{2}-\d{2})", text)
    return m2.group(1) if m2 else None


def is_maybe_classical(project_name: Optional[str]) -> bool:
    """Informational classical keyword hint (candidate triage only, NOT scope)."""
    if not project_name:
        return False
    return any(kw in project_name for kw in _CLASSICAL_KEYWORDS)


def parse_batch(html: str, source_url: str) -> List[ApprovalCandidate]:
    """解析一个演出批次详情 → 列表 ApprovalCandidate（每数据行一条）。"""
    rows = _find_approval_table(html)
    out: List[ApprovalCandidate] = []
    for row in rows:
        if len(row) < 8:
            continue
        seq, lic, obj, item, addr, show_time, lic_date, authority = row[:8]
        # 演出时间：仅日期区间/单日语义，绝不猜钟点。
        out.append(ApprovalCandidate(
            approval_id=_clean_inline(lic) or None,
            project_name=_clean_inline(item) or None,
            organizer=_clean_inline(obj) or None,
            venue_address=_clean_inline(addr) or None,
            show_date_range=_clean_inline(show_time) or None,
            approval_date=_iso_approval_date(lic_date),
            authority=_clean_inline(authority) or None,
            source_url=source_url,
            row_seq=_clean_inline(seq) or "",
            maybe_classical=is_maybe_classical(_clean_inline(item)),
        ))
    return out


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


def fetch_batch(url: str,
                fetcher: Optional[Callable[[str], str]] = None) -> str:
    if fetcher:
        return fetcher(url)
    req = Request(url, headers=DEFAULT_HEADERS, method="GET")
    with urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8", "replace")
