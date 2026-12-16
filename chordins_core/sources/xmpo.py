"""厦门爱乐乐团 xmpo.org Adapter（官方乐团演出，结构化新闻/演出清单）。

数据源
------
``GET http://www.xmpo.org/Ajax/NewsList.ashx?TypeId=10001&Page=N&PageSize=30&WebSiteID=10001``
返回 JSON：``{"success":1,"total":224,"nexttotal":30,"data":{"page":...,"expiredPage":...,
"items":[...]}}``。``data.items`` 30 条/页（分页按 Page 推进，直到无未来场次）。

每 item 字段（实测 2026-12-16 快照）：
  * ``AddDate`` ``"YYYY.MM.DD"`` —— **演出日期**（对齐 Content 内日期）
  * ``Source`` ``"19:30 PM"`` —— 开演时分
  * ``Title`` / ``Content`` —— 标题 + 正文
  * ``Content`` 富结构化：`2026年12月25日（周五）19:30 ... 指挥：... 钢琴：... 演奏：
    厦门爱乐乐团 地点：厦门国际会议中心音乐厅 ——音乐会曲目—— <作曲+曲目>`
    → 可提取 performers / venue / **曲目（program，含作曲家证据）**。
  * ``ID``、``Image``

契约要点（实测）：
  * 该 feed 是**新闻/演出混合**（224 总条，倒序）：含历史音乐会、非演出公告（如「全球招募」
    青年指挥培养项目，日期为区间、无曲目）。
  * **past-date gate 客户端执行**：仅 >= today 且确有具体单日演出的 item 产 Event；
    日期区间 / 无源时分的非演出公告不产。
  * **反爬间歇**：直连 API 曾 200（2026-12-16 06:16 快照），后转 403（本会话复核）。
    403 = 来源鉴权挑战 → 如实记为 fetch 失败（不猜测、不静默空集）；离线用 fixture 验证。

Event 构建（对齐 snpac：RawCandidate -> build_event -> lifecycle；冻结 Core）。
  * performers/program 从 Content 提取（词性截取：指挥/独奏/演奏/地点/曲目段），
    供冻结 ``classify`` 判定 music_scope（Content 载有作曲家证据，供更准分类）。
  * 分类诚实：music_scope 以冻结 classify 为准；唱歌/非演出不强标。
  * ticket_status 默认 **UNKNOWN**（新闻 feed 无购票状态，不推断）。
  * 城市=厦门（CITY_TZ/"厦门" 已支持）。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Callable, List, Optional
from urllib.request import Request, urlopen

from chordins_core.models.event import Event, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle

SOURCE_NAME = "xmpo"
CITY = "厦门"
LIST_URL = "http://www.xmpo.org/Ajax/NewsList.ashx"
TYPE_ID = "10001"
WEBSITE_ID = "10001"
PAGE_SIZE = 30
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json,text/plain,*/*",
    "Referer": "http://www.xmpo.org/cn/Index.aspx",
}


class SourceAccessError(RuntimeError):
    """来源鉴权/反爬失败（如 HTTP 403）—— 如实上报，不当作空结果。"""


@dataclass
class ConcertItem:
    """xmpo 一条结构化演出记录（仅未来/单日演出推进）。"""
    id: int
    title: str
    event_date: str          # YYYY-MM-DD（由 AddDate 规范化）
    start_time: Optional[str]  # HH:MM（Source 解析）
    performers: Optional[str]
    program: Optional[str]
    venue: Optional[str]
    source_url: str


# AddDate "2026.12.25" -> "2026-12-25"
_ADD_DATE_RE = re.compile(r"^\s*(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})\s*$")
# Source "19:30 PM" -> "19:30"
_SOURCE_RE = re.compile(r"(\d{1,2}):(\d{2})")


def _norm_date(add_date: Optional[str]) -> Optional[str]:
    if not add_date:
        return None
    m = _ADD_DATE_RE.match(add_date)
    if not m:
        return None
    return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"


def _norm_time(source: Optional[str]) -> Optional[str]:
    if not source:
        return None
    m = _SOURCE_RE.search(source)
    if not m:
        return None
    hh = int(m.group(1))
    mm = int(m.group(2))
    if 0 <= hh <= 23 and 0 <= mm <= 59:
        return f"{hh:02d}:{mm:02d}"
    return None


def _extract_location(content: str) -> Optional[str]:
    # 地点：<venue>（——/换行/标点 终止，避免吞掉后续「音乐会曲目」段）
    for pat in (r"地点\s*[:：]\s*([^\s——，,。；;\n]+)",
                r"地点\s*[:：]\s*([^\s——，,。；;\n]+)"):
        m = re.search(pat, content)
        if m:
            return m.group(1).strip()
    return None


def _extract_program(content: str) -> Optional[str]:
    """提取「——音乐会曲目——」之后的曲目段（含作曲家），供冻结 classify 作曲证据。"""
    for sep in ("——音乐会曲目——", "——音乐会曲目——", "音乐会曲目", "曲目——"):
        idx = content.find(sep)
        if idx >= 0:
            tail = content[idx + len(sep):].strip()
            if tail:
                return tail
    return None


def _extract_performers(content: str) -> Optional[str]:
    """提取指挥/独奏等 performer 文本（词性截取：指挥/钢琴/小提琴/大提琴/长号/…：人名）。"""
    parts = []
    for key in ("指挥", "钢琴", "小提琴", "大提琴", "长号", "单簧管", "双簧管",
                "女高音", "女中音", "男高音", "男中音", "低音提琴", "手风琴", "笙"):
        m = re.search(key + r"[:：]\s*([^，,。；;\n]+)", content)
        if m:
            parts.append(key + " " + m.group(1).strip())
    return "；".join(parts) if parts else None


def parse_items(payload: dict) -> List[dict]:
    """从 NewsList.ashx payload 取 items（防御 data 字符串/字典变体）。"""
    data = payload.get("data")
    if isinstance(data, dict):
        return data.get("items") or []
    if isinstance(data, list):
        # 旧/变体结构：items 可能嵌套
        for it in data:
            if isinstance(it, dict) and "items" in it:
                return it.get("items") or []
    return []


def item_to_concert(it: dict) -> Optional[ConcertItem]:
    """单条 item -> ConcertItem；非单日演出/缺日期 返回 None（不上报为 Event）。"""
    ed = _norm_date(it.get("AddDate"))
    if not ed:
        return None
    return ConcertItem(
        id=it.get("ID"),
        title=(it.get("Title") or "").strip(),
        event_date=ed,
        start_time=_norm_time(it.get("Source")),
        performers=_extract_performers(it.get("Content") or ""),
        program=_extract_program(it.get("Content") or ""),
        venue=_extract_location(it.get("Content") or ""),
        source_url=f"{LIST_URL}#entry-{it.get('ID')}",
    )


def build_concert_events(items: List[dict], today: Optional[date] = None,
                         ) -> List[Event]:
    """把 xmpo items 映射为具体 Event（仅未来单日演出）。

    过滤：
      * AddDate 缺失/非法 -> 不产（含区间公告 THE UPBEAT 等）。
      * event_date < today -> 历史，丢弃（past gate）。
      * 无 start_time 的公告/录入 -> 不产（无具体场次，对齐「不把占位/区间当 Event」）。
      * past 场次（莫扎特/拉赫玛尼诺夫等历史音乐会）不入候选。
    分类由冻结 classify(program, performers, title) 判定；ticket_status=UNKNOWN。
    """
    base = today or date.today()
    base_iso = base.isoformat()
    events: List[Event] = []
    for it in items:
        c = item_to_concert(it)
        if c is None:
            continue
        if c.event_date < base_iso:
            continue
        if not c.start_time:
            continue  # 无具体场次（公告/区间）不产
        events.append(_build_one(c))
    return events


def _build_one(c: ConcertItem) -> Event:
    raw_venue = c.venue or ""
    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=c.source_url,
        raw_title=c.title,
        raw_date_text=f"{c.event_date} {c.start_time or ''}".strip(),
        raw_venue_text=raw_venue,
        raw_performer_text=c.performers,   # Content 词性提取（演奏者/指挥/独奏）
        raw_program_text=c.program,        # Content 曲目段（作曲家证据）
        raw_price_text=None,
        raw_ticket_status=None,
        raw_page_content="",
    )
    event = build_event(candidate, city=CITY, year_hint=int(c.event_date[:4]))
    event.ticket_status = TicketStatus.UNKNOWN
    event.event_id = make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
        source=event.source or "", source_url=event.source_url or "",
    )
    apply_lifecycle(event, discovery_title=event.event_name)
    return event


def _default_fetch(req: Request) -> bytes:
    with urlopen(req, timeout=30) as resp:
        return resp.read()


def _build_list_url(page: int) -> str:
    q = (f"TypeId={TYPE_ID}&Page={page}&PageSize={PAGE_SIZE}&WebSiteID={WEBSITE_ID}")
    return f"{LIST_URL}?{q}"


def fetch_future_events(today: Optional[date] = None,
                        max_pages: int = 12,
                        fetcher: Optional[Callable[[Request], bytes]] = None,
                        ) -> List[Event]:
    """抓取全部未来单日演出，直到一页无未来场次或 page 上限。

    HTTP 403 反爬 → 抛 ``SourceAccessError``（如实上报，不当作空）。
    """
    base = today or date.today()
    base_iso = base.isoformat()
    fetch = fetcher or _default_fetch
    events: List[Event] = []
    for page in range(1, max_pages + 1):
        url = _build_list_url(page)
        req = Request(url, headers=DEFAULT_HEADERS)
        try:
            raw = fetch(req)
        except Exception as exc:
            if "403" in str(exc):
                raise SourceAccessError(
                    f"xmpo API 403 (anti-bot wtime/wtoken); page={page}") from exc
            raise
        payload = json.loads(raw.decode("utf-8", errors="replace"))
        items = parse_items(payload)
        page_had_future = False
        for it in items:
            c = item_to_concert(it)
            if c is None or c.event_date < base_iso:
                continue
            page_had_future = True
            if c.start_time:
                events.append(_build_one(c))
        if not page_had_future:
            break  # 本页已无未来场次，停止翻页
    return events
