"""无锡大剧院 / 无锡交响音乐厅 —— 保利 (Poly) thpc-web 平台 Adapter（Discovery + M4 Event 源）。

Official source: ``https://wxdjy.polyt.cn``（保利运营的无锡场馆，含**无锡大剧院 / 无锡交响
音乐厅 / 宜兴保利大剧院** 等，`City-Code: 320200`）。平台为 Vue SPA（thpc-web），但后端
``/platform-backend`` 提供**公开 JSON 接口**（带标准 ``Channel`` / ``City-Code`` 头即返回
200，非登录墙 / 非 1038 鉴权墙；1038 仅发生在缺 Channel/store 头时）。详见
``M7_WUXI_CITYWIDE_CLASSICAL_SUPPLY_RECON_20261218.md``。

发现 / 详情两层（本轮实现所依赖，均已当日实测）：
  * 发现层 ``GET /good/floor-bill-board``（带 ``City-Code: 320200``）→ 无锡多场馆演出榜单，
    每条含 ``productName``（标题）、``placeCname``（场馆）、``showStartToEndTime``（日期/区间）、
    ``minPrice``/``maxPrice``、``productId``。
  * 详情层 ``GET /good/shows/{productId}`` → ``showInfoDetailList[]``，每场含
    ``showTime``（``2027.01.03 星期日 19:30`` → 完整绝对日期 + 墙钟开演时间）、
    ``placeCname``/``venueName``（场馆）、``address``、``showStatusName``（售票状态标签）、
    ``ticketPriceList``（票档 JSON 文本）。
  * （可选）``GET /good/project/detail/{productId}`` → 项目标题/简介。

诚实边界（严格遵循，不降低门槛）：
  * 只有**真实取得并验证**的字段才写入 Event；``showTime`` 直接给出完整日期 + 开演时间，
    因此 src datetime 为 ``YYYY-MM-DD HH:MM``（Asia/Shanghai），**绝不猜/绝不把项目日期当日志**。
  * 票态：Poly ``showInfoDetailList`` 带 ``stopSale`` 标志与 ``showStatusName`` 标签；为免伪造
    在售态，本层**不**据 ``showStatusName`` 断言 ON_SALE，``ticket_status`` 一律 ``UNKNOWN``
    （``stopSale=True`` 使 ON_SALE 不成立；保留 UNKNOWN 信号，不虚构）。
  * music_scope 由冻结分类器（``classify``）裁决；本层绝不自行标 CLASSICAL。跨界钢琴（马克西姆/
    克莱德曼）由推荐层的 ``CROSSOVER_ARTISTS`` 命中做人工复核，不做自动排除也不自动 INCLUDED。
  * 不跨来源合并权威 Event：``make_event_id`` 含 ``source`` 前缀（`F|`/`P|` 分支），`source=wxdjy`
    事件与 `source=wuxisymphony` 的同场《天方夜谭》**天然分键、不合并**（见 P6/P4 机制）。
  * 同一 productId 多场（如《垂虹别意·唐寅》12-31 与 01-01）→ 每场一个 Event（逐场开演时间）。

Frozen 复用：``build_event`` / ``validate`` / ``make_event_id`` / ``classify`` / ``normalize`` /
``recommend`` —— 均不改。

字段来源身份：``source = "wxdjy"``，``source_url = https://wxdjy.polyt.cn/#/detail?productId={id}``
（官方产品详情页，可验证）；``productId`` 保留在 Event（ticket_price / raw 来源字段）。
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, List, Optional
from urllib.request import Request, urlopen

from chordins_core.pipeline.build_event import build_event, RawCandidate

# 与 registry 登记的 source slug 一致
SOURCE_NAME = "wxdjy"
SOURCE_CITY = "无锡"

BASE = "https://wxdjy.polyt.cn/platform-backend"

# 调查阶段已验证的公开接口 + 请求参数（见 recon §9）。
BILLBOARD_URL = f"{BASE}/good/floor-bill-board"
SHOWS_URL_TMPL = f"{BASE}/good/shows/{{product_id}}"
PROJECT_DETAIL_URL_TMPL = f"{BASE}/good/project/detail/{{product_id}}"

CITY_CODE = "320200"           # 无锡市区划（Poly `City-Code` 头）
DEFAULT_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 Chrome/120 Chordins-wxdjy/1.0"),
    "Channel": "theatre_pc",        # 场馆 PC 端渠道（SPA 默认即携带）
    "Flagship-Store": "true",
    "City-Code": CITY_CODE,
    "Accept": "application/json,text/plain,*/*",
}

_CN_TZ = timezone.utc  # +08:00 固定偏移（Asia/Shanghai 无 DST）；仅用于时间格式化辅助

MAX_SESSIONS_PER_PRODUCT = 40


class WXDJYError(RuntimeError):
    """传输、畸形或不可恢复业务错误。"""


@dataclass
class PolyProduct:
    """发现层一条：billboard 产品（完整字段来自当日实测）。"""
    product_id: str
    title: str
    place_cname: str            # 场馆
    show_start_to_end: str      # 日期/区间（e.g. "2027.01.03 星期日" / "2026.12.31-2027.01.01"）
    min_price: Optional[str]
    max_price: Optional[str]
    source_url: str

    def discovery_identity(self) -> str:
        """P6 稳定身份：productId（保留原始来源标识）。"""
        return self.product_id

    def stable_key(self):
        return (SOURCE_NAME, self.discovery_identity(), "concrete_stop", SOURCE_CITY)


@dataclass
class PolySession:
    """详情层一条：某 productId 下的逐场演出（具体日期 + 开演时间 + 场馆）。"""
    show_id: str
    show_datetime: str          # "2027.01.03 19:30"（由 showTime 解析）
    show_time_raw: str          # "2027.01.03 星期日 19:30"
    place_cname: str            # 场馆（placeCname）
    venue_name: Optional[str]   # venueName
    address: Optional[str]
    status_name: Optional[str]  # showStatusName（仅信息，不据此断言 ON_SALE）
    price_json: Optional[str]   # ticketPriceList 文本


# --- transport ---------------------------------------------------------------

def _fetch(url: str, timeout: int = 25) -> bytes:
    req = Request(url, headers=dict(DEFAULT_HEADERS), method="GET")
    try:
        with urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                raise WXDJYError(f"HTTP {resp.status} from {url}")
            return resp.read()
    except WXDJYError:
        raise
    except Exception as exc:
        raise WXDJYError(f"transport error fetching {url}: {exc}") from exc


def _as_text(raw) -> str:
    return raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else str(raw or "")


def _load_json(text: str, url: str) -> dict:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise WXDJYError(f"bad JSON from {url}: {exc}") from exc
    return data


# --- billboard discovery ------------------------------------------------------

def _bb_default_fetch() -> List[PolyProduct]:
    return parse_billboard(_as_text(_fetch(BILLBOARD_URL)), base_url=BILLBOARD_URL)


def parse_billboard(text: str, base_url: str = BILLBOARD_URL) -> List[PolyProduct]:
    """解析 floor-bill-board JSON → 无锡（City-Code 320200）产品清单。"""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise WXDJYError(f"bad billboard JSON: {exc}") from exc
    products: List[PolyProduct] = []
    seen = set()
    # data.billboardDtos[].billboardInfoDtos[].billboardProducts[]
    for bb in (data.get("data") or {}).get("billboardDtos") or []:
        for info in bb.get("billboardInfoDtos") or []:
            for p in info.get("billboardProducts") or []:
                # 只取无锡市区划（City-Code 320200）的产品（榜单可能混入全国/邻市条目）
                if str(p.get("cityCode")) != CITY_CODE:
                    continue
                pid = str(p.get("productId"))
                if pid in seen or pid in ("None", ""):
                    continue
                seen.add(pid)
                title = str(p.get("productName") or "").strip()
                place = str(p.get("placeCname") or "").strip()
                if not title:
                    continue
                products.append(PolyProduct(
                    product_id=pid,
                    title=title,
                    place_cname=place,
                    show_start_to_end=str(p.get("showStartToEndTime") or "").strip(),
                    min_price=str(p.get("minPrice")) if p.get("minPrice") is not None else None,
                    max_price=str(p.get("maxPrice")) if p.get("maxPrice") is not None else None,
                    source_url=f"https://wxdjy.polyt.cn/#/detail?productId={pid}",
                ))
    return products


def discover(fetcher: Optional[Callable[[], bytes]] = None) -> List[PolyProduct]:
    """发现层：抓 floor-bill-board → 无锡多场馆产品清单。``fetcher`` 返回 bytes。"""
    fetch = fetcher if fetcher is not None else _bb_default_fetch
    return parse_billboard(_as_text(fetch()))


# --- show detail ---------------------------------------------------------------

def _shows_default_fetch(product_id: str) -> List[PolySession]:
    return fetch_shows(product_id)


def _parse_show_datetime(show_time_raw: str) -> Optional[str]:
    """'2027.01.03 星期日 19:30' → '2027-01-03 19:30'（Asia/Shanghai 墙钟）。

    只接受**当天 + 开演时间**同时存在的格式；缺任一（仅日期无钟点、或占位）返回 None
    （不把项目级日期当日志，不猜钟点）。
    """
    if not show_time_raw:
        return None
    m = re.match(r"(\d{4})[.](\d{2})[.](\d{2})[^\d]*(\d{2}):(\d{2})", show_time_raw)
    if not m:
        return None
    y, mo, d, hh, mm = m.groups()
    try:
        datetime(int(y), int(mo), int(d), int(hh), int(mm))
    except ValueError:
        return None
    return f"{y}-{mo}-{d} {hh}:{mm}"


def parse_shows_json(text: str, url: str = "") -> List[PolySession]:
    """解析 /good/shows 的 JSON 文本 → 逐场（showId/showTime/场馆/票态）。"""
    data = _load_json(text, url or SHOWS_URL_TMPL.format(product_id="<product>"))
    sessions: List[PolySession] = []
    seen = set()
    for s in (data.get("data") or {}).get("showInfoDetailList") or []:
        show_id = str(s.get("showId") or "")
        if show_id in seen:
            continue
        seen.add(show_id)
        dt = _parse_show_datetime(s.get("showTime"))
        if dt is None:
            continue    # 无具体开演时间 -> 该场保留为发现/候选（不建无时间 Event）
        sessions.append(PolySession(
            show_id=show_id,
            show_datetime=dt,
            show_time_raw=str(s.get("showTime") or "").strip(),
            place_cname=str(s.get("placeCname") or "").strip(),
            venue_name=str(s.get("venueName") or "").strip() or None,
            address=str(s.get("address") or "").strip() or None,
            status_name=str(s.get("showStatusName") or "").strip() or None,
            price_json=str(s.get("ticketPriceList") or "").strip() or None,
        ))
        if len(sessions) >= MAX_SESSIONS_PER_PRODUCT:
            break
    return sessions


def fetch_shows(product_id: str, fetcher: Optional[Callable[[str], bytes]] = None) -> List[PolySession]:
    """详情层：GET /good/shows/{product_id} → 逐场（showId/showTime/场馆/票态）。

    ``fetcher(url)`` 返回 bytes（默认走 live GET）；解析经 shared ``parse_shows_json``。"""
    url = SHOWS_URL_TMPL.format(product_id=product_id)
    fetch = fetcher if fetcher is not None else (lambda u: _fetch(u))
    return parse_shows_json(_as_text(fetch(url)), url)


# --- Event building -------------------------------------------------------------

def build_event_for(product: PolyProduct, session: PolySession, today=None) -> "Event":
    """构建一场 Chordins Event（冻结 build_event 链）。

    * ``raw_date_text`` 为 ``YYYY-MM-DD HH:MM``（showTime 真实开演时间，Asia/Shanghai）。
    * ``raw_title`` 用保利产品名（含【自营】/【合作】/租场 前缀，保留来源原始信息）。
    * ``raw_venue_text`` 用 place_cname（无锡大剧院 / 无锡交响音乐厅 / 宜兴保利大剧院）。
    * ``raw_ticket_status`` 恒 None → ticket_status=UNKNOWN（不据 stopSale/showStatusName 虚构）。
    * ``raw_price_text`` 取 minPrice 票价区间（来源报告，非逐档）。
    """
    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=product.source_url,
        raw_title=product.title,
        raw_date_text=session.show_datetime,      # "YYYY-MM-DD HH:MM" 绝对
        raw_venue_text=session.place_cname,
        raw_performer_text=None,
        raw_program_text=product.title,           # 无独立节目单时以标题为节目文本（冻结 classify 裁决）
        raw_price_text=product.min_price,
        raw_ticket_status=None,                   # UNKNOWN（诚实）
        raw_page_content=session.show_time_raw,
    )
    year = int(session.show_datetime[:4]) if session.show_datetime[:4].isdigit() else None
    return build_event(candidate, city=SOURCE_CITY, year_hint=year)


def build_all(billboard_fetcher: Optional[Callable[[], bytes]] = None,
              shows_fetcher: Optional[Callable[[str], bytes]] = None,
              billboard_text: Optional[str] = None,
              fixtures_dir: Optional[str] = None,
              today=None) -> List["Event"]:
    """端到端：billboard 发现 → 每 product 详情（逐场时间）→ 去重 → 冻结 Event 链。

    任一产品详情取不到具体开演时间（会话缺失/解析失败）→ 该产品不产 Event（保留发现层），
    不伪造时间。同 productId 多场各产一个 Event。
    """
    if billboard_text is not None:
        products = parse_billboard(billboard_text)
    elif billboard_fetcher is not None:
        products = parse_billboard(_as_text(billboard_fetcher()))
    else:
        products = _bb_default_fetch()

    if shows_fetcher is None:
        shows_fetcher = _shows_default_fetch

    events: List["Event"] = []
    seen = set()
    for product in products:
        try:
            raw = shows_fetcher(product.product_id)
        except WXDJYError:
            continue   # 详情抓取失败 -> 该产品只留发现层，不产 Event
        if isinstance(raw, (bytes, bytearray, str)):
            sessions = parse_shows_json(_as_text(raw),
                                        SHOWS_URL_TMPL.format(product_id=product.product_id))
        else:
            sessions = raw   # 已解析 List[PolySession]
        for session in sessions:
            ev = build_event_for(product, session, today=today)
            if ev.event_id in seen:
                continue
            seen.add(ev.event_id)
            events.append(ev)
    return events
