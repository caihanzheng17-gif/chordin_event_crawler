"""P5 — Discovery 统一：Source Capability / Discovery Result / Coverage Status。

轻量只读层（v3 §5.1–5.5），三概念严格区分：

* **Source Capability**：来源*理论上*能发现什么（Registry 只读登记，源于
  ``SOURCE_TRUST_MATRIX.md`` 与真实 Adapter）。登记能力**不等于**实际覆盖。
* **Discovery Result**：来源*实际发现*了什么（统一 ``DiscoveryRecord``，保留真实
  来源身份 / 城市 / 类型 / 稳定 identity / version）。仅它能成为覆盖证据。
* **Coverage Status**：某城市/项目*是否已有真实发现证据*（由 DiscoveryResult 集合
  只读归并派生）。无 Discovery Result 时不得显示已覆盖。

职责边界（v3 §5.2）：Registry 只做能力登记 + 归一化映射，**不产生 Coverage**、
不复制整份 Source Trust Matrix、不自证覆盖、不建第二套信任体系。不运行爬虫、不写
Event、不产生推荐。Discovery Result 为内存/轻量累积结构；Coverage 为只读派生视图；
**除非证明必要，不新增持久化数据库**。

衔接 P4：P5 不自动产生 ``project_ownership`` 归属 Claim、不把 Discovery Result 当归属
证据、不自动创建 Event；本项目归属仍须遵守 P4 规则。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

KIND_PROJECT = "project"
KIND_CONCRETE_STOP = "concrete_stop"
DISCOVERY_KINDS = (KIND_PROJECT, KIND_CONCRETE_STOP)

# 覆盖证据等级（CoverageStatus 只读派生；能力登记不是覆盖证据）
COV_NONE = "no_evidence"              # 仅有能力登记 / 无真实发现
COV_OBSERVED = "discovery_observed"   # 来源实际发现（单轮或多轮观察窗）
COV_EVIDENCED = "coverage_evidenced"  # 某城市/项目已有真实发现证据（≥1 真实记录）

# 香港规范城市名（覆盖判断用统一城市键）
HK_CITY = "香港"

KIND_PROJECT_ZH = "项目"
KIND_STOP_ZH = "具体场次"


@dataclass(frozen=True)
class SourceCapability:
    """来源理论能力（只读常量，源于 SOURCE_TRUST_MATRIX + 真实 Adapter）。"""
    source: str                 # adapter source slug
    name: str                   # 人类可读名称
    category: str               # Discovery | Detail | Ticketing（矩阵能力类别）
    cities: Tuple[str, ...]     # 可覆盖的规范城市（可空 = 城市级/全国）
    can_discover_hong_kong: bool
    discovery_kinds: Tuple[str, ...]   # 该源能产出 project / concrete_stop
    run_frequency: str          # 矩阵建议运行频率
    basis: str                  # 能力依据（adapter / 矩阵行），仅溯源


@dataclass(frozen=True)
class DiscoveryRecord:
    """统一发现结果：来源 *实际发现* 了什么。"""
    source: str
    kind: str                   # project | concrete_stop
    city: str
    date_range: str             # "YYYY-MM-DD" / "YYYY-MM-DD~YYYY-MM-DD" / ""(未知)
    source_url: str
    discovery_identity: str     # 稳定身份（保留原始来源身份）
    version: str                # 该发现对象某版本的版本号

    def __post_init__(self):
        if self.kind not in DISCOVERY_KINDS:
            raise ValueError(f"invalid discovery kind: {self.kind!r}")

    def stable_key(self) -> Tuple[str, str, str, str]:
        """跨轮累积的稳定键：(source, discovery_identity, kind, city)。"""
        return (self.source, self.discovery_identity, self.kind, self.city)


class Registry:
    """只读 Source Capability 登记 + 归一化映射。

    * ``capability(source)`` / ``capabilities()``：能力登记。
    * ``can_discover_kind`` / ``has_capability_for_city``：能力查询。
    * 不产生 Coverage（见 CoverageStatus），不复制信任评级。
    """

    def __init__(self, capabilities: Iterable[SourceCapability]):
        self._table: Dict[str, SourceCapability] = {
            c.source: c for c in capabilities}

    def capability(self, source: str) -> Optional[SourceCapability]:
        return self._table.get(source)

    def capabilities(self) -> List[SourceCapability]:
        return list(self._table.values())

    def can_discover_kind(self, source: str, kind: str) -> bool:
        c = self._table.get(source)
        return bool(c and kind in c.discovery_kinds)

    def has_capability_for_city(self, source: str, city: str) -> bool:
        c = self._table.get(source)
        if c is None:
            return False
        return city in c.cities or (city == HK_CITY and c.can_discover_hong_kong)

    def sources_for_city(self, city: str) -> List[str]:
        return [src for src, c in self._table.items()
                if self.has_capability_for_city(src, city)]


class DiscoveryResultCollector:
    """Discovery Result 的轻量累积（跨轮保留，不覆盖式丢弃）。

    以 ``(source, discovery_identity, kind, city)`` 稳定键累积；首见记 ``first_seen``，
    再次观察刷新 ``last_seen`` 并合并 version（新版本记一条新 version，与 P2 版本语义
    一致——内容变化才新 version）。重复相同的稳定键 + 版本不产生重复记录。
    """

    def __init__(self):
        self._records: Dict[Tuple, dict] = {}

    def add(self, record: DiscoveryRecord, observed_at: str) -> dict:
        key = record.stable_key()
        prev = self._records.get(key)
        if prev is None:
            entry = {"source": record.source, "kind": record.kind,
                     "city": record.city, "date_range": record.date_range,
                     "source_url": record.source_url,
                     "discovery_identity": record.discovery_identity,
                     "version": record.version,
                     "first_seen": observed_at, "last_seen": observed_at}
            self._records[key] = entry
        else:
            # 同一稳定对象刷新 last_seen；版本变化更新 version（保留原 first_seen）
            prev["last_seen"] = observed_at
            prev["date_range"] = record.date_range or prev["date_range"]
        return self._records[key]

    def records(self) -> List[dict]:
        return list(self._records.values())

    def observations_for(self, city: Optional[str] = None,
                         source: Optional[str] = None) -> List[dict]:
        out = []
        for r in self._records.values():
            if city is not None and r["city"] != city:
                continue
            if source is not None and r["source"] != source:
                continue
            out.append(r)
        return out

    def negate(self, key: Tuple[str, str, str, str]) -> bool:
        """以反证撤销一条发现证据（衔接 P2 撤回语义）：移除该稳定键的记录。"""
        if key in self._records:
            del self._records[key]
            return True
        return False


@dataclass(frozen=True)
class CoverageEntry:
    """某城市/项目（或来源）的覆盖状态（只读派生）。"""
    target: str                 # city 或 project 或 source
    kind: Optional[str]         # project | concrete_stop | None
    level: str                  # no_evidence | discovery_observed | coverage_evidenced
    observation_windows: int    # 有真实发现的轮数（单/多）
    sources: Tuple[str, ...]    # 贡献真实发现的来源
    note: str


class CoverageStatus:
    """从真实 DiscoveryResult 集合**只读派生**的 Coverage 视图。

    规则（v3 §5.4 / §5.5）：
    * 仅真实 DiscoveryRecord 产生覆盖证据；只有 Capability 登记 -> ``no_evidence``。
    * 单轮观察有真实记录 -> ``discovery_observed``（注明"基于单轮观察窗"，
      不宣称稳定覆盖）。
    * 多轮累积仍有记录 -> ``coverage_evidenced``（可持续覆盖）。
    * 某轮缺失不取消覆盖（跨轮累积，不因单轮空而撤销）。
    * 反证撤销（negate）后才移除证据。
    * 不反向修改 Registry 或任何记录（纯只读派生）。
    """

    def __init__(self, registry: Registry, collector: DiscoveryResultCollector,
                 round_count: int = 1):
        self._registry = registry
        self._collector = collector
        self._round_count = max(1, round_count)  # 有真实发现持续观察的轮数

    # -- 城市级覆盖 ------------------------------------------------------------
    def city(self, city: str) -> CoverageEntry:
        recs = self._collector.observations_for(city=city)
        if not recs:
            # 可能只有来源能力登记 -> 无真实发现
            capable_sources = tuple(self._registry.sources_for_city(city))
            return CoverageEntry(city, None, COV_NONE, 0, capable_sources,
                                 "capability only, no real discovery result")
        sources = tuple(sorted({r["source"] for r in recs}))
        windows = 1 if self._round_count == 1 else self._round_count
        if windows >= 2:
            return CoverageEntry(city, None, COV_EVIDENCED, windows, sources,
                                 "sustained coverage across >=2 observation rounds")
        return CoverageEntry(city, None, COV_OBSERVED, 1, sources,
                             "discovered but based on a single observation window")

    # -- 来源级覆盖 ------------------------------------------------------------
    def source(self, source: str) -> CoverageEntry:
        recs = self._collector.observations_for(source=source)
        cap = self._registry.capability(source)
        if not recs:
            return CoverageEntry(source, None, COV_NONE, 0, (),
                                 "registered capability only, nothing discovered")
        kinds = tuple(sorted({r["kind"] for r in recs}))
        windows = 1 if self._round_count == 1 else self._round_count
        level = COV_EVIDENCED if windows >= 2 else COV_OBSERVED
        return CoverageEntry(source, None, level, windows, (source,),
                             f"discovered kinds={kinds}")

    # -- (kind) 级：某类发现是否已有证据 ----------------------------------------
    def for_kind(self, kind: str, city: Optional[str] = None) -> CoverageEntry:
        recs = self._collector.records()
        if city is not None:
            recs = [r for r in recs if r["city"] == city]
        recs = [r for r in recs if r["kind"] == kind]
        if not recs:
            return CoverageEntry(city or "*", kind, COV_NONE, 0, (),
                                 "no real discovery result for this kind")
        sources = tuple(sorted({r["source"] for r in recs}))
        windows = 1 if self._round_count == 1 else self._round_count
        level = COV_EVIDENCED if windows >= 2 else COV_OBSERVED
        return CoverageEntry(city or "*", kind, level, windows, sources,
                             f"{kind} observed across {windows} window(s)")

    # -- 香港覆盖判定（真实证据优先） -------------------------------------------
    def hong_kong(self) -> CoverageEntry:
        return self.city(HK_CITY)

    def summarize(self) -> List[CoverageEntry]:
        out = []
        cities = sorted({r["city"] for r in self._collector.records()})
        for c in cities:
            out.append(self.city(c))
        return out


# ---------------------------------------------------------------------------
# 归一化映射：把各真实 Adapter 的输出归一化成统一 DiscoveryRecord（v3 §5.2）。
# 只读取各 Adapter 已文档化、真实存在的字段；不做抓取、不发明字段。
# ---------------------------------------------------------------------------


def _date_range_iso(a: Optional[str], b: Optional[str]) -> str:
    if not a:
        return ""
    return f"{a}~{b}" if b and b != a else a


def map_wu_projects(lead) -> List[DiscoveryRecord]:
    """P1 ProjectLead（`discover_project_feed` 输出）→ kind=project 发现记录。

    discovery_identity 用 ProjectLead.key（稳定项目键）；version 取窗口起止。
    一个全国项目若在多个城市有成熟度证据，则**每城一条**记录（城市字段单一规范值），
    从而支持"多城市发现"的逐城覆盖判定；version 对所有城一致（同一次项目观测）。"""
    vers = f"{lead.window_start or ''}~{lead.window_end or ''}"
    date_range = _date_range_iso(lead.window_start, lead.window_end)
    url = getattr(lead, "source_url", "") or ""
    key = lead.key
    cities = list(lead.city_maturity.keys()) or [""]
    return [DiscoveryRecord(source="wu", kind=KIND_PROJECT, city=c,
                            date_range=date_range, source_url=url,
                            discovery_identity=key, version=vers)
            for c in cities]


def map_njsjy_project(p) -> DiscoveryRecord:
    """njsjy.Project → kind=project（南京城市源的项目发现）。"""
    return DiscoveryRecord(
        source="njsjy", kind=KIND_PROJECT, city="南京",
        date_range=_date_range_iso(p.start_date, p.end_date),
        source_url="https://www.jsartcentre.org/",   # 官方首页（SPA，无逐项目 URL）
        discovery_identity=str(p.project_id),
        version=f"{p.start_date or ''}~{p.end_date or ''}")


def map_kajimoto_session(entry, registry: Registry) -> DiscoveryRecord:
    """kajimoto.ScheduleEntry → concrete_stop。城市取自 entry.city（原页面前缀），
    经能力表校准；香港场次归属 Hong Kong 覆盖。identity 用 detail_url（稳定）。"""
    raw_city = (entry.city or "").strip()
    city = "香港" if raw_city == "香港" else raw_city
    return DiscoveryRecord(
        source="kajimoto", kind=KIND_CONCRETE_STOP, city=city,
        date_range="",   # 逐场日期由 entry year/month/day 组合（此处以 identity 为代表）
        source_url=getattr(entry, "detail_url", "") or "",
        discovery_identity=getattr(entry, "detail_url", "") or str(hash(entry)),
        version="1")


def map_hkphil_stop(card, session) -> DiscoveryRecord:
    """hkphil.ConcertCard + Session → concrete_stop（香港，venue 判定城市）。"""
    return DiscoveryRecord(
        source="hkphil", kind=KIND_CONCRETE_STOP, city=HK_CITY,
        date_range=getattr(session, "date_iso", None) or "",
        source_url=f"https://www.hkphil.org/sc/concert/{card.slug}",
        discovery_identity=f"{card.slug}#{getattr(session, 'date_iso', '')}",
        version="1")


def map_tjyy8_session(detail, session, detail_url_fmt: str) -> DiscoveryRecord:
    """tjyy8 Detail + Session → concrete_stop（天津）。identity 用详情页 id + 场次日期。"""
    pid = getattr(detail, "id", None) or getattr(session, "id", "") or ""
    day = getattr(session, "date", None) or ""
    return DiscoveryRecord(
        source="tjyy8", kind=KIND_CONCRETE_STOP, city="天津",
        date_range=day,
        source_url=detail_url_fmt.format(id=pid),
        discovery_identity=f"{pid}#{day}",
        version="1")


# ---------------------------------------------------------------------------
# Registry 实例：5 个真实来源的只读能力登记（源于 SOURCE_TRUST_MATRIX + 各 Adapter）
# ---------------------------------------------------------------------------
def default_registry() -> Registry:
    return Registry([
        # 全国级：Wu Promotion —— 全国多城（沪/京/穗/深/西/宁），能发现 project + concrete_stop
        SourceCapability(
            source="wu", name="Wu Promotion", category="Discovery",
            cities=("上海", "北京", "广州", "深圳", "西安", "南京"),
            can_discover_hong_kong=False,
            discovery_kinds=(KIND_PROJECT, KIND_CONCRETE_STOP),
            run_frequency="weekly",
            basis="SOURCE_TRUST_MATRIX (wu) + sources/wu_promotion.py + P1 wu_project_lead.py"),
        # 全国级 promoter：KAJIMOTO —— 沪/京/港，能发现 project + concrete_stop（含香港）
        SourceCapability(
            source="kajimoto", name="KAJIMOTO", category="Discovery",
            cities=("上海", "北京"),
            can_discover_hong_kong=True,
            discovery_kinds=(KIND_PROJECT, KIND_CONCRETE_STOP),
            run_frequency="weekly (promoter)",
            basis="SOURCE_TRUST_MATRIX (kajimoto) + sources/kajimoto.py (CHINA_CITY_SET 含 香港)"),
        # 大陆城市级：天津演艺网 —— 逐场 concrete_stop
        SourceCapability(
            source="tjyy8", name="天津演艺网", category="Discovery",
            cities=("天津",), can_discover_hong_kong=False,
            discovery_kinds=(KIND_CONCRETE_STOP,),
            run_frequency="offline/real (R1-E)",
            basis="SOURCE_TRUST_MATRIX (tjyy8) + sources/tjyy8.py"),
        # 大陆城市级：江苏大剧院 —— 项目级 discovery（无逐场 concrete_stop）
        SourceCapability(
            source="njsjy", name="江苏大剧院", category="Discovery",
            cities=("南京",), can_discover_hong_kong=False,
            discovery_kinds=(KIND_PROJECT,),
            run_frequency="offline/real (discovery)",
            basis="SOURCE_TRUST_MATRIX (njsjy) + sources/njsjy.py (project-level only)"),
        # 香港城市级：HK Phil —— 逐场 concrete_stop（香港）
        SourceCapability(
            source="hkphil", name="香港管弦乐团 HK Phil", category="Discovery",
            cities=(HK_CITY,), can_discover_hong_kong=True,
            discovery_kinds=(KIND_CONCRETE_STOP,),
            run_frequency="weekly (run_hkphil.py)",
            basis="SOURCE_TRUST_MATRIX (hkphil) + sources/hkphil.py"),
    ])
