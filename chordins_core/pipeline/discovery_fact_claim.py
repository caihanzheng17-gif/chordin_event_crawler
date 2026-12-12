"""P6-B — Discovery 字段事实 -> P2 Evidence Claim -> P3 Fact Assessment。

把 P5 Discovery Result 中**明确陈述、可追溯来源**的字段事实，自动转化为 P2
Evidence Claim，并进一步调用 P3 Fact Assessment，形成可运行的自动处理链路。

* **B1（事实提取与 Claim 自动生成）**
  - 只提取 Discovery Result 中明确、非空的字段（kind / city / date_range /
    source_url / discovery_identity），映射为 **discovery 层谓词**（区别于 Event 层
    ``event_date`` / ``venue`` / ``ticket_status`` / ``cancelled`` / ``start_time``），
    **绝不把 Project Lead 层 / 发现层事实降格为 Event 层事实**。
  - 每条非空字段 -> P2 ``EvidenceStore.add_claim``（确定性 ``claim_id``，幂等，
    重复运行不重复创建）；``subject_uri = disco:<source>:<identity>#<city>``（发现层
    主体，与 P1 ``proj:`` / Event 身份分离）。
  - 不同来源/不同发现的独立证据各自保留（``claim_id`` 以 source+discovery_id 区分）。
  - 缺字段证据的发现 -> 不产生虚假 Claim。

* **B2（Assessment 自动生成）**
  - 复用 P3 ``FactAssessmentStore.assess`` 现有评估逻辑，**不直接写 P3 表**、不重实现
    事实评估规则。
  - 幂等 + 部分失败恢复：用 P6 自有 store 的 ``claimed_facts`` 记账表记录
    ``(discovery_key, predicate, subject_uri, claim_id, assess_id)``：
      * 无行                     -> B1+B2 都要做；
      * 有行且 ``assess_id`` 空   -> P2 已成功、P3 失败 -> 重跑**只补 Assessment**；
      * 有行且 ``assess_id`` 已填 -> 已成功 -> 跳过（不重复评估、不重复 Claim）。

边界：不写 Event / M4 / Frozen Core / P1；本模块只调 P2 / P3 的公共接口，是
P6 的调用与协调，事实评估仍由 P3 负责。
"""
from __future__ import annotations

import json
from typing import Dict, List, Optional, Tuple

# P2 / P3 为惰性 import，保证 P6-A 未启用本模块时现有 Event Pipeline 零依赖。
from chordins_core.pipeline import evidence_claim as _E      # P2 公共接口
from chordins_core.pipeline import fact_assessment as _P3    # P3 公共接口

# ---- discovery 层谓词（区别于 Event 层谓词；前缀 discovery_ 显式隔离） ----------
PRED_KIND = "discovery_kind"
PRED_CITY = "discovery_city"
PRED_DATE_RANGE = "discovery_date_range"
PRED_URL = "discovery_url"
PRED_IDENTITY = "discovery_identity"
DISCOVERY_PREDICATES = (PRED_KIND, PRED_CITY, PRED_DATE_RANGE, PRED_URL,
                        PRED_IDENTITY)

# B1 提取映射：字段键 -> (取值函数, 谓词)。只取"非空即明确陈述"的真实字段；
# 不把 payload 中的内嵌信息（如 window / city_maturity）当作 discovery 本身字段推断。
_FACT_GETTERS = (
    ("kind", lambda inp: inp.kind, PRED_KIND),
    ("city", lambda inp: inp.city, PRED_CITY),
    ("date_range", lambda inp: inp.date_range, PRED_DATE_RANGE),
    ("source_url", lambda inp: inp.source_url, PRED_URL),
    ("discovery_identity", lambda inp: inp.discovery_identity, PRED_IDENTITY),
)


def subject_uri_for(source: str, identity: str, city: str) -> str:
    """discovery 层主体 URI：``disco:<source>:<identity>#<city>``。

    ``#<city>`` 区分同一 identity 的多城 leg，避免把同一项目的不同城市误判为相互
    冲突的 ``discovery_city`` 事实；不同来源天然不同 subject -> 独立评估。
    """
    base = f"disco:{source}:{identity}"
    return f"{base}#{city}" if city else base


class DiscoveryFactClaimAssessor:
    """B1+B2 处理器：把一条 Discovery Input 的字段事实写为 P2 Claim + P3 Assessment。

    ``evidence_db``：P2/P3 共用的 ``evidence_claims.db`` 路径（P3 表并入其中，
    与本仓库 P3 语义一致）。
    ``store``：P6 自有 DiscoveryIntegrationStore（承载 claimed_facts 记账，仅协调
    簿记，非重复事实层）。
    """

    def __init__(self, evidence_db: str, store, enabled: bool = True):
        self.evidence_path = str(evidence_db)
        self._store = store
        self.enabled = enabled
        # 打开 P2 与 P3 的**公共接口**；P3 在同一 DB 上建/读 P3 表（不触碰 P2 表）。
        self._ev = _E.EvidenceStore(self.evidence_path)
        self._fa = _P3.FactAssessmentStore(self.evidence_path)

    def close(self) -> None:
        self._fa.close()
        self._ev.close()

    # -- 供编排器调用的入口 ------------------------------------------------------

    def process(self, inp, observed_at: str) -> Dict[str, int]:
        """对一个 DiscoveryInput 执行 B1(claim) + B2(assessment)，幂等。

        返回 ``{"claims": 现有+新增, "created_claims": 新增, "assessed": 新增评估,
        "skipped_assessed": 已评估跳过, "facts": 提取字段数}``。
        不抛业务异常时即整体完成；失败抛异常交编排器标记 RETRYABLE（B2 部分失败
        由 claimed_facts 记账在下次恢复）。
        """
        if not self.enabled:
            return {"claims": 0, "created_claims": 0, "assessed": 0,
                    "skipped_assessed": 0, "facts": 0}
        discovery_key = json.dumps(list(inp.stable_key()), ensure_ascii=False)
        subject = subject_uri_for(inp.source, inp.discovery_identity, inp.city)

        # B1：登记 discovery + 逐字段 Claim（P2 add_claim 幂等，不重复建）。
        version = self._record_discovery(inp, observed_at)
        out = {"claims": 0, "created_claims": 0, "assessed": 0,
               "skipped_assessed": 0, "facts": 0}
        for _field, getter, predicate in _FACT_GETTERS:
            value = getter(inp)
            if value is None or value == "":
                continue          # 缺少明确字段证据 -> 不生成虚假 Claim
            out["facts"] += 1
            cid, created = self._add_claim(inp, version, predicate, subject,
                                           value, observed_at)
            out["claims"] += 1
            if created:
                out["created_claims"] += 1
            # B2：该 (predicate, subject) 的评估（幂等/部分失败恢复）。
            state = self._store.fact_state(discovery_key, predicate, subject)
            if state is not None and state.get("assess_id"):
                out["skipped_assessed"] += 1
                continue
            rec = self._fa.assess(subject, predicate, observed_at)
            aid = rec.get("assess_id") if isinstance(rec, dict) else rec
            self._store.mark_assessed(discovery_key, predicate, subject, aid)
            out["assessed"] += 1
        return out

    # -- B1 内部 ----------------------------------------------------------------

    def _record_discovery(self, inp, observed_at: str) -> int:
        """P2 登记 discovery 身份/版本/观察；返回 version_no。

        ``discovery_id`` 用稳定键字符串（source+identity+kind+city），保证每条
        具体发现结果是一个独立 P2 discovery 身份（不同来源/城市不互相覆盖）。
        """
        discovery_id = self._discovery_id(inp)
        canonical = "|".join([inp.source, inp.kind, inp.city, inp.date_range,
                              inp.discovery_identity, inp.source_url,
                              inp.version or "1"])
        _ident_created, version_no, _ver_created = self._ev.record_discovery(
            inp.source, discovery_id, inp.source_url or "", canonical, observed_at,
            note=f"kind={inp.kind}; city={inp.city}")
        return version_no

    def _discovery_id(self, inp) -> str:
        return "|".join([inp.source, inp.kind, inp.city, inp.discovery_identity])

    def _add_claim(self, inp, version_no: int, predicate: str, subject: str,
                   value: str, observed_at: str) -> Tuple[str, bool]:
        """写一条 P2 字段 Claim；确定性 claim_id 保证重复运行不重复。"""
        cid, created = self._ev.add_claim(
            source=inp.source,
            discovery_id=self._discovery_id(inp),
            version_no=version_no,
            predicate=predicate,
            subject_uri=subject,
            object_json=json.dumps(value, ensure_ascii=False),
            independence=_E.INDEPENDENT,
            first_seen=observed_at,
        )
        # 记账：无论 created，确保 claimed_facts 有行（供部分失败恢复定位）。
        self._store.record_claimed(json.dumps(list(inp.stable_key()), ensure_ascii=False),
                                   predicate, subject, cid)
        return cid, created
