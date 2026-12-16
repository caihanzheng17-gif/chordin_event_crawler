"""西安官方票务来源 snpac.com Adapter（陕西大剧院·西安音乐厅集团 / XSO）。

数据源
------
``GET https://www.snpac.com/thvendor/ticket/program/getHotProgramList.xhtml``
带**直发请求头 ``cmpappkey: SXtheatre``**（必带，缺则 errcode 1101）返回在售节目
JSON（已验证 2026-12-16，实时 22 条，unauthenticated、无验证码）：

    {"errcode":"0000","success":true,"data":[{program...}, ...]}

每 program 一行，字段完整、结构化：
  * ``cnName``/``briefName`` —— 标题
  * ``startTime`` ``YYYY-MM-DD HH:MM:SS``（含钟点）、``endTime`` —— 单节目的**单一**
    具体场次（本源非多场次文本，1 program → 1 event）
  * ``stadiumName``（场馆，西安音乐厅/陕西大剧院/开元大剧院）、``venueName``（厅）
  * ``minPrice``/``maxPrice`` —— 票价区间
  * ``category`` ∈ {音乐会,戏剧,舞蹈,脱口秀,活动,沉浸式,None}；
    ``smallCategory`` ∈ {古典音乐会, IP音乐会, 非古典曲目音乐会, 中文戏剧, None}
    —— **古典分类证据**（来源侧标签），非最终判定
  * ``saleType``（当前全 sale）、``status``（当前全 Y）、``releaseFlag``、``dynamicStatus``
  * ``stadiumCityName``（西安市）、``stadiumCityCode``、``programCode``、``id``
  * ``tag``（自营/不支持退换/演前1小时学生通道 等营销/规则文本）

契约要点（实测，非泛化调查）：
  * 请求头必须是**直接 HTTP header** ``cmpappkey: SXtheatre``；包进 ``Header:`` 包装
    或裸请求 → errcode 1101。
  * **errcode=1101/success=false** 表示鉴权/参数失败，取 data 为空 —— 必须如实记为失败，
    不猜测。
  * **噪声/历史项需客户端过滤**：含「测试项目（请勿购买）」与历史遗留
    「明清皮影艺术博物馆门票」等（过期日期 / 非演出），用 past-date gate + 标题排除。
  * 分类证据（smallCategory=古典音乐会）是来源侧标签；**music_scope 以冻结
    ``classify(title/program/performer)`` 为准**，本节不因来源标签放宽（对齐「为不达
    数量放宽标准」纪律）。字段缺失（performers/program 部分节目无）如实缺失，不推断。

Event 构建（对齐 gzdjy/SHOAC 模式，冻结 Core）：
  RawCandidate -> build_event -> make_event_id -> validate -> apply_lifecycle。
  ticket_status 默认 **UNKNOWN**（来源为销售平台，但无逐场买票状态粒度；仅当出现明确
  负向状态（停售/售罄）才映射非 UNKNOWN，绝不从票价/项目标记推断 ON_SALE）。
  城市=西安（CITY_TZ / _CITY_CANONICAL 已支持）。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Callable, List, Optional
from urllib.request import Request, urlopen

from chordins_core.models.event import Event, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle

SOURCE_NAME = "snpac"
CITY = "西安"

PROGRAM_LIST_URL = (
    "https://www.snpac.com/thvendor/ticket/program/getHotProgramList.xhtml")

# 直发请求头（contract: 必须直接作 header，非 Header 包装）
DEFAULT_HEADERS = {
    "cmpappkey": "SXtheatre",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://www.snpac.com/",
    "Accept": "application/json,text/plain,*/*",
}

# 明确非演出/测试条目标题特征（噪声过滤，实测）
_NOISE_TITLE_MARKERS = ("测试项目", "请勿购买", "博物馆门票", "门票")


@dataclass
class Program:
    """snpac 一个在售节目（= 一个具体场次）。"""
    id: int
    cn_name: str
    brief_name: Optional[str]
    start_time: str                 # YYYY-MM-DD HH:MM:SS（含钟点）
    end_time: Optional[str]
    stadium_name: Optional[str]     # 场馆（西安音乐厅/陕西大剧院/开元大剧院）
    venue_name: Optional[str]       # 厅（交响大厅 等）
    min_price: Optional[float]
    max_price: Optional[float]
    category: Optional[str]         # 来源侧粗分类（音乐会/戏剧/...）
    small_category: Optional[str]   # 来源侧细分类（古典音乐会/...）
    sale_type: Optional[str]
    status: Optional[str]
    stadium_city_name: Optional[str]
    program_code: Optional[str]
    source_url: str

    @property
    def event_date(self) -> str:
        return (self.start_time or "")[:10]

    @property
    def start_clock(self) -> Optional[str]:
        # "YYYY-MM-DD HH:MM:SS" -> "HH:MM"
        if self.start_time and len(self.start_time) >= 16:
            return self.start_time[11:16]
        return None

    def is_noise(self) -> bool:
        t = (self.cn_name or "")
        return any(m in t for m in _NOISE_TITLE_MARKERS)


def _default_fetch(req: Request) -> bytes:
    with urlopen(req, timeout=30) as resp:
        return resp.read()


def fetch_programs(fetcher: Optional[Callable[[Request], bytes]] = None) -> List[Program]:
    """抓取在售节目清单。（一次性全量；本源当前为单页 —— 尚未观察到分页参数。）"""
    fetch = fetcher or _default_fetch
    req = Request(PROGRAM_LIST_URL, headers=DEFAULT_HEADERS)
    raw = fetch(req)
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception as exc:
        raise RuntimeError(f"snpac response not JSON: {exc}") from exc

    code = payload.get("errcode")
    if code not in ("0000", 0) or not payload.get("success"):
        raise RuntimeError(
            f"snpac API not ok: errcode={code!r} success={payload.get('success')!r}")

    rows = payload.get("data") or []
    programs = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        programs.append(_row_to_program(r))
    return programs


def _row_to_program(r: dict) -> Program:
    pid = r.get("id")
    mini = r.get("minPrice")
    maxi = r.get("maxPrice")
    return Program(
        id=pid,
        cn_name=(r.get("cnName") or "").strip(),
        brief_name=r.get("briefName") or None,
        start_time=(r.get("startTime") or "").strip(),
        end_time=(r.get("endTime") or "").strip() or None,
        stadium_name=(r.get("stadiumName") or "").strip() or None,
        venue_name=(r.get("venueName") or "").strip() or None,
        min_price=float(mini) if isinstance(mini, (int, float)) else None,
        max_price=float(maxi) if isinstance(maxi, (int, float)) else None,
        category=r.get("category") or None,
        small_category=r.get("smallCategory") or None,
        sale_type=r.get("saleType") or None,
        status=r.get("status") or None,
        stadium_city_name=r.get("stadiumCityName") or None,
        program_code=r.get("programCode") or None,
        source_url=_safe_url(pid, r.get("programCode")),
    )


def _safe_url(pid, code) -> str:
    # 列表数据无详情页 URL；以 programCode/id 作为稳定溯源（对齐 auditor-source_url 语义：
    # source_url = 来源落地页；此处无独立逐节目详情页 → 用清单 API + 节目标识，非购票直链）。
    return f"{PROGRAM_LIST_URL}#program-{pid}"


def _price_text(p: Program) -> Optional[str]:
    if p.min_price is None:
        return None
    if p.max_price is None or p.max_price == p.min_price:
        return f"{p.min_price:g}"
    return f"{p.min_price:g}-{p.max_price:g}"


def is_concert_category(p: Program) -> bool:
    """来源侧粗筛：仅音乐会 进 Event 构建（戏剧/舞蹈/脱口秀等非古典演出不产候选）。

    注意这是**粗筛**，只过滤明显非音乐演出；music_scope 仍由冻结 classify 判定。
    """
    return (p.category or "") == "音乐会"


def build_program_events(programs: List[Program],
                         today: Optional[date] = None) -> List[Event]:
    """把在售节目映射为具体 Event（1 program → 1 event）。

    仅处理：
      * 非噪声（排除测试项/博物馆门票）且 past-date gate 通过（>= today，客户端过滤，
        因为本源不提供可靠的 IsHistory 门）；
      * 音乐会 category（非音乐会不产候选）。
    分类（music_scope）由冻结 classify 判定；缺失 performers/program 如实为空。
    ticket_status 默认 UNKNOWN（不为达到数量推断 ON_SALE）。
    """
    base = today or date.today()
    base_iso = base.isoformat()
    events: List[Event] = []
    for p in programs:
        if p.is_noise():
            continue
        if not p.event_date or p.event_date < base_iso:
            continue  # past gate（含 2023/2024 历史噪声）
        if not is_concert_category(p):
            continue  # 非音乐会不产候选
        ev = _build_one(p)
        events.append(ev)
    return events


def _build_one(p: Program) -> Event:
    date_part = p.event_date
    time_part = p.start_clock or ""
    raw_date = f"{date_part} {time_part}".strip()
    raw_venue = " ".join(x for x in (p.stadium_name, p.venue_name) if x)
    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=p.source_url,
        raw_title=p.cn_name,
        raw_date_text=raw_date,
        raw_venue_text=raw_venue,
        raw_performer_text=None,   # 列表数据无 performer 字段；如实缺失
        raw_program_text=None,
        raw_price_text=_price_text(p),
        raw_ticket_status=None,
        raw_page_content="",
    )
    event = build_event(candidate, city=CITY, year_hint=int(date_part[:4]))
    # 票价：build_event 从 raw_price_text 继承；这里明示区间字符串。
    event.ticket_price = _price_text(p)
    # ticket_status 保持 UNKNOWN（不对销售平台票态做推断）
    event.ticket_status = map_ticket_status(p)
    event.event_id = make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
        source=event.source or "", source_url=event.source_url or "",
    )
    apply_lifecycle(event, discovery_title=event.event_name)
    return event


def map_ticket_status(p: Program) -> TicketStatus:
    """对在售节目票态的保守映射。

    默认 UNKNOWN；仅当来源给出明确负向状态（status != Y / 落架）才反映为 NOT_ON_SALE。
    我们**不**因 saleType=sale 或存在价格就推断 ON_SALE（无逐场买票状态粒度，且测试
    项/历史项已过滤）。对齐 gzdjy §per-scene 纪律。
    """
    if p.status and str(p.status).strip().upper() not in ("Y", "1", "TRUE"):
        return TicketStatus.NOT_ON_SALE
    return TicketStatus.UNKNOWN
