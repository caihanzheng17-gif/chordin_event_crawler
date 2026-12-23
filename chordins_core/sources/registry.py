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

观察窗口语义：每次真实来源观察运行必须携带显式 ``observation_window_id``；Collector
为每个稳定键记录其实际出现过的不同窗口集合（同窗重复不计数、不同窗可区分）。Coverage
的窗口数由**真实发现记录**派生，不依赖调用次数、时间戳或全局轮数。来源运行成功但空 /
失败 / 未运行均不构成发现窗口证据。

衔接 P4：P5 不自动产生 ``project_ownership`` 归属 Claim、不把 Discovery Result 当归属
证据、不自动创建 Event；本项目归属仍须遵守 P4 规则。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

KIND_PROJECT = "project"
KIND_CONCRETE_STOP = "concrete_stop"
DISCOVERY_KINDS = (KIND_PROJECT, KIND_CONCRETE_STOP)

# 覆盖证据等级（CoverageStatus 只读派生；能力登记不是覆盖证据）
COV_NONE = "no_evidence"              # 该维度无有效发现记录（仅能力登记）
COV_OBSERVED = "discovery_observed"   # ≥1 有效记录，但真实有效发现窗口 < 2（单窗）
COV_EVIDENCED = "coverage_evidenced"  # ≥2 个不同真实观察窗口均有有效发现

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


# 来源运行结果状态（区分：未运行 / 成功运行(可空) / 运行失败）
RUN_OK = "ok"                # 成功运行（可有或没有发现；空结果不构成发现窗口证据）
RUN_FAILED = "failed"        # 运行失败：绝不当作成功的空观察


class DiscoveryResultCollector:
    """Discovery Result 的轻量累积（跨轮保留，不覆盖式丢弃）。

    每次真实观察运行必须携带**显式的 ``observation_window_id``**：同一运行内的重复
    调用 / 重试 / 多个 Adapter 输入必须复用同一 ID；不同独立运行用不同 ID。轮次身份
    来自调用方提供的真实窗口 ID，**不**用调用次数、时间戳变化或任何全局轮数代替。

    稳定键 ``(source, discovery_identity, kind, city)`` 累积；为该键保存其**实际出现
    过的不同观察窗口**（集合去重：同键同窗口重复添加不重复计数、不同窗口可区分）。
    首见记 ``first_seen``、最近观察记 ``last_seen``（仅元数据，**不作为窗口数量**）。

    来源运行结果单独记录（``source, window_id`` → ok/failed；未记录 = 未运行），
    用于区分"未运行 / 运行成功但空 / 运行失败"。仍是内存结构，不落盘。
    """

    def __init__(self):
        self._records: Dict[Tuple, dict] = {}
        # (source, window_id) -> "ok" | "failed"；缺省 = 该来源在该窗口未运行
        self._source_runs: Dict[Tuple, str] = {}

    def add(self, record: DiscoveryRecord, window_id: str,
            observed_at: Optional[str] = None) -> dict:
        """登记一条真实发现的窗口证据。

        * ``window_id``：本次观察窗口的**显式身份**（必填）。
        * ``observed_at``：可选观察时刻，仅用于维护 first_seen/last_seen 元数据。
        * 同一稳定键在同一窗口重复添加：窗口集合去重，**不**增加窗口数量。
        * 同一稳定键在不同窗口出现：窗口集合累计，窗口数量增加。
        """
        if window_id is None or window_id == "":
            raise ValueError("observation_window_id is required")
        key = record.stable_key()
        prev = self._records.get(key)
        if prev is None:
            entry = {"source": record.source, "kind": record.kind,
                     "city": record.city, "date_range": record.date_range,
                     "source_url": record.source_url,
                     "discovery_identity": record.discovery_identity,
                     "version": record.version,
                     "first_seen": observed_at, "last_seen": observed_at,
                     "windows": set(), "withdrawn": False}
            self._records[key] = entry
        else:
            if observed_at:
                prev["last_seen"] = observed_at
            prev["date_range"] = record.date_range or prev["date_range"]
        # 窗口证据（集合，跨轮）；同一窗口重复添加不重复计数
        self._records[key]["windows"].add(window_id)
        return self._records[key]

    # -- 来源运行结果（区分 未运行/成功空运行/失败运行） ---------------------------

    def mark_source_run(self, source: str, window_id: str, ok: bool) -> None:
        """记录某来源在某窗口的运行结果。

        * ``ok=True``：该来源在该窗口成功运行（可有或没有发现；空结果不构成发现证据）。
        * ``ok=False``：运行失败，**不得**当作成功的空观察。
        * 不调用 = 该来源在该窗口**未运行**（区别于"成功但空"）。
        """
        self._source_runs[(source, window_id)] = RUN_OK if ok else RUN_FAILED

    def run_outcome(self, source: str, window_id: str) -> Optional[str]:
        """返回 ``"ok"`` / ``"failed"``；未记录 = ``None``（未运行）。"""
        return self._source_runs.get((source, window_id))

    def source_runs(self) -> List[dict]:
        return [{"source": s, "window_id": w, "outcome": st}
                for (s, w), st in self._source_runs.items()]

    # -- 读取 --------------------------------------------------------------------

    def records(self, effective_only: bool = False) -> List[dict]:
        out = [r for r in self._records.values()
               if not (effective_only and r["withdrawn"])]
        for r in out:
            r = dict(r)
            r["windows"] = tuple(sorted(r["windows"]))
        return out

    def observations_for(self, city: Optional[str] = None,
                         source: Optional[str] = None,
                         effective_only: bool = False) -> List[dict]:
        out = []
        for r in self._records.values():
            if effective_only and r["withdrawn"]:
                continue
            if city is not None and r["city"] != city:
                continue
            if source is not None and r["source"] != source:
                continue
            out.append(dict(r, windows=tuple(sorted(r["windows"]))))
        return out

    def windows_for(self, key: Tuple[str, str, str, str]) -> Tuple[str, ...]:
        """某稳定键实际出现过的观察窗口（已撤销也保留供溯源，但调用方须过滤）。"""
        r = self._records.get(key)
        return tuple(sorted(r["windows"])) if r else ()

    def negate(self, key: Tuple[str, str, str, str]) -> bool:
        """反证撤销一条发现证据（衔接 P2 撤回语义，**不删除历史**）。

        * 标记 ``withdrawn=True``，保留原记录、观察窗口与 first/last_seen 溯源。
        * 撤销只作用于该稳定键，不传播到其他记录。
        * 已撤销记录不再支持 Coverage；Coverage 由撤销后的**有效**记录重新派生。
        """
        if key not in self._records or self._records[key]["withdrawn"]:
            return False
        self._records[key]["withdrawn"] = True
        return True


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
    """从真实 DiscoveryResult 集合**只读派生**的 Coverage 视图（按维度独立统计）。

    规则（v3 §5.4 / §5.5，观察窗口语义由真实数据支撑）：
    * 仅真实 DiscoveryRecord 产生覆盖证据；只有 Capability 登记 -> ``no_evidence``。
    * 窗口数 = 该维度下**有效（未撤销）**记录里实际出现过的**不同 observation_window_id**
      的并集大小 —— 由 Collector 记录的真实窗口证据派生，**不**用任何全局轮数。
    * ``discovery_observed``：≥1 条有效记录，但真实有效发现窗口 < 2（单窗，不宣称稳定）。
    * ``coverage_evidenced``：该维度在 ≥2 个不同真实观察窗口均有有效发现。
    * 未运行的来源：无观察记录，不产生该来源覆盖；空运行 / 失败运行**不**增加发现窗口。
    * 同一窗口重复调用：不增加窗口数量。
    * 反证撤销（negate）后才移除证据；撤销后由**剩余有效记录**重新派生。
    * 纯只读：不反向修改 Registry 或任何 Collector 记录。
    """

    def __init__(self, registry: Registry, collector: DiscoveryResultCollector):
        self._registry = registry
        self._collector = collector

    @staticmethod
    def _distinct_windows(recs: List[dict]) -> int:
        """有效记录里不同 observation_window_id 的并集大小（真实窗口证据）。"""
        all_windows = set()
        for r in recs:
            all_windows.update(r["windows"])
        return len(all_windows)

    @staticmethod
    def _level_for(windows: int) -> Tuple[str, str]:
        if windows >= 2:
            return COV_EVIDENCED, "sustained coverage across >=2 real observation windows"
        return COV_OBSERVED, "discovered but based on a single real observation window"

    # -- 城市级覆盖 ------------------------------------------------------------
    def city(self, city: str) -> CoverageEntry:
        recs = self._collector.observations_for(city=city, effective_only=True)
        if not recs:
            capable_sources = tuple(self._registry.sources_for_city(city))
            return CoverageEntry(city, None, COV_NONE, 0, capable_sources,
                                 "capability only, no real discovery result")
        windows = self._distinct_windows(recs)
        sources = tuple(sorted({r["source"] for r in recs}))
        level, note = self._level_for(windows)
        return CoverageEntry(city, None, level, windows, sources, note)

    # -- 来源级覆盖 ------------------------------------------------------------
    def source(self, source: str) -> CoverageEntry:
        recs = self._collector.observations_for(source=source, effective_only=True)
        if not recs:
            return CoverageEntry(source, None, COV_NONE, 0, (),
                                 "registered capability only, nothing discovered")
        windows = self._distinct_windows(recs)
        kinds = tuple(sorted({r["kind"] for r in recs}))
        level, note = self._level_for(windows)
        return CoverageEntry(source, None, level, windows, (source,),
                             f"discovered kinds={kinds}; {note}")

    # -- (kind) 级：某类发现是否已有证据 ----------------------------------------
    def for_kind(self, kind: str, city: Optional[str] = None) -> CoverageEntry:
        recs = self._collector.observations_for(city=city, effective_only=True)
        recs = [r for r in recs if r["kind"] == kind]
        if not recs:
            return CoverageEntry(city or "*", kind, COV_NONE, 0, (),
                                 "no real discovery result for this kind")
        windows = self._distinct_windows(recs)
        sources = tuple(sorted({r["source"] for r in recs}))
        level, note = self._level_for(windows)
        return CoverageEntry(city or "*", kind, level, windows, sources, note)

    # -- 香港覆盖判定（真实证据优先） -------------------------------------------
    def hong_kong(self) -> CoverageEntry:
        return self.city(HK_CITY)

    def summarize(self) -> List[CoverageEntry]:
        out = []
        cities = sorted({r["city"] for r in self._collector.records(effective_only=True)})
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
        # M8: curated public publications (official account/web, promoter, media,
        # or social leads) enter only as project Discovery. City support is not
        # asserted here: each submitted publication names its own observed stops.
        SourceCapability(
            source="m8_publication", name="M8 curated public publication intake",
            category="Discovery", cities=(), can_discover_hong_kong=False,
            discovery_kinds=(KIND_PROJECT,),
            run_frequency="curated/manual per observation window",
            basis="M8 publication-project intake; public links only; no account login or crawler"),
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
        # 大陆城市级：浙江交响乐团 —— 逐场 concrete_stop（杭州，Tribe Events 结构化）
        SourceCapability(
            source="zjso", name="浙江交响乐团 ZJSO", category="Discovery",
            cities=("杭州",), can_discover_hong_kong=False,
            discovery_kinds=(KIND_CONCRETE_STOP,),
            run_frequency="offline/real (run_zjso.py)",
            basis="SOURCE_TRUST_MATRIX (zjso) + sources/zjso.py + "
                  "HANGZHOU_ZJSO_SOURCE_RECONNAISSANCE_20261215.md"),
        # 大陆城市级：杭州爱乐（官网乐季页）—— 逐场 concrete_stop（杭州，乐季 Discovery / 核验层）
        SourceCapability(
            source="hpo", name="杭州爱乐乐团 HPO", category="Discovery",
            cities=("杭州",), can_discover_hong_kong=False,
            discovery_kinds=(KIND_CONCRETE_STOP,),
            run_frequency="offline/real (run_hpo_discovery.py)",
            basis="SOURCE_TRUST_MATRIX (hpo) + sources/hpo_discovery.py + "
                  "HZPH_2_DELIVERY.md (官网 plan.html 结构化 SSR 实测)"),
        # 大陆城市级：西安官方票务 snpac（陕西大剧院/西安音乐厅集团）—— 逐场 concrete_stop（西安）
        SourceCapability(
            source="snpac", name="西安票务 SnPAC", category="Discovery",
            cities=("西安",), can_discover_hong_kong=False,
            discovery_kinds=(KIND_CONCRETE_STOP,),
            run_frequency="offline/real (run_snpac.py)",
            basis="SOURCE_TRUST_MATRIX (snpac) + sources/snpac.py + "
                  "XIAN_SOURCE_SURVEY.md (getHotProgramList.xhtml 结构化JSON 实测)"),
        # 大陆城市级：厦门爱乐 —— 逐场 concrete_stop（厦门，官方乐团 NewsList 结构化）
        SourceCapability(
            source="xmpo", name="厦门爱乐乐团 XMPO", category="Discovery",
            cities=("厦门",), can_discover_hong_kong=False,
            discovery_kinds=(KIND_CONCRETE_STOP,),
            run_frequency="offline/real (run_xmpo.py)",
            basis="SOURCE_TRUST_MATRIX (xmpo) + sources/xmpo.py + "
                  "XIAMEN_SOURCE_SURVEY.md (NewsList.ashx 结构化JSON 实测; 反爬403间歇)"),
        # 大陆城市级：闽南大戏院 —— 逐场 concrete_stop（厦门，searchV5 票务 复用 gzdjy 契约）
        SourceCapability(
            source="mndxy", name="闽南大戏院 MNDXY", category="Discovery",
            cities=("厦门",), can_discover_hong_kong=False,
            discovery_kinds=(KIND_CONCRETE_STOP,),
            run_frequency="offline/real (run_mndxy.py)",
            basis="SOURCE_TRUST_MATRIX (mndxy) + sources/mndxy.py + "
                  "XIAMEN_SOURCE_SURVEY.md (searchV5 urlencoded jsondata, OrgId=87/SiteId=53)"),
        # 大陆城市级：重庆大剧院（保利 platform-backend）—— 逐场 concrete_stop（重庆）
        # 历史调查 (CHONGQING_SOURCE_SURVEY, 2026-12-16) 曾判 cqdjy 为「疑似停放页/无结构化站」→
        # 重庆暂缓。M7-CQD-R (2026-12-20) 复测证伪：cqdjy.polyt.cn 是与无锡 wxdjy/武汉 whqt 完全
        # 同构的保利 thpc-web 站点，裸 HTML 是空 #app Vue 壳（历史误判根因），带公开 Channel:
        # theatre_pc 头 + City-Code:500100 即返回重庆大剧院真实逐场榜单。复用 floor-bill-board
        # 发现 + good/shows 逐场契约。见 M7_CHONGQING_GRAND_THEATER_*。
        SourceCapability(
            source="cqdjy", name="重庆大剧院 (保利 platform-backend)", category="Discovery",
            cities=("重庆",), can_discover_hong_kong=False,
            discovery_kinds=(KIND_CONCRETE_STOP,),
            run_frequency="offline/real (run_cqdjy.py)",
            basis="SOURCE_TRUST_MATRIX (cqdjy) + sources/cqdjy.py + "
                  "M7_CHONGQING_GRAND_THEATER_REASSESSMENT_20261220.md "
                  "(platform-backend: floor-bill-board + good/shows, Channel=theatre_pc, City-Code=500100)"),
        # 大陆城市级：温州大剧院（保利 platform-backend）—— 逐场 concrete_stop（温州）
        # M7-NCW-Z-R (2026-12-20) 复测证伪历史「温州暂缓」误判：wzdjy.polyt.cn 也是与无锡
        # wxdjy/武汉 whqt/重庆 cqdjy 完全同构的保利 thpc-web 站点，带公开 Channel: theatre_pc
        # 头 + City-Code:330300 即返回温州大剧院真实逐场榜单（含邻市夹带，严格按 cityName==温州
        # 且 placeCname 含"温州大剧院"过滤）。复用 floor-bill-board 发现 + good/shows 逐场契约。
        SourceCapability(
            source="wzdjy", name="温州大剧院 (保利 platform-backend)", category="Discovery",
            cities=("温州",), can_discover_hong_kong=False,
            discovery_kinds=(KIND_CONCRETE_STOP,),
            run_frequency="offline/real (run_wzdjy.py)",
            basis="SOURCE_TRUST_MATRIX (wzdjy) + sources/wzdjy.py + "
                  "M7_NEW_CITIES_NINGBO_GUIYANG_WENZHOU_20261220.md "
                  "(platform-backend: floor-bill-board + good/shows, Channel=theatre_pc, City-Code=330300)"),
        # 大陆城市级：武汉琴台大剧院/音乐厅（保利 platform-backend）—— 逐场 concrete_stop（武汉）
        # 历史 R1-C 曾把 code1038 判为"渠道鉴权需逆向"导致 DEFER；M7-WH-R (2026-12-20) 复测证伪：
        # 1038 仅因缺公开 HTTP header `Channel: theatre_pc` 触发，带正确头即返回 200，与无锡
        # wxdjy 同构，复用 floor-bill-board 发现 + good/shows 逐场契约。见 M7_WUHAN_QINTAI_REASSESSMENT。
        SourceCapability(
            source="whqt", name="武汉琴台大剧院/琴台音乐厅", category="Discovery",
            cities=("武汉",), can_discover_hong_kong=False,
            discovery_kinds=(KIND_CONCRETE_STOP,),
            run_frequency="offline/real (run_whqt.py)",
            basis="SOURCE_TRUST_MATRIX (whqt) + sources/whqt.py + "
                  "M7_WUHAN_QINTAI_REASSESSMENT_20261220.md "
                  "(platform-backend: floor-bill-board + good/shows, Channel=theatre_pc)"),
        # 大陆城市级：无锡保利平台（无锡大剧院/无锡交响音乐厅/宜兴保利）—— 逐场 concrete_stop（无锡）
        # 两层契约（recon 实测 2026-12-18）：floor-bill-board 发现 + good/shows/{pid} 逐场
        # showTime(日期+开演钟点)/场所/票档；票态歧义(stopSale)不虚构 -> 保留 UNKNOWN。
        SourceCapability(
            source="wxdjy", name="无锡保利平台 (无锡大剧院等)", category="Discovery",
            cities=("无锡",), can_discover_hong_kong=False,
            discovery_kinds=(KIND_CONCRETE_STOP,),
            run_frequency="offline/real (run_wxdjy.py)",
            basis="SOURCE_TRUST_MATRIX (wxdjy) + sources/wxdjy.py + "
                  "M7_WUXI_CITYWIDE_CLASSICAL_SUPPLY_RECON_20261218.md "
                  "(platform-backend: floor-bill-board + good/shows)"),
        # 大陆城市级：无锡交响乐团官网 REST（chanId=37）—— 逐场 concrete_stop（无锡）
        SourceCapability(
            source="wuxisymphony", name="无锡交响乐团 WuxiSymphony", category="Discovery",
            cities=("无锡",), can_discover_hong_kong=False,
            discovery_kinds=(KIND_CONCRETE_STOP,),
            run_frequency="offline/real (run_wuxisymphony.py)",
            basis="SOURCE_TRUST_MATRIX (wuxisymphony) + sources/wuxisymphony.py + "
                  "M7_WUXI_CITYWIDE_CLASSICAL_SUPPLY_RECON_20261218.md "
                  "(customRest query chanId=37 结构化JSON 实测)"),
    ])
