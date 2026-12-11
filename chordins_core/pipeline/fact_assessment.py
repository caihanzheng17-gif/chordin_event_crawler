"""P3 — Fact Assessment（Evidence Claim & Fact Assessment 层，只读评估器）。

在 P2 ``evidence_claims.db`` 之上建立不可变、追加式的字段级事实评估：

* **只读**消费 P2 的 Claim / Withdrawal / Relation 证据，绝不写入 Event / M4 /
  ``sqlite_store`` / 正式数据 / current_run / delivery pointer。
* 每次评估生成独立 ``fact_assessments`` 记录，历史不可变、可追溯。
* ``state``（评估状态）与 ``confirmed_level``（独立证据门槛确认等级）是**正交**
  两个维度；``CONFLICTED`` 是状态，不是更高确认等级。
* 确认门槛（``confirmation_rules.min_independent``）与谓词时效（``predicate_tiers``）
  均由配置表承载、可配置，不用硬编码；未决数值显式保留为待 Owner 决策，绝不静默
  使用默认值。
* 同源 DERIVED Claim 不增加独立来源计数；跨库无外键；无 Event 写入。
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from typing import Dict, List, Optional, Tuple

from chordins_core.pipeline import evidence_claim as _E

# ---- 评估状态（state，正交于 confirmed_level） --------------------------------
STATE_CONFIRMED = "CONFIRMED"
STATE_PROBABLE = "PROBABLE"
STATE_UNKNOWN = "UNKNOWN"
STATE_CONFLICTED = "CONFLICTED"
STATES = (STATE_CONFIRMED, STATE_PROBABLE, STATE_UNKNOWN, STATE_CONFLICTED)

# ---- 确认程度（confirmed_level 数值门槛轴；不含 CONFLICTED） ------------------
LEVEL_UNKNOWN = 0
LEVEL_PROBABLE = 1
LEVEL_CONFIRMED = 2

# ---- reason_kind（事实变化与重评原因，v3 3.3） --------------------------------
REASON_NORMAL = "normal"
REASON_SOURCE_CORRECTED = "source_corrected"        # P2 CORRECTS
REASON_FACT_CHANGE = "fact_change"                   # P2 SUPERSEDES
REASON_SYSTEM_RECLASSIFIED = "system_reclassified"   # 系统此前判定有误（非来源问题）
REASON_RETRACTION = "retraction"                     # P2 withdrawal

# ---- 时效 tier（v3 3.4 / 3.5） ------------------------------------------------
TIER_LONG = "LONG"
TIER_MEDIUM = "MEDIUM"
TIER_SHORT = "SHORT"
TIER_CANCEL = "CANCEL"

FRESHNESS_KEEP = "keep"              # 默认：保留，需反证才降级
FRESHNESS_RECHECK = "recheck_window" # SHORT 超窗仅提示重查，不自动改/失效
FRESHNESS_UNDECIDED = "undecided"    # max_age_days 未配置（待 Owner）——显式标记

# v3 3.5：ticket_status 短时效、cancelled 明确取消不长效自动过期
STALE_ACTION_BY_KIND = {
    TIER_LONG: FRESHNESS_KEEP,
    TIER_MEDIUM: FRESHNESS_RECHECK,
    TIER_SHORT: FRESHNESS_RECHECK,
    TIER_CANCEL: FRESHNESS_KEEP,   # 明确取消 ≠ 易变票态，不因时间自动失效
}


def assess_id() -> str:
    """Deterministic-enough unique assessment id (UUID hex)."""
    return uuid.uuid4().hex


# ---------------------------------------------------------------------------
# P3 schema —— 并入 evidence_claims.db，独立于 P2 表；不触碰 P2 表语义。
# 新建库走完整 CREATE；已存在库若缺列走独立幂等 ALTER（见 _ensure_schema）。
# ---------------------------------------------------------------------------
_P3_SCHEMA_NEW = """
CREATE TABLE IF NOT EXISTS confirmation_rules (
    predicate     TEXT PRIMARY KEY,
    tier          TEXT NOT NULL,
    min_independent INTEGER,
    require_independent_only INTEGER NOT NULL DEFAULT 1,
    notes         TEXT
);

CREATE TABLE IF NOT EXISTS predicate_tiers (
    predicate   TEXT PRIMARY KEY,
    freshness_kind TEXT NOT NULL,
    max_age_days INTEGER,
    stale_action TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_assessments (
    assess_id       TEXT PRIMARY KEY,
    subject_uri     TEXT NOT NULL,
    predicate       TEXT NOT NULL,
    value           TEXT NOT NULL,
    state           TEXT NOT NULL,
    confirmed_level INTEGER NOT NULL,
    reason_kind     TEXT NOT NULL,
    based_on_claims TEXT NOT NULL,
    assessed_at     TEXT NOT NULL,
    evidence        TEXT,
    superseded_by   TEXT
);
"""


def _has_column(conn: sqlite3.Connection, table: str, column: str) -> bool:
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    return column in cols


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table,)).fetchone()
    return row is not None


class FactAssessmentStore:
    """P3 不可变事实评估存储，并入 P2 evidence_claims.db。

    只读消费 P2 证据表（evidence_claims / claim_withdrawals / claim_relations /
    discoveries）；只写 P3 自己的三张表（confirmation_rules / predicate_tiers /
    fact_assessments）。不建立跨库外键。
    """

    def __init__(self, path: str):
        self.path = str(path)
        if os.path.dirname(self.path):
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._ensure_schema()
        self._conn.commit()

    # -- schema / migration --------------------------------------------------

    def _ensure_schema(self) -> None:
        """新建库：完整 CREATE。已存在 P2 库：幂等建三表 + 缺列独立 ALTER。

        CREATE 与 ALTER 分开执行，避免对已存在表重复建表/重复主键报错；重复调用
        幂等，不丢任何 P2 记录。
        """
        # ① P2 读取所需证据表：若证据层尚未建（例如只打开 P3），幂等补齐，
        #    使评估器始终能读取 Claim / Withdrawal / Relation。已存在则不重复建。
        if not _table_exists(self._conn, "evidence_claims"):
            self._conn.executescript(_E._SCHEMA)
        # ② 三张 P3 表：新建库用完整 CREATE（含 superseded_by）。
        self._conn.executescript(_P3_SCHEMA_NEW)
        # ③ 既有库若 fact_assessments 缺 superseded_by，独立幂等 ALTER 补齐。
        if _table_exists(self._conn, "fact_assessments") and not _has_column(
                self._conn, "fact_assessments", "superseded_by"):
            self._conn.execute(
                "ALTER TABLE fact_assessments ADD COLUMN superseded_by TEXT")

    def close(self) -> None:
        self._conn.close()

    # -- 配置（可配置门槛/时效；未决数值保留 NULL / 显式 undecided） ------------

    def set_confirmation_rule(self, predicate: str, tier: str,
                              min_independent: Optional[int] = None,
                              require_independent_only: bool = True,
                              notes: Optional[str] = None) -> None:
        self._conn.execute(
            "INSERT INTO confirmation_rules(predicate,tier,min_independent,"
            "require_independent_only,notes) VALUES(?,?,?,?,?) "
            "ON CONFLICT(predicate) DO UPDATE SET "
            "tier=excluded.tier,min_independent=excluded.min_independent,"
            "require_independent_only=excluded.require_independent_only,"
            "notes=excluded.notes",
            (predicate, tier, min_independent, 1 if require_independent_only else 0,
             notes))
        self._conn.commit()

    def get_confirmation_rule(self, predicate: str) -> Optional[dict]:
        row = self._conn.execute(
            "SELECT predicate,tier,min_independent,require_independent_only,notes "
            "FROM confirmation_rules WHERE predicate=?", (predicate,)).fetchone()
        return self._rule_row(row) if row else None

    def set_predicate_tier(self, predicate: str, freshness_kind: str,
                           max_age_days: Optional[int] = None,
                           stale_action: Optional[str] = None) -> None:
        if stale_action is None:
            stale_action = STALE_ACTION_BY_KIND.get(freshness_kind, FRESHNESS_KEEP)
        self._conn.execute(
            "INSERT INTO predicate_tiers(predicate,freshness_kind,max_age_days,"
            "stale_action) VALUES(?,?,?,?) ON CONFLICT(predicate) DO UPDATE SET "
            "freshness_kind=excluded.freshness_kind,"
            "max_age_days=excluded.max_age_days,"
            "stale_action=excluded.stale_action",
            (predicate, freshness_kind, max_age_days, stale_action))
        self._conn.commit()

    def get_predicate_tier(self, predicate: str) -> Optional[dict]:
        row = self._conn.execute(
            "SELECT predicate,freshness_kind,max_age_days,stale_action "
            "FROM predicate_tiers WHERE predicate=?", (predicate,)).fetchone()
        return self._tier_row(row) if row else None

    # -- freshness（与确认等级分离；过期≠撤回≠自动反转；max_age 未配置不静默） ----

    def freshness(self, subject_uri: str, predicate: str,
                  as_of: str) -> dict:
        """返回谓词级时效评估（只读，不改任何 Assessment / Claim）。

        * SHORT/MEDIUM 超窗 → ``stale_action=recheck_window``（仅提示重查），
          不自动改值、不当作失效、不当作来源撤回。
        * CANCEL/LONG → 不因时间自动过期（明确取消≠易变票态）。
        * ``max_age_days`` 未配置（None）→ 显式 ``undecided``，绝不静默用默认天数。
        """
        tier = self.get_predicate_tier(predicate)
        if tier is None:
            return {"predicate": predicate, "freshness_kind": None,
                    "age_days": None, "stale": False, "undecided": True,
                    "stale_action": FRESHNESS_UNDECIDED}
        max_age = tier["max_age_days"]
        if max_age is None:
            return {"predicate": predicate,
                    "freshness_kind": tier["freshness_kind"],
                    "age_days": None, "stale": False, "undecided": True,
                    "stale_action": FRESHNESS_UNDECIDED}
        # 年龄：从该 subject/predicate 最新评估或最新观察时间推算（此处由调用方给 as_of，
        # 评估源码不做“页面更新时间”刷新 Claim 证据时间）。
        age_days = self._age_days(subject_uri, predicate, as_of)
        stale = age_days is not None and age_days > max_age
        action = tier["stale_action"] if stale else "fresh"
        return {"predicate": predicate, "freshness_kind": tier["freshness_kind"],
                "age_days": age_days, "max_age_days": max_age,
                "stale": stale, "undecided": False, "stale_action": action}

    def _age_days(self, subject_uri, predicate, as_of) -> Optional[int]:
        """以最近一次评估时间推算年龄（天数）。无评估则返回 None（无法算龄）。"""
        row = self._conn.execute(
            "SELECT max(assessed_at) FROM fact_assessments "
            "WHERE subject_uri=? AND predicate=?", (subject_uri, predicate)).fetchone()
        if not row or not row[0]:
            return None
        # 简化：调用方（测试/脚本）传入同格式时间戳串；天数按字符串日期头近似。
        try:
            d0 = row[0][:10]
            d1 = as_of[:10]
            from datetime import date
            a = date.fromisoformat(d0)
            b = date.fromisoformat(d1)
            return (b - a).days
        except ValueError:
            return None

    # -- 证据收集（只读 P2 表） -------------------------------------------------

    def _claims_for(self, subject_uri: str, predicate: str) -> List[dict]:
        rows = self._conn.execute(
            "SELECT claim_id,source,discovery_id,version_no,predicate,"
            "subject_uri,object_json,independence,derived_from,first_seen "
            "FROM evidence_claims WHERE subject_uri=? AND predicate=?",
            (subject_uri, predicate)).fetchall()
        claims = []
        for r in rows:
            claims.append({
                "claim_id": r[0], "source": r[1], "discovery_id": r[2],
                "version_no": r[3], "predicate": r[4], "subject_uri": r[5],
                "object_json": r[6], "independence": r[7],
                "derived_from": r[8], "first_seen": r[9],
            })
        return claims

    def _withdrawn_claim_ids(self) -> set:
        rows = self._conn.execute("SELECT DISTINCT claim_id FROM claim_withdrawals")
        return {r[0] for r in rows}

    def _superseded_claim_ids(self) -> dict:
        """P2 claim_relations：CORRECTS / SUPERSEDES → 被替代的 claim 排除出有效证据。
        返回 {to_claim: relation_kind}（一个旧 claim 被哪个关系替代）。"""
        rows = self._conn.execute(
            "SELECT from_claim,to_claim,relation FROM claim_relations")
        result = {}
        for f, t, rel in rows:
            # 任一后向关系使旧 claim 不再作为当前有效事实证据；
            # 同键重复时 CORRECTS 优先生效（来源纠错语义更强）。
            if t not in result or result[t] == "SUPERSEDES":
                result[t] = rel
        return result

    # -- 核心评估（不可变、追加式） ---------------------------------------------

    def assess(self, subject_uri: str, predicate: str, assessed_at: str,
               reason_kind: str = REASON_NORMAL, evidence: Optional[str] = None,
               system_value: Optional[str] = None,
               override_value: Optional[str] = None,
               override_state: Optional[str] = None,
               override_level: Optional[int] = None) -> dict:
        """为 (subject_uri, predicate) 生成一条新评估记录。

        * 只追加，不修改/删除旧 Assessment；按 v3 用后向 ``superseded_by`` 回填
          关联的旧记录（仅当旧记录 superseded_by 仍为 NULL——单后向链接，不覆盖
          既有关联）。
        * 状态/确认等级/原因基于当前有效证据计算；阈值取自配置表，未配置则以
          ``undecided`` 标记，不静默默认。
        """
        aid = assess_id()
        claims = self._claims_for(subject_uri, predicate)
        withdrawn = self._withdrawn_claim_ids()
        replaced = self._superseded_claim_ids()

        # 有效证据：未撤回、且未被 CORRECTS/SUPERSEDES 替代的 Claim
        effective = [c for c in claims
                     if c["claim_id"] not in withdrawn
                     and c["claim_id"] not in replaced]
        used_claim_ids = [c["claim_id"] for c in effective]

        # 触发原因（重评原因优先于 normal）
        effective_reason = self._effective_reason(replaced, claims, withdrawn,
                                                  reason_kind)

        # 计算独立 / 派生证据（同源 DERIVED 不计独立来源）
        independent_sources, derived_count, values_by_source = \
            self._count_evidence(effective)

        rule = self.get_confirmation_rule(predicate)
        min_independent = rule["min_independent"] if rule else None

        # 达成独立门槛？
        met = min_independent is not None and \
            len(independent_sources) >= min_independent

        # 冲突判定：≥2 个不同独立来源且值不同（DERIVED 不参与冲突）
        independent_vals = {values_by_source[src] for src in independent_sources
                            if not values_by_source[src] in (None, "")}
        conflicted = len(independent_vals) >= 2

        if override_state is not None:
            state = override_state
        elif conflicted:
            state = STATE_CONFLICTED
        elif met:
            state = STATE_CONFIRMED
        elif independent_sources or derived_count:
            state = STATE_PROBABLE
        else:
            state = STATE_UNKNOWN

        # 唯一值：independent_vals 为空（无独立证据）时按派生/未知处理
        alone = next(iter(independent_vals)) if len(independent_vals) == 1 else None

        # confirmed_level = “达到多独立来源门槛”，与 state（是否可采信）正交。
        # 冲突（state=CONFLICTED）不影响 level；达成门槛仍是 CONFIRMED 级（v3 3.3）。
        if override_level is not None:
            confirmed_level = override_level
        elif met:
            confirmed_level = LEVEL_CONFIRMED
        elif derived_count or independent_sources:
            confirmed_level = LEVEL_PROBABLE
        else:
            confirmed_level = LEVEL_UNKNOWN

        value = override_value
        if value is None:
            if alone is not None and not conflicted:
                value = alone
            elif system_value is not None:
                value = system_value
            else:
                value = ""   # 未知/冲突：无单一可采信值
        if value is None:
            value = ""

        record = {
            "assess_id": aid, "subject_uri": subject_uri, "predicate": predicate,
            "value": value, "state": state, "confirmed_level": confirmed_level,
            "reason_kind": effective_reason,
            "based_on_claims": json.dumps(used_claim_ids, ensure_ascii=False),
            "assessed_at": assessed_at, "evidence": evidence,
            "superseded_by": None,
            "independent_sources": len(independent_sources),
            "derived_count": derived_count,
            "min_independent": min_independent,
            "threshold_met": met,
        }
        self._insert_assessment(record, assessed_at)
        return record

    def _insert_assessment(self, record: dict, assessed_at: str) -> None:
        self._conn.execute(
            "INSERT INTO fact_assessments(assess_id,subject_uri,predicate,value,"
            "state,confirmed_level,reason_kind,based_on_claims,assessed_at,"
            "evidence,superseded_by) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (record["assess_id"], record["subject_uri"], record["predicate"],
             record["value"], record["state"], record["confirmed_level"],
             record["reason_kind"], record["based_on_claims"], assessed_at,
             record["evidence"], None))
        # 后向 superseded_by：把该 (subject,predicate) 最新一条未被替代的旧评估指向新评估
        self._backfill_superseded_by(record["subject_uri"], record["predicate"],
                                     record["assess_id"])
        self._conn.commit()

    def _backfill_superseded_by(self, subject_uri, predicate, new_aid) -> None:
        """把 (subject,predicate) 最新的旧评估（superseded_by 仍为 NULL）回填为新
        评估的“前身”。这是 v3 定义的后向单一链接：只设一次，不覆盖既有关联，
        因此旧评估事实列不发生任何改变。"""
        row = self._conn.execute(
            "SELECT assess_id FROM fact_assessments "
            "WHERE subject_uri=? AND predicate=? AND assess_id<>? "
            "AND (superseded_by IS NULL OR superseded_by='') "
            "ORDER BY assessed_at DESC, rowid DESC LIMIT 1",
            (subject_uri, predicate, new_aid)).fetchone()
        if row:
            self._conn.execute(
                "UPDATE fact_assessments SET superseded_by=? WHERE assess_id=?",
                (new_aid, row[0]))

    def _effective_reason(self, replaced, claims, withdrawn, reason_kind) -> str:
        # 显式传入的重评原因（fact_change / source_corrected / system_reclassified /
        # retraction）由调用方（上游已识别 CORRECTS/SUPERSEDES/撤回/系统误判）决定，予以保留。
        if reason_kind != REASON_NORMAL:
            return reason_kind
        # reason_kind 默认 normal：从 P2 证据自动判定。
        # 是否有本 subject 的 claim 被撤回 → retraction
        subject_claim_ids = {c["claim_id"] for c in claims}
        if withdrawn & subject_claim_ids:
            return REASON_RETRACTION
        # 是否有本 subject 的旧 claim 被 CORRECTS 或 SUPERSEDES 替代
        rel = {c["claim_id"]: replaced[c["claim_id"]]
               for c in claims if c["claim_id"] in replaced}
        if rel:
            if any(kind == "CORRECTS" for kind in rel.values()):
                return REASON_SOURCE_CORRECTED   # 来源自己纠正 → 来源纠错
            return REASON_FACT_CHANGE            # 事实变化 → 新事实替代旧事实
        return REASON_NORMAL

    def _count_evidence(self, effective) -> Tuple[set, int, Dict[str, str]]:
        """返回 (独立来源集合, 派生 claim 数, {source: 值})。同源 DERIVED 不计独立。"""
        independent_sources = set()
        derived_count = 0
        values_by_source = {}
        for c in effective:
            # 空值不值一提
            if not c["object_json"]:
                continue
            if c["independence"] == "INDEPENDENT" or c["derived_from"] is None:
                independent_sources.add(c["source"])
                values_by_source[c["source"]] = c["object_json"]
            else:
                derived_count += 1
        return independent_sources, derived_count, values_by_source

    # -- 读取 ------------------------------------------------------------------

    def get_latest(self, subject_uri: str, predicate: str) -> Optional[dict]:
        row = self._conn.execute(
            "SELECT assess_id,subject_uri,predicate,value,state,confirmed_level,"
            "reason_kind,based_on_claims,assessed_at,evidence,superseded_by "
            "FROM fact_assessments WHERE subject_uri=? AND predicate=? "
            "AND (superseded_by IS NULL OR superseded_by='') "
            "ORDER BY assessed_at DESC, rowid DESC LIMIT 1",
            (subject_uri, predicate)).fetchone()
        return self._assess_row(row) if row else None

    def assessments_for(self, subject_uri: str, predicate: str) -> List[dict]:
        rows = self._conn.execute(
            "SELECT assess_id,subject_uri,predicate,value,state,confirmed_level,"
            "reason_kind,based_on_claims,assessed_at,evidence,superseded_by "
            "FROM fact_assessments WHERE subject_uri=? AND predicate=? "
            "ORDER BY assessed_at, rowid", (subject_uri, predicate)).fetchall()
        return [self._assess_row(r) for r in rows]

    def count_assessments(self) -> int:
        return int(self._conn.execute(
            "SELECT COUNT(*) FROM fact_assessments").fetchone()[0])

    # -- row helpers -----------------------------------------------------------
    def _rule_row(self, r: tuple) -> dict:
        return {"predicate": r[0], "tier": r[1], "min_independent": r[2],
                "require_independent_only": bool(r[3]), "notes": r[4]}

    def _tier_row(self, r: tuple) -> dict:
        return {"predicate": r[0], "freshness_kind": r[1], "max_age_days": r[2],
                "stale_action": r[3]}

    def _assess_row(self, r: tuple) -> dict:
        return {"assess_id": r[0], "subject_uri": r[1], "predicate": r[2],
                "value": r[3], "state": r[4], "confirmed_level": r[5],
                "reason_kind": r[6], "based_on_claims": r[7],
                "assessed_at": r[8], "evidence": r[9], "superseded_by": r[10]}
