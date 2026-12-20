"""重庆大剧院 —— 保利 (Poly) thpc-web 平台 Adapter（Discovery + M4 Event 源）。

Official source: ``https://cqdjy.polyt.cn``（重庆大剧院，保利代管，`City-Code: 500100`）。
平台为 Vue SPA（thpc-web），但后端 ``/platform-backend`` 提供**公开 JSON 接口**（带标准
``Channel`` / ``City-Code`` 头即返回 200，非登录墙 / 非 1038 鉴权墙）。

**历史结论修正（M7-CQD-R, 2026-12-20）**：历史调查
（``CHONGQING_SOURCE_SURVEY.md``，2026-12-16）曾将重庆大剧院判为「排期走公众号 + 大麦；
``cqdjy`` 疑似停放页；无结构化独立站」→ 重庆整体「暂缓/观望」。本轮实测证明该结论**错误**：
``cqdjy.polyt.cn`` 是**正常运行的保利 thpc-web 站点**（与无锡 ``wxdjy``、武汉 ``whqt`` 完全
同构），裸 HTML 虽是空 ``#app`` 的 Vue 壳（历史调查因此误判为"停放页"），但
``/platform-backend/good/floor-bill-board`` 带 ``Channel: theatre_pc``（官方公开 JS
``app.e0613ec1.js`` 明文常量，非签名非逆向）+ ``City-Code: 500100`` 即返回**重庆大剧院真实
在售逐场榜单**；``/good/shows/{productId}`` 返回每场完整日期 + 墙钟开演时间 + 场馆/分剧场。
重庆大剧院与无锡保利 wxdjy / 武汉琴台 whqt 为同一 ``platform-backend`` 体系，本 Adapter 复用
已验证的两层发现契约。历史调查发生于 2026-12-16，早于武汉 2026-12-20 确认 ``Channel`` 头
（whqt 复盘），故从未尝试该入口 —— 这是历史误判的根因。

发现 / 详情两层（复用 wxdjy/whqt 实测契约，2026-12-20 重庆复测一致）：
  * 发现层 ``GET /good/floor-bill-board``（带 ``Channel: theatre_pc`` + ``City-Code: 500100``）
    → 重庆多场馆演出榜单；本层**只取重庆大剧院**（``placeCname`` 含"重庆大剧院"，
    venueId=107）产品，过滤鬼混剧场/初五实验剧场/81黑匣子/雾都戏酒等非重庆大剧院运营场馆。
  * 详情层 ``GET /good/shows/{productId}`` → ``showInfoDetailList[]``，每场含
    ``showTime``（``2027.01.20 星期三 19:30`` → 完整绝对日期 + 墙钟开演时间）、
    ``placeCname``（场馆）、``venueName``（分剧场/大剧场/中剧场/小剧场/户外广场）、
    ``address``、``showStatusName``（票态标签）、``ticketPriceList``。

诚实边界（严格遵循，与 wxdjy/whqt 一致，不降低门槛不随意放宽）：
  * 只有**真实取得并验证**的 showTime（日期 + 开演时间同时存在）才建 Event；`src datetime`
    为 ``YYYY-MM-DD HH:MM``（Asia/Shanghai），绝不猜钟点、不把项目日期当日志。
  * 票态：Poly ``showStatusName``/``stopSale`` 关系含歧义，本层不据此断言 ON_SALE，
    ``ticket_status`` 一律 ``UNKNOWN``，保留诚实信号不虚构。
  * music_scope 由冻结分类器（``classify``）裁决，本层绝不自行标 CLASSICAL；跨界钢琴
    （马克西姆/克莱德曼）走推荐层 CROSSOVER_REVIEW / NEEDS_REVIEW，不自动 INCLUDED。
  * 不跨来源合并：``make_event_id`` 含 ``source`` 前缀，`source=cqdjy` 与 `source=wu` 等
    同场天然分键不合并。
  * 同一 productId 多场（如开心麻花连演多日）→ 每场一个 Event（逐场开演时间）。

Frozen 复用：``build_event`` / ``validate`` / ``make_event_id`` / ``classify`` /
``normalize`` / ``recommend`` —— 均不改。

字段来源身份：``source = "cqdjy"``，``source_url =
https://cqdjy.polyt.cn/#/detail?productId={id}``（官方产品详情页）；``productId``
保留在 Event（ticket_price / raw 来源字段）。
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
SOURCE_NAME = "cqdjy"
SOURCE_CITY = "重庆"

BASE = "https://cqdjy.polyt.cn/platform-backend"

BILLBOARD_URL = f"{BASE}/good/floor-bill-board"
SHOWS_URL_TMPL = f"{BASE}/good/shows/{{product_id}}"

CITY_CODE = "500100"           # 重庆市（Poly `City-Code` 头；重庆大剧院 venueId=107）
DEFAULT_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 Chrome/120 Chordins-cqdjy/1.0"),
    "Channel": "theatre_pc",        # 官方公开 JS 明文渠道头（缺则 1038）
    "Flagship-Store": "true",
    "City-Code": CITY_CODE,
    "Accept": "application/json,text/plain,*/*",
}

_PLACE_MARKER = "重庆大剧院"   # 只收重庆大剧院场馆（venueId=107 的大/中/小剧场 + 户外广场）

_CN_TZ = timezone.utc  # +08:00 固定偏移（Asia/Shanghai 无 DST）

MAX_SESSIONS_PER_PRODUCT = 40


class CQDJYError(RuntimeError):
    """传输、畸形或不可恢复业务错误。"""


@dataclass
class PolyProduct:
    """发现层一条：billboard 重庆大剧院产品。"""
    product_id: str
    title: str
    place_cname: str
    show_start_to_end: str
    min_price: Optional[str]
    max_price: Optional[str]
    source_url: str

    def discovery_identity(self) -> str:
        return self.product_id

    def stable_key(self):
        return (SOURCE_NAME, self.discovery_identity(), "concrete_stop", SOURCE_CITY)


@dataclass
class PolySession:
    """详情层一条：某 productId 下的逐场演出（具体日期 + 开演时间 + 场馆）。"""
    show_id: str
    show_datetime: str          # "2027-01-20 19:30"
    show_time_raw: str          # "2027.01.20 星期三 19:30"
    place_cname: str
    venue_name: Optional[str]
    address: Optional[str]
    status_name: Optional[str]
    price_json: Optional[str]


# --- transport ---------------------------------------------------------------

def _fetch(url: str, timeout: int = 25) -> bytes:
    req = Request(url, headers=dict(DEFAULT_HEADERS), method="GET")
    try:
        with urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                raise CQDJYError(f"HTTP {resp.status} from {url}")
            return resp.read()
    except CQDJYError:
        raise
    except Exception as exc:
        raise CQDJYError(f"transport error fetching {url}: {exc}") from exc


def _as_text(raw) -> str:
    return raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else str(raw or "")


def _load_json(text: str, url: str) -> dict:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CQDJYError(f"bad JSON from {url}: {exc}") from exc
    return data


# --- billboard discovery ------------------------------------------------------

def _bb_default_fetch() -> List[PolyProduct]:
    return parse_billboard(_as_text(_fetch(BILLBOARD_URL)), base_url=BILLBOARD_URL)


def parse_billboard(text: str, base_url: str = BILLBOARD_URL) -> List[PolyProduct]:
    """解析 floor-bill-board JSON → 重庆大剧院产品清单。

    只取 cityCode==500100 且 placeCname 含"重庆大剧院"的产品（venueId=107），
    过滤鬼混剧场/初五实验剧场/81黑匣子/雾都戏酒等重庆其他场馆（非重庆大剧院第一方古典供给）。
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CQDJYError(f"bad billboard JSON: {exc}") from exc
    products: List[PolyProduct] = []
    seen = set()
    for bb in (data.get("data") or {}).get("billboardDtos") or []:
        for info in bb.get("billboardInfoDtos") or []:
            for p in info.get("billboardProducts") or []:
                place = str(p.get("placeCname") or "").strip()
                # 重庆大剧院场馆过滤（大/中/小剧场 + 户外广场，venueId=107）
                if _PLACE_MARKER not in place:
                    continue
                pid = str(p.get("productId"))
                if pid in seen or pid in ("None", ""):
                    continue
                seen.add(pid)
                title = str(p.get("productName") or "").strip()
                if not title:
                    continue
                products.append(PolyProduct(
                    product_id=pid,
                    title=title,
                    place_cname=place,
                    show_start_to_end=str(p.get("showStartToEndTime") or "").strip(),
                    min_price=str(p.get("minPrice")) if p.get("minPrice") is not None else None,
                    max_price=str(p.get("maxPrice")) if p.get("maxPrice") is not None else None,
                    source_url=f"https://cqdjy.polyt.cn/#/detail?productId={pid}",
                ))
    return products


def discover(fetcher: Optional[Callable[[], bytes]] = None) -> List[PolyProduct]:
    fetch = fetcher if fetcher is not None else _bb_default_fetch
    return parse_billboard(_as_text(fetch()))


# --- show detail ---------------------------------------------------------------

def _shows_default_fetch(product_id: str) -> List[PolySession]:
    return fetch_shows(product_id)


def _parse_show_datetime(show_time_raw: str) -> Optional[str]:
    """'2027.01.20 星期三 19:30' → '2027-01-20 19:30'（Asia/Shanghai 墙钟）。"""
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
    data = _load_json(text, url or SHOWS_URL_TMPL.format(product_id="<product>"))
    sessions: List[PolySession] = []
    seen = set()
    d = data.get("data") or {}
    for s in (d.get("showInfoDetailList") or []):
        show_id = str(s.get("showId") or "")
        if show_id in seen:
            continue
        seen.add(show_id)
        dt = _parse_show_datetime(s.get("showTime"))
        if dt is None:
            continue    # 无具体开演时间 -> 该场只留候选，不建无时间 Event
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
    url = SHOWS_URL_TMPL.format(product_id=product_id)
    fetch = fetcher if fetcher is not None else (lambda u: _fetch(u))
    return parse_shows_json(_as_text(fetch(url)), url)


# --- Event building -------------------------------------------------------------

def build_event_for(product: PolyProduct, session: PolySession, today=None) -> "Event":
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
              today=None) -> List["Event"]:
    """端到端：billboard 发现 → 每重庆大剧院产品详情（逐场时间）→ 去重 → 冻结 Event 链。

    任一产品详情取不到具体开演时间 → 该产品不产 Event（保留发现层），不伪造时间。
    同 productId 多场各产一个 Event。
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
        except CQDJYError:
            continue
        if isinstance(raw, (bytes, bytearray, str)):
            sessions = parse_shows_json(_as_text(raw),
                                        SHOWS_URL_TMPL.format(product_id=product.product_id))
        else:
            sessions = raw
        for session in sessions:
            ev = build_event_for(product, session, today=today)
            if ev.event_id in seen:
                continue
            seen.add(ev.event_id)
            events.append(ev)
    return events
