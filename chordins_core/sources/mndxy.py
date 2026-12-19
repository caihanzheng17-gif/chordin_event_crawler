"""闽南大戏院 mndxy.org Adapter（厦门，searchV5 票务源）。

与 gzdjy 同属 piaowutong 白标家族：**同一 ASMX ``MService.asmx/searchV5`` 传输契约、
同一行布局、同一 XML 信封**。本 adapter **复用 gzdjy 的通用传输/解析逻辑**
（``_parse_envelope``/``_decode_cell``/``_ROW_*``/``split_venue_hall``），仅提供
闽南专属的 URL / OrgId / SiteId 与 source_url 溯源 —— 不复制新基础设施。

契约事实（实测 2026-12-16 快照；同 gzdjy 白标 trudge，见 gzdjy docstring）：
  * ``POST /MService.asmx/searchV5``，body 带 ``jsondata``（urlencoded JSON *string*）。
  * mndxy 专属：``OrgId=87``、``SiteId=53``；``SEARCH_BASE=https://www.mndxy.org/MService.asmx/searchV5``。
  * 信封同 gzdjy：XML `<string>` 包裹一元素列表，[0] = [total,pages,cur,size,code,rows[]]；
    每 cell 传输时 URL 编码，须 unquote。
  * 行布局同 gzdjy（实测 len=19）：[0]detail_url [1]title [2]date_text [3]venue_hall
    [5]price [6]on_sale [7]hid_state_id [10]category [16]program_id。
  * 当前全量 2 条（envelope total=2），均 「【租场】」（非闽南自产）：克莱德曼 2026-12-23 /
    维也纳皇家交响 2026-12-27，类别=音乐会，on_sale=False，hid_state_id=7。
  * **不得因票务平台默认全古典**：music_scope 由冻结 ``classify`` 判定；（克莱德曼属
    跨界 crossover —— product 规则使其转 M4 评审而非自动 INCLUDED）。

Event 构建（对齐 gzdjy build_program_events … build_event ↔ 冻结 Core）：
  * 仅音乐会 category 产候选；past gate 客户端执行。
  * ticket_status 默认 **UNKNOWN**（per-scene 负向才 NOT_ON_SALE，绝不因价格/项目标记
    推断 ON_SALE；对齐 gzdjy per-scene 纪律）。
  * 城市=厦门。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, List, Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from chordins_core.models.event import Event, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle

# 复用 gzdjy 白标家族通用传输/解析（同 Envelope、同行布局）
from chordins_core.sources import gzdjy as _G

SOURCE_NAME = "mndxy"
CITY = "厦门"
# ⚠️ 2026-12-19 实测：mndxy.org 的 HTTPS 部署异常 —— 所有 https:// 连接被源站强制关闭
# （WinError 10054，首页/列表/ASMX 均如此），而 HTTP 明文（http://）返回 200 正常。
# 因此 searchV5 走 http 明文（诚实处理该域 TLS 部署问题，非绕过访问控制）。
SEARCH_BASE = "http://www.mndxy.org/MService.asmx/searchV5"
DETAIL_BASE = "http://www.mndxy.org"
DEFAULT_HEADERS = {
    "User-Agent": "Chordins-Event-Crawler/1.0",
    "Content-Type": "application/x-www-form-urlencoded",
}

# 行布局索引 = gzdjy（同白标家族，实测一致）
_ROW_DETAIL_URL = _G._ROW_DETAIL_URL
_ROW_TITLE = _G._ROW_TITLE
_ROW_DATE_TEXT = _G._ROW_DATE_TEXT
_ROW_VENUE_HALL = _G._ROW_VENUE_HALL
_ROW_PRICE_TEXT = _G._ROW_PRICE_TEXT
_ROW_ON_SALE = _G._ROW_ON_SALE
_ROW_HID_STATE_ID = _G._ROW_HID_STATE_ID
_ROW_CATEGORY = _G._ROW_CATEGORY
_ROW_PROGRAM_ID = _G._ROW_PROGRAM_ID

# searchV5 契约（前端 js/list.js · GetWxDateTicketList 实测 2026-12-19）：
#   OrgId/SiteId + TicketParentId/TicketChildId/DateIndex/Key/MinPrice/MaxPrice/
#   PlaceId/DetailTime/IsHistory/SortBy/TicketStatusId。
# ⚠️ 必须含 TicketParentId/TicketChildId/PlaceId/DateIndex（Int32，缺参或空串会返回
#    total=N 但 rows=[]，或反序列化报错）——即前端"全部类型"语义传 0/0。Keyword 非本契约字段
#   （前端用 Key），保留为空即以 Key 承载。
# ⚠️ PageIndex 为 **0-based**（前端 list.js：getUrlParam(pageIndex)-1 → 首页=0）：
#    PageIndex=0 才返回 rows，=1 返回 total=N 但 rows=[]（与 gzdjy 的 1-based 不同）。
_DEFAULT_JSONDATA = {
    "OrgId": "87",
    "SiteId": "53",
    "TicketParentId": 0,
    "TicketChildId": 0,
    "DateIndex": 0,
    "Key": "",
    "MinPrice": 0,
    "MaxPrice": 0,
    "PageIndex": 0,
    "PageSize": _G._WORKING_PAGE_SIZE,
    "PlaceId": 0,
    "DetailTime": "",
    "IsHistory": 0,
    "SortBy": 1,
    "TicketStatusId": 0,
}
CONCERT_CATEGORY = "音乐会"
DETAIL_MARKER = "/piao/"  # 详情页前缀（source_url 溯源）


class MNDXYError(RuntimeError):
    pass


@dataclass
class DiscoveredProgram:
    program_id: str
    title: str
    date_text: Optional[str]
    venue_hall: Optional[str]
    price_text: Optional[str]
    on_sale: bool
    category: Optional[str]
    hid_state_id: Optional[str]
    detail_url: str
    source_url: Optional[str]


def _post_search(page: int, page_size: Optional[int] = None, keyword: str = "",
                 fetcher: Optional[Callable[[str], bytes]] = None) -> _G._SearchPage:
    """POST searchV5（mndxy 专属 Org/Site），信封解析复用 gzdjy。"""
    size = page_size or _G._WORKING_PAGE_SIZE
    jsondata = dict(_DEFAULT_JSONDATA)
    jsondata["PageIndex"] = page
    jsondata["PageSize"] = size
    jsondata["Key"] = keyword
    payload = json.dumps(jsondata, ensure_ascii=False, separators=(",", ":"))
    body = urlencode({"jsondata": payload}).encode("utf-8")

    def _default_fetch(req: Request) -> bytes:
        with urlopen(req, timeout=25) as resp:
            if resp.status != 200:
                raise MNDXYError(f"HTTP {resp.status} from searchV5")
            return resp.read()

    request = Request(SEARCH_BASE, data=body, headers=DEFAULT_HEADERS, method="POST")
    raw = (fetcher(payload) if fetcher else _default_fetch(request))
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    result = _G._parse_envelope(raw)
    result.page_index = str(page)
    result.page_size = str(size)
    return result


def parse_row(row: List[Any]) -> Optional[DiscoveredProgram]:
    if len(row) <= _ROW_PROGRAM_ID:
        return None
    program_id = str(row[_ROW_PROGRAM_ID] or "").strip()
    if not program_id:
        return None
    detail_url = str(row[_ROW_DETAIL_URL] or "")
    source_url = None
    if detail_url.startswith("/") or detail_url.startswith("http"):
        source_url = f"{DETAIL_BASE}{detail_url}"
        if detail_url.startswith("http"):
            source_url = detail_url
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


def discover_from_rows(rows: List[List[Any]]) -> List[DiscoveredProgram]:
    return [p for p in (parse_row(r) for r in rows) if p is not None]


def is_concert_category(p: DiscoveredProgram) -> bool:
    return (p.category or "") == CONCERT_CATEGORY


def build_program_events(programs: List[DiscoveredProgram],
                         today: Optional[date] = None) -> List[Event]:
    """把在售节目映射为具体 Event（1 program → 1 event）。

    过滤：仅音乐会 category、past gate（客户端，因 IsHistory 不可靠）、非噪声。
    分类由冻结 classify 判定；ticket_status 默认 UNKNOWN（不对销售平台推断）。
    """
    base = today or date.today()
    events: List[Event] = []
    for p in programs:
        if not is_concert_category(p):
            continue
        ev = _build_one(p, base)
        if ev is not None:
            events.append(ev)
    return events


def _build_one(p: DiscoveredProgram, base: date) -> Optional[Event]:
    # 用 gzdjy 通用 CN 日期解析（split_sessions 剥离工作日/区间），得具体 (date,time)。
    sessions = _G.split_sessions(p.date_text, base)
    if not sessions:
        return None
    event_date, start_time = sessions[0]
    if event_date < base.isoformat():
        return None  # past gate
    venue, venue_hall = _G.split_venue_hall(p.venue_hall or "")
    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=p.source_url or f"{SEARCH_BASE}#program-{p.program_id}",
        raw_title=p.title,
        raw_date_text=f"{event_date} {start_time}".strip(),
        raw_venue_text=" ".join(x for x in (venue, venue_hall) if x),
        raw_performer_text=None,
        raw_program_text=None,
        raw_price_text=p.price_text,
        raw_ticket_status=None,
        raw_page_content="",
    )
    event = build_event(candidate, city=CITY, year_hint=int(event_date[:4]))
    event.venue = venue or event.venue
    event.venue_hall = venue_hall or event.venue_hall
    event.ticket_status = _map_ticket_status(p)
    event.event_id = make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
        source=event.source or "", source_url=event.source_url or "",
    )
    apply_lifecycle(event, discovery_title=event.event_name)
    return event


def _map_ticket_status(p: DiscoveredProgram) -> TicketStatus:
    """对在售节目票态保守映射（对齐 gzdjy per-scene 纪律）。

    on_sale==False / hid_state_id 明确负向 -> NOT_ON_SALE；否则 UNKNOWN（不因价格推断）。
    hid_state_id：gzdjy 1=预售 2=正售 3=停售；mndxy 样本=7（未知）-> 保持 UNKNOWN。
    """
    if not p.on_sale:
        # on_sale=False 是列表负向标记，但样本全 False 且 program 仍在售目录……
        # 保守：仅当 hid_state_id 明确停售(3)才 NOT_ON_SALE，其余 UNKNOWN。
        if str(p.hid_state_id) == "3":
            return TicketStatus.NOT_ON_SALE
    return TicketStatus.UNKNOWN


def fetch_discovery(today: Optional[date] = None,
                    fetcher: Optional[Callable[[str], bytes]] = None
                    ) -> List[DiscoveredProgram]:
    """抓取全部在售节目（分页直到干净空页；不信 total）。"""
    base = today or date.today()
    out: List[DiscoveredProgram] = []
    seen = set()
    # searchV5 为 0-based 分页：首页 PageIndex=0，推进到空页为止。
    for page in range(8):
        try:
            sp = _post_search(page, fetcher=fetcher)
        except Exception as exc:
            raise MNDXYError(f"searchV5 page {page} failed: {exc}") from exc
        rows = sp.rows
        for p in discover_from_rows(rows):
            if p.program_id in seen:
                continue
            seen.add(p.program_id)
            out.append(p)
        if not rows or all(not discover_from_rows([r]) for r in rows):
            break  # 空页终止
    return out
