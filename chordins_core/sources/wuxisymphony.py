"""无锡交响乐团官网 REST Adapter（Discovery + M4 Event 源）。

Official source: ``https://www.wuxisymphony.com``。官网 SPA 的节目数据走公开 REST：

    GET /intertidwebapp/customRest/query
        ?chanId=37&pageNum=1&pageSize=1000&orderby=concerttime_new asc

返回 JSON：``list.topics[]`` 为真实逐场音乐会，字段（recon + 当日实测 2026-12-18）：
  * ``concert_title`` —— 标题（含节目主题/曲目信息）
  * ``concerttime_new`` —— 完整 `YYYY-MM-DD HH:MM:SS` 开演时间（Asia/Shanghai 墙钟）
  * ``concert_address`` —— 场馆（无锡大剧院（歌剧厅）/ 无锡交响音乐厅 / 黑匣子 …）
  * ``concert_type`` —— 来源自标（交响乐/室内乐；**仅作原始字段，不决定 music_scope**）
  * ``concert_staff`` —— 艺术家（乐团/指挥/独奏/合唱…）
  * ``Info`` —— 曲目单 HTML（作曲家 + 作品 → 供冻结 classify 诚实判 CLASSICAL）
  * ``concert_synopsis`` —— 简介
  * ``buyTickets`` —— 官方售票链接（多数指向保利平台优秀票档，productId 保留为参考）
  * ``id`` —— 来源稳定身份

诚实边界（严格遵循，不放松 VERIFIED/CLASSICAL）：
  * **城市门**：只取**无锡市**场馆场次（无锡大剧院／无锡交响音乐厅／黑匣子等）。巡演停靠
    （上海保利大剧院／苏州保利大剧院／宜兴雅达剧院 等）是外地场次，不归为 city=无锡，排除。
    个别场馆缺失/不可归 → 归 NEEDS_CHECK（不猜城市）。
  * **时间**：``concerttime_new`` 直接给完整绝对日期+钟点，绝不猜/不把订单字段当时间；
    缺该字段的条目不产 Event（留发现层）。
  * **music_scope**：由冻结 ``classify``（program/performer/title）裁决；来源自标
    ``concert_type``（交响乐/室内乐）**不直接写入 music_scope**（乐团自称其演出为交响乐
    属反射性标签，非独立证据；与 HPO/SnPAC 同一纪律）。program 取 ``Info`` 去 HTML 后的
    曲目文本 + 标题；performer 取 ``concert_staff``。
  * 不跨来源合并：同场《天方夜谭》（2027-01-16，无锡交响音乐厅）在 wuxisymphony 与 wxdjy
    双渠道各产独立 Event（``make_event_id`` 含 ``source`` 前缀 → 键分叉、不合并、不双计）。
    ``buyTickets`` 里的保利 productId 仅作参考字段保留，不用于合并。
  * ``event_date``/``start_time`` 齐全 + music_scope=CLASSICAL → VERIFIED → recommendable
    （冻结 ``is_recommendable = VERIFIED AND CLASSICAL``），不放松。
"""
from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Callable, List, Optional
from urllib.request import Request, urlopen

from chordins_core.pipeline.build_event import build_event, RawCandidate

SOURCE_NAME = "wuxisymphony"
SOURCE_CITY = "无锡"

QUERY_URL = ("https://www.wuxisymphony.com/intertidwebapp/customRest/query"
             "?chanId=37&pageNum=1&pageSize=1000&orderby=concerttime_new%20asc")

DEFAULT_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 Chrome/120 Chordins-wuxisymphony/1.0"),
    "Accept": "application/json,text/plain,*/*",
}

# 无锡市场馆识别（含变体与黑匣子小剧场）。巡演/外地场馆一律排除（不归 city=无锡）。
_WUXI_VENUE_PREFIXES = ("无锡", "无锡大剧院", "无锡交响音乐厅")
# 明确外地/不可归场馆（即使标题含"巡演"也不归无锡）
_NON_WUXI_TOKENS = ("上海", "苏州", "宜兴", "南京", "杭州", "北京", "广州", "深圳", "香港")

MAX_TOPICS = 1000


class WuxiSymphonyError(RuntimeError):
    pass


@dataclass
class WuxiConcert:
    """chanId=37 一条真实音乐会（source 可靠身份）。"""
    id: str
    title: str
    event_datetime: str       # "YYYY-MM-DD HH:MM"（由 concerttime_new 解析，Asia/Shanghai）
    datetime_raw: str
    venue: str                # concert_address
    concert_type: str         # 来源自标（仅原始字段，不决定 music_scope）
    staff: str                # concert_staff（艺术家）
    programme: str            # Info 去 HTML 后曲目文本（可空）
    synopsis: str
    buy_tickets: str          # 官方售票链接（保利 productId 参考，不用于合并）
    source_url: str

    def discovery_identity(self) -> str:
        return self.id

    def stable_key(self):
        return (SOURCE_NAME, self.discovery_identity(), "concrete_stop", SOURCE_CITY)

    def is_wuxi_venue(self) -> bool:
        v = (self.venue or "").strip()
        if not v:
            return False
        if any(tok in v for tok in _NON_WUXI_TOKENS):
            return False
        return True


# --- transport ---------------------------------------------------------------

def _fetch(url: str, timeout: int = 30) -> bytes:
    req = Request(url, headers=dict(DEFAULT_HEADERS), method="GET")
    try:
        with urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                raise WuxiSymphonyError(f"HTTP {resp.status} from {url}")
            return resp.read()
    except WuxiSymphonyError:
        raise
    except Exception as exc:
        raise WuxiSymphonyError(f"transport error fetching {url}: {exc}") from exc


def _as_text(raw) -> str:
    return raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else str(raw or "")


def _strip_html(value: str) -> str:
    """Info HTML → 可读曲目文本（去标签 + 实体）。"""
    if not value:
        return ""
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", value, flags=re.I | re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    return html.unescape(re.sub(r"\s+", " ", s)).strip()


_DT_RE = re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})[^\d]{0,2}(\d{1,2}):(\d{2})")


def _parse_datetime(raw: str) -> Optional[str]:
    """'2024-01-01 19:30:00' → '2024-01-01 19:30'；无钟点/占位 → None（不猜）。"""
    if not raw:
        return None
    m = _DT_RE.search(raw)
    if not m:
        return None
    y, mo, d, hh, mm = m.groups()
    try:
        datetime(int(y), int(mo), int(d), int(hh), int(mm))
    except ValueError:
        return None
    return f"{int(y):04d}-{int(mo):02d}-{int(d):02d} {int(hh):02d}:{int(mm):02d}"


def parse_query(text: str, base_url: str = QUERY_URL) -> List[WuxiConcert]:
    """parse /customRest/query 的 JSON 文本 → 无锡逐场音乐会（仅无锡场馆）。"""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise WuxiSymphonyError(f"bad query JSON: {exc}") from exc
    lst = data.get("list") or {}
    topics = lst.get("topics") or []
    concerts: List[WuxiConcert] = []
    seen = set()
    for t in topics:
        cid = str(t.get("id") or "")
        if cid in seen or cid in ("", "None"):
            continue
        seen.add(cid)
        dt = _parse_datetime(t.get("concerttime_new"))
        if dt is None:
            continue    # 无完整时间 -> 留发现层，不产 Event
        title = str(t.get("concert_title") or "").strip()
        if not title:
            continue
        venue = str(t.get("concert_address") or "").strip()
        c = WuxiConcert(
            id=cid,
            title=title,
            event_datetime=dt,
            datetime_raw=str(t.get("concerttime_new") or "").strip(),
            venue=venue,
            concert_type=str(t.get("concert_type") or "").strip(),
            staff=str(t.get("concert_staff") or "").strip(),
            programme=_strip_html(str(t.get("Info") or "")),
            synopsis=_strip_html(str(t.get("concert_synopsis") or "")),
            buy_tickets=str(t.get("buyTickets") or "").strip(),
            source_url=QUERY_URL,
        )
        # 城市门：只保留无锡场馆场次（外地巡演停靠不归 city=无锡）
        if not c.is_wuxi_venue():
            continue
        concerts.append(c)
        if len(concerts) >= MAX_TOPICS:
            break
    return concerts


def _default_fetch() -> List[WuxiConcert]:
    return parse_query(_as_text(_fetch(QUERY_URL)))


def discover(fetcher: Optional[Callable[[], bytes]] = None) -> List[WuxiConcert]:
    """发现层：抓 chanId=37 REST → 无锡逐场音乐会。``fetcher`` 返回 bytes（默认 live）。"""
    if fetcher is not None:
        return parse_query(_as_text(fetcher()))
    return _default_fetch()


# --- Event building -------------------------------------------------------------

def build_event_for(concert: WuxiConcert, today=None) -> "Event":
    """构建一场 Event（冻结 build_event 链）。

    * ``raw_date_text`` = concerttime_new 完整时间（Asia/Shanghai 墙钟）。
    * ``raw_performer_text`` = concert_staff（艺术家）。
    * ``raw_program_text`` = Info 去 HTML 曲目文本 + 标题（供 classify 诚实裁决）；
      若无 Info，回退到标题本身（标题多含作曲家/作品 → 亦能驱动 CLASSICAL）。
    * ``raw_venue_text`` = concert_address（无锡场馆）。
    * ``raw_ticket_status`` = None → ticket_status=UNKNOWN（buyTickets 链接不构成在售态证据）。
    """
    program = concert.programme if concert.programme else concert.title
    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=concert.source_url,
        raw_title=concert.title,
        raw_date_text=concert.event_datetime,
        raw_venue_text=concert.venue,
        raw_performer_text=concert.staff,
        raw_program_text=program,
        raw_price_text=None,
        raw_ticket_status=None,   # UNKNOWN（诚实的第三方票务链接非在售态证据）
        raw_page_content=concert.datetime_raw,
    )
    year = int(concert.event_datetime[:4])
    return build_event(candidate, city=SOURCE_CITY, year_hint=year)


def build_all(fetcher: Optional[Callable[[], bytes]] = None,
              query_text: Optional[str] = None,
              today=None) -> List["Event"]:
    """端到端：chanId=37 REST → 无锡场次 → 每场 Event（冻结链）。"""
    if query_text is not None:
        concerts = parse_query(query_text)
    else:
        concerts = discover(fetcher=fetcher)
    events = []
    seen = set()
    for c in concerts:
        ev = build_event_for(c, today=today)
        if ev.event_id in seen:
            continue
        seen.add(ev.event_id)
        events.append(ev)
    return events
