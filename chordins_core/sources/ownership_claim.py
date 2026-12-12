"""Ownership Claim 生产（来源适配层）— tour-stop 直接归属声明 -> P2 claim。

M7 后段：为**真实、可直接定位**的官方巡演归属声明生产 ``project_ownership``
Evidence Claim，供 P6-C 校验并建立正式 Project–Event Link。

既定语义（严格，绝不放宽）：
  * claim: predicate=``project_ownership``, subject_uri=event_id,
    object_json=project_key。
  * **必须有官方来源直接陈述**具体 Event 属于某 Project Lead。以下**不得**作为归属
    依据：艺术家相同；城市相同；日期在窗口；标题相似；P3 CONFIRMED；普通 Discovery
    Fact；多字段组合推导的归属。
  * 官方来源若明确将"某具体场馆、日期的具体演出"列为某次巡演的一站，可据此直接陈述
    生成 Claim。

本模块只做两件事——
  * **提取**：从巡演新闻（如 Wu news_1436 的 "24 号广州…" 直接叙事）把每个"直接点名
    的巡演站"（city + 日期，可含实名场馆）转为一条 ``OwnershipStatement``（带原文
    精确片段 / canonical_url / project_key）。
  * **落 Claim（严格）**：只有当该站能**精确解析**到某个真实 Event ID（**来源同句直接
    关联的** venue 实名 + 日期完全一致 + 艺术家/标题对齐）时，才写 P2 归属 Claim；
    否则保留 Statement、不生成 Claim、不猜 event_id。

重要解析边界（Owner Review 口径）：venue 必须由来源**同句直接关联**该站。若 venue 是
适配层**跨越不同语句推导/补全**的（例如把票链锚文本 星海音乐厅 经硬编码 venue->city
映射回填到叙事句的 广州 站 —— 来源并不把 星海音乐厅 与 "广州 24th" 同句相关），该站
**不得**据此落归属 Claim（既定语义：不以多字段组合推导作为归属依据）。调用方须把这种
推导 venue 标注为 ``venue_direct=False``（或 venue=None）。

边界：不新增数据库；不改 Frozen Core / Event / M4；不自动升级候选；不自动跨来源
合并 Event；不把普通事实 DERIVED 重新分类为归属证据。撤回/纠错遵循 P2 既有规则。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from chordins_core.pipeline import evidence_claim as _E

PREDICATE = "project_ownership"


@dataclass
class OwnershipStatement:
    """一条官方来源直接声明的巡演站归属声明（证据对象，非最终 Claim）。

    字段同时承载"来源身份 / 原始 URL / 精确原文定位 / Event–Project 对应"，
    供 P2 provenance 与 P6-C 校验。
    """
    source: str
    discovery_id: str            # 来源文章/发现身份（如 news_1436）
    canonical_url: str           # 原始 URL
    project_key: str             # object_json 目标（P1 Project Lead key）
    city: str
    date_iso: str                # 该站锚定日期（YYYY-MM-DD）
    venue: Optional[str]         # 原文实名、且与该站同句直接关联的场馆（可为 None）
    excerpt: str                 # 精确原文片段（可精确定位）
    event_id: Optional[str] = None   # 解析到的 Event 身份；未解析前为 None
    version: str = "1"
    venue_direct: bool = True    # venue 是否在来源**同句直接关联**该站（默认直接）；
                                 # False 表示 venue 由调用方/适配层"跨越不同语句推导/补全"，
                                 # 例如把票链里的 星海音乐厅 锚文本经硬编码 venue->city 映射
                                 # 回填到叙事句的 广州 站 —— 这种 venue 不得用于落归属 Claim
                                 # （既定语义：不得以"多字段组合推导"作为归属依据）。

    def as_claim_kwargs(self) -> dict:
        """转成 P2 add_claim 参数（除 event_id 必须已解析）。"""
        return {
            "source": self.source,
            "discovery_id": self.discovery_id,
            "version_no": _parse_version(self.version),
            "predicate": PREDICATE,
            "subject_uri": self.event_id,
            "object_json": json.dumps(self.project_key, ensure_ascii=False),
        }

    def evidence_content(self) -> str:
        """P2 discovery content（版本指纹用）：来源 + 原文 + 场馆日期 + 项目。"""
        return "|".join([self.source, self.canonical_url, self.excerpt,
                         self.venue or "", self.date_iso, self.project_key])


def _parse_version(version: str) -> int:
    try:
        return int(version)
    except (TypeError, ValueError):
        return 1


# ---------------------------------------------------------------------------
# C1：从官方巡演叙事提取"直接点名的巡演站"OwnershipStatement
# ---------------------------------------------------------------------------
# 复用一个来源无关的小哨兵：拥有完整城市名序列的"城市 on the Nth"直接叙事句。
_CITY_DAY_DIRECT_RE = None  # 占位；实际由调用方用 wu_promotion 的 stop 结果驱动


def statements_from_tour_stops(*, source: str, discovery_id: str,
                               canonical_url: str, project_key: str,
                               stops: List[dict], excerpt: str) -> List[OwnershipStatement]:
    """把来源已经"直接解析出的巡演站"（city+date+venue）转为归属声明语句。

    ``stops``: 每个含 {city, date_iso, venue, venue_direct} 的明确巡演站。
    ``city``/``date_iso`` 来自**原文直接点名**（如 news_1436 "24 号广州"）。
    ``venue`` **必须**是该站来源**同句直接关联**的实名场馆；若 venue 是由适配层
    **跨越不同语句**推导/补全（把票链锚文本经硬编码 venue->city 映射回填到站），
    必须传 ``venue_direct=False``（或 venue=None），否则不得用于落归属 Claim。
    ``excerpt``: 直接陈述原文（精确定位片段）。

    对每个站生成一条 ``OwnershipStatement``（``event_id`` 为 None，待解析）。
    """
    out: List[OwnershipStatement] = []
    seen = set()
    for st in stops:
        city = (st.get("city") or "").strip()
        date_iso = (st.get("date_iso") or "").strip()
        if not city or not date_iso:
            continue
        key = (city, date_iso)
        if key in seen:
            continue
        seen.add(key)
        v = (st.get("venue") or "").strip() or None
        vd = bool(st.get("venue_direct", True))
        if v is None:
            vd = False
        out.append(OwnershipStatement(
            source=source, discovery_id=discovery_id,
            canonical_url=canonical_url, project_key=project_key,
            city=city, date_iso=date_iso, venue=v, excerpt=excerpt,
            event_id=None, venue_direct=vd))
    return out


# ---------------------------------------------------------------------------
# C2：精确 name-resolution：直接站 -> 真实 Event ID（严格）
# ---------------------------------------------------------------------------
def resolve_event_id(statement: OwnershipStatement, venue_events: List[dict],
                     city_aliases: Optional[Dict[str, str]] = None) -> Optional[str]:
    """把一条直接声明的站(venue/date/artist)解析到具体 Event ID。

    仅当 **venue 实名一致 + date 完全一致 +（艺术家 或 标题）对齐** 才返回 event_id；
    任一不满足 -> None（拒绝，不猜）。venue 为 None 的站（无实名场馆）一律无法
    精确解析 -> None。
    ``venue_events``: 真实官方 concrete event 列表，每项含 {event_id, venue,
    date_iso, artists:[...], title}。

    归属证据标准（严格）：venue 必须是来源**同句直接关联**该站的实名场馆。
    若 ``statement.venue_direct=False``（venue 由适配层跨越不同语句推导/补全）——
    即使该站 city/date 直接点名、且恰好存在同名 venue event —— 也**拒绝**，不
    用推导的 venue 去钉 event_id（既定语义：不以多字段组合推导作为归属依据）。
    """
    if statement.venue and not statement.venue_direct:
        # venue 是推导/补全的（非来源同句直接关联该站）-> 不得用于落 Claim。
        return None
    if not statement.event_id and not statement.venue:
        return None  # 无实名场馆 -> 无法精确定位，拒绝
    for ev in venue_events:
        if ev.get("date_iso") != statement.date_iso:
            continue
        ev_venue = (ev.get("venue") or "").strip() or ""
        st_venue = (statement.venue or "").strip() or ""
        if not _venue_exact(ev_venue, st_venue, city_aliases):
            continue
        # 场馆+日期一致后，再核对艺术家/标题半对齐（防同名场馆撞车）
        if _artist_or_title_aligned(ev, statement):
            return ev.get("event_id")
    return None


def _venue_exact(ev_venue: str, st_venue: str, aliases: Optional[Dict[str, str]]) -> bool:
    def norm(s: str) -> str:
        s = (s or "").strip().lower().replace(" ", "")
        for a, b in (aliases or {}).items():
            s = s.replace(a, b)
        return s
    evn, stn = norm(ev_venue), norm(st_venue)
    if not evn or not stn:
        return False
    return evn == stn or evn in stn or stn in evn


def _artist_or_title_aligned(ev: dict, statement: OwnershipStatement) -> bool:
    # 防止同名场馆同日撞车：event 的 artist/title 须与"直接声明"对齐。
    # 比对来源：
    #   (a) event artist/title 含 project key 的拉丁团体名片段；
    #   (b) event artist/title 的中文译名片段出现在声明原文 excerpt 中
    #       （Wu 新闻原文同时含拉丁名与中文巡演标题，如 格斯坦/星辰与诗篇）。
    proj_tokens = {t.lower() for t in _tokenize(statement.project_key)}
    excerpt_tokens = {t.lower() for t in _tokenize(statement.excerpt)}
    ev_terms = []
    for a in ev.get("artists") or []:
        ev_terms += _tokenize(a)
    ev_terms += _tokenize(ev.get("title") or "")
    ev_term_set = {t.lower() for t in ev_terms}
    for t in ev_term_set:
        if t in proj_tokens:
            return True
        if any(p in t for p in proj_tokens):
            return True
        if t in excerpt_tokens:
            # 中文译名片段出现在直接声明原文中 -> 视为该站确指这位艺术家
            return True
    return False


def _tokenize(s: str) -> List[str]:
    import re
    # 中文按 2+ 连续汉字；拉丁按 3+ 字母
    out: List[str] = []
    for t in re.findall(r"[一-鿿]{2,}|[a-zA-Z]{3,}", s or ""):
        out.append(t)
    return out


# ---------------------------------------------------------------------------
# C3：落 P2 Claim（严格：仅当 event_id 已精确解析）
# ---------------------------------------------------------------------------
def materialize_ownership_claim(statement: OwnershipStatement, event_id: str,
                                evidence_store: _E.EvidenceStore,
                                observed_at: str,
                                canonical_content: Optional[str] = None,
                                ) -> Tuple[Optional[str], str]:
    """在 event_id 精确解析前提下写一条 P2 ``project_ownership`` Claim。

    * 先 record_discovery（来源身份/版本/URL/观察），再 add_claim。
    * **幂等**：P2 deterministic claim_id，重复运行不重复。
    * 若 event_id 为空或与 Statement 不一致 -> refuse，不写。
    返回 ``(claim_id, created?)`` —— created 用 P2 add_claim 返回值。
    """
    if not event_id:
        return None, "refused: no event_id provided"
    curr = statement.event_id
    if curr and curr != event_id:
        return None, f"refused: statement.event_id {curr} != provided {event_id}"
    cid, created = _write_claim(statement, event_id, evidence_store, observed_at,
                                canonical_content)
    return cid, ("created" if created else "exists")


def _write_claim(statement: OwnershipStatement, event_id: str,
                 evidence_store: _E.EvidenceStore, observed_at: str,
                 canonical_content: Optional[str]) -> Tuple[str, bool]:
    content = canonical_content or statement.evidence_content()
    _ident_created, version_no, _v = evidence_store.record_discovery(
        statement.source, statement.discovery_id, statement.canonical_url,
        content, observed_at, note=f"ownership; city={statement.city}")
    cid, created = evidence_store.add_claim(
        source=statement.source,
        discovery_id=statement.discovery_id,
        version_no=version_no,
        predicate=PREDICATE,
        subject_uri=event_id,
        object_json=json.dumps(statement.project_key, ensure_ascii=False),
        independence=_E.INDEPENDENT,
        first_seen=observed_at,
    )
    return cid, created


def produce_ownership_claims(*, statements: List[OwnershipStatement],
                             venue_events: List[dict],
                             evidence_store: _E.EvidenceStore,
                             observed_at: str,
                             city_aliases: Optional[Dict[str, str]] = None,
                             ) -> Dict[str, object]:
    """端到端：解析每个直接站到 event_id -> 写 P2 归属 Claim。

    返回 {created: [...], refused_no_event: [...], refused_resolve: [...]}。
    未解析到 event_id 的站**只保留语句**，不生成 Claim、不猜。
    """
    created: List[dict] = []
    refused_no_event: List[dict] = []
    refused_resolve: List[dict] = []
    for st in statements:
        evid = resolve_event_id(st, venue_events, city_aliases)
        if evid is None:
            refused_resolve.append({"project_key": st.project_key,
                                    "city": st.city, "date_iso": st.date_iso,
                                    "reason": "no exact venue+date+artist match, "
                                              "or venue-less stop"})
            continue
        st.event_id = evid
        cid, outcome = materialize_ownership_claim(st, evid, evidence_store,
                                                   observed_at)
        created.append({"claim_id": cid, "event_id": evid,
                        "project_key": st.project_key, "city": st.city,
                        "date_iso": st.date_iso, "outcome": outcome})
    return {"created": created, "refused_no_event": refused_no_event,
            "refused_resolve": refused_resolve}
