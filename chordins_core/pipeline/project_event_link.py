"""P4 — Project Lead ↔ Event Many-to-Many 关联（有证据约束）。

在 Project Lead 自有库与 Evidence Claim 库的既定边界内，建立两类关联：

* ``candidate_links``（项目自有库）：**尚未确认**的候选关系（POSSIBLE / 仅城市级线索），
  需要 ``uncertain_reason``，不需要 Claim，**永不自动升级**为正式关联。
* ``project_event_links``（evidence 库，v3 §4.4 推荐）：**仅由有效 Claim 支持**的正式
  关联（CONFIRMED），``evidence_claim_id`` 非空且对应 Claim 必须通过应用层校验。

核心边界（v3 §4.1 / §4.2）：

* **STOP_CONFIRMED（场次身份确认）≠ Project Ownership（项目归属确认）**。城市有确认
  场次，不自动证明它属于某 Project Lead；归属必须有语义正确、未撤回的归属 Claim。
* 仅凭城市 / 艺术家 / 标题 / 日期相似，不能建立正式关联。
* 候选关系因相似度或重复运行**绝不自动升级**；正式关联只能由新出现的**有效归属 Claim**
  在 ``project_event_links`` 中新建立（原候选行保留作溯源，不作就地升级）。

跨库约束：SQLite 不支持跨库外键；``project_key`` / ``event_ref`` 仅应用层校验，
不建立跨 SQLite 外键。本阶段不新增 Event、不碰 ``sqlite_store`` / M4 / 正式数据。
"""

from __future__ import annotations

import json
import os
import sqlite3
from typing import Dict, List, Optional, Tuple

from chordins_core.pipeline import evidence_claim as _E

RELATION_POSSIBLE = "POSSIBLE"
RELATION_CONFIRMED = "CONFIRMED"

# 归属 Claim 专用谓词：语义精确的“该场次属于该项目”主张。
# P2 v3 §2.3 的普通事实谓词（event_date/venue/artist/ticket_status/cancelled/
# program/start_time）**不**用于证明归属；归属必须用本精确谓词（见 §五 保守校验）。
# 该谓词加入 P2 谓词词汇集本身属于 Owner Decision（D-OWN-1）：默认启用为“归属”谓词，
# 但普通事实谓词一律拒绝。可通过 overwrite_ownership_predicates 收紧/调整。
OWNERSHIP_PREDICATE = "project_ownership"


# 项目自有库中 candidate_links 的 schema（独立于 P1 project_leads 表，不反悔其语义）。
_CANDIDATE_SCHEMA = """
CREATE TABLE IF NOT EXISTS candidate_links (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    project_key     TEXT NOT NULL,
    event_ref       TEXT,
    city            TEXT,
    relation        TEXT NOT NULL DEFAULT 'POSSIBLE',
    uncertain_reason TEXT,
    source_hint     TEXT,
    first_seen      TEXT,
    last_seen       TEXT,
    UNIQUE (project_key, city, event_ref, relation)
);
"""

# evidence 库中 project_event_links 的 schema（与 P2 / P3 表同库，独立建，不改其语义）。
_FORMAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS project_event_links (
    project_key       TEXT NOT NULL,
    event_ref         TEXT NOT NULL,
    ref_kind          TEXT NOT NULL,
    evidence_claim_id TEXT NOT NULL,
    relation          TEXT NOT NULL DEFAULT 'CONFIRMED',
    first_seen        TEXT NOT NULL,
    last_seen         TEXT,
    PRIMARY KEY (project_key, event_ref, evidence_claim_id)
);
"""


class ProjectEventLinkStore:
    """跨 Project-Lead 库与 Evidence 库的 P4 关联协调器。

    职责：
    * candidate_links 建在 Project Lead 自有库（project_db_path）。
    * project_event_links 建在 evidence 库（evidence_db_path），其 ``evidence_claim_id``
      为本地强键，``project_key`` 应用层校验。
    * 写入正式关联前，复用 P2 ``EvidenceStore`` 做 Claim 存在性 / 撤回 / 谓词语义 /
      主体一致性校验；不满足则拒绝并回落候选，仅返回 (False, reason)。
    """

    def __init__(self, project_db_path: str, evidence_db_path: str):
        self.project_db_path = str(project_db_path)
        self.evidence_db_path = str(evidence_db_path)
        for p in (self.project_db_path, self.evidence_db_path):
            if os.path.dirname(p):
                os.makedirs(os.path.dirname(p), exist_ok=True)
        # 项目自有库：P1 表 + candidate_links。
        self._pconn = sqlite3.connect(self.project_db_path)
        self._pconn.executescript(_CANDIDATE_SCHEMA)
        # evidence 库：理用 P2 EvidenceStore 的连接（供 Claim 校验 + project_event_links）。
        self._evidence = _E.EvidenceStore(self.evidence_db_path)
        self._evidence._conn.executescript(_FORMAL_SCHEMA)
        self._evidence._conn.commit()
        # 归属谓词白名单（默认仅 OWNERSHIP_PREDICATE；普通事实谓词一律拒绝）。
        self._ownership_predicates = {OWNERSHIP_PREDICATE}

    def close(self) -> None:
        self._pconn.close()
        self._evidence.close()

    # -- 候选关联（project 自有库，幂等，永不自动升级） --------------------------

    def add_candidate(self, project_key: str, city: Optional[str],
                      uncertain_reason: Optional[str],
                      source_hint: Optional[str] = None,
                      event_ref: Optional[str] = None,
                      relation: str = RELATION_POSSIBLE,
                      observed_at: Optional[str] = None) -> dict:
        """写入/更新一条候选关联（幂等：同自然键更新 last_seen/first_seen）。

        只允许候选关系；即使后续相似度/重复运行也不会自动升级——正式关联必须由
        有效归属 Claim 在 project_event_links 另行建立。"""
        first_seen = observed_at or ""
        row = self._pconn.execute(
            "SELECT id FROM candidate_links WHERE project_key=? AND city=? "
            "AND (event_ref = ? OR (event_ref IS NULL AND ? IS NULL)) AND relation=?",
            (project_key, city, event_ref, event_ref, relation)).fetchone()
        if row:
            self._pconn.execute(
                "UPDATE candidate_links SET last_seen=?, "
                "uncertain_reason=COALESCE(?,uncertain_reason), "
                "source_hint=COALESCE(?,source_hint) WHERE id=?",
                (observed_at, uncertain_reason, source_hint, row[0]))
            cid = row[0]
        else:
            cur = self._pconn.execute(
                "INSERT INTO candidate_links(project_key,event_ref,city,relation,"
                "uncertain_reason,source_hint,first_seen,last_seen) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (project_key, event_ref, city, relation, uncertain_reason,
                 source_hint, first_seen, observed_at))
            cid = cur.lastrowid
        self._pconn.commit()
        return {"id": cid, "project_key": project_key, "city": city,
                "event_ref": event_ref, "relation": relation,
                "uncertain_reason": uncertain_reason}

    def candidates_for(self, project_key: Optional[str] = None) -> List[dict]:
        q = ("SELECT id,project_key,event_ref,city,relation,uncertain_reason,"
             "source_hint,first_seen,last_seen FROM candidate_links")
        args: tuple = ()
        if project_key:
            q += " WHERE project_key=?"
            args = (project_key,)
        rows = self._pconn.execute(q, args).fetchall()
        return [{"id": r[0], "project_key": r[1], "event_ref": r[2], "city": r[3],
                 "relation": r[4], "uncertain_reason": r[5], "source_hint": r[6],
                 "first_seen": r[7], "last_seen": r[8]} for r in rows]

    # -- 归属谓词配置（保守） ----------------------------------------------------

    def overwrite_ownership_predicates(self, predicates: set) -> None:
        """显式收紧/替换归属谓词白名单（默认仅 ``project_ownership``）。"""
        self._ownership_predicates = set(predicates)

    # -- Claim 有效性校验（应用层，非跨库外键） -----------------------------------

    def validate_ownership_claim(self, evidence_claim_id: str, project_key: str,
                                 event_ref: str) -> Tuple[bool, str]:
        """校验一个 Claim 是否足以证明“event_ref 属于 project_key”。

        校验项（v3 §4.4）：
          1) Claim 存在；
          2) Claim 未撤回；
          3) Claim 未被 CORRECTS/SUPERSEDES 替代（不再是有效证据）；
          4) Claim 谓词确为归属语义（普通城市/艺术家/标题/日期事实一律拒绝）；
          5) Claim 的 subject_uri == event_ref 且 object_json == project_key
             （主体与对象一致性）。
        任一不满足 → (False, reason)。绝不把普通场次事实 Claim 当归属 Claim。"""
        claim = self._evidence.get_claim(evidence_claim_id)
        if claim is None:
            return False, "claim does not exist"
        if self._evidence.is_withdrawn(evidence_claim_id):
            return False, "claim is withdrawn"
        # 未撤回但被 CORRECTS/SUPERSEDES 替代 → 不再是支撑当前事实的有效证据
        replaced = self._evidence._conn.execute(
            "SELECT 1 FROM claim_relations WHERE to_claim=? LIMIT 1",
            (evidence_claim_id,)).fetchone()
        if replaced:
            return False, "claim superseded/corrected (no longer valid evidence)"
        if claim["predicate"] not in self._ownership_predicates:
            return False, (f"predicate '{claim['predicate']}' does not prove "
                           "project ownership (ordinary fact claim rejected)")
        # 主体一致性：subject_uri 是场次、object_json 是项目 key
        if claim["subject_uri"] != event_ref:
            return False, f"claim subject '{claim['subject_uri']}' != event_ref '{event_ref}'"
        try:
            claimed_project = json.loads(claim["object_json"])
        except (TypeError, ValueError):
            return False, "claim object_json is not valid JSON"
        if claimed_project != project_key:
            return False, f"claim object '{claimed_project}' != project_key '{project_key}'"
        return True, "ok"

    # -- 正式关联（evidence 库，幂等，仅有效 Claim 支持） -------------------------

    def ensure_formal(self, project_key: str, event_ref: str,
                      evidence_claim_id: str, observed_at: str,
                      ref_kind: str = "event_id",
                      relation: str = RELATION_CONFIRMED,
                      reconfirm: bool = False) -> Tuple[bool, str, Optional[dict]]:
        """在有效归属 Claim 支持下新增/幂等维护一条正式关联。

        仅当 :meth:`validate_ownership_claim` 通过才写入。返回
        ``(ok, reason, row_or_none)``。

        幂等键 = ``(project_key, event_ref, evidence_claim_id)``（v3 §4.3）：
        * 首次：写入，first_seen=observed_at，last_seen=observed_at。
        * 重复：不产生重复记录；``first_seen`` 保留；``last_seen`` 仅在显式
          ``reconfirm=True``（真实再次观察）时刷新，普通重复读/无变化抓取不刷新。
        * 不同有效 Claim 支持同一项目—场次关系 → 各自独立行，证据可追溯。
        """
        ok, reason = self.validate_ownership_claim(evidence_claim_id, project_key,
                                                   event_ref)
        if not ok:
            return False, reason, None
        row = self._evidence._conn.execute(
            "SELECT project_key,event_ref,ref_kind,evidence_claim_id,relation,"
            "first_seen,last_seen FROM project_event_links "
            "WHERE project_key=? AND event_ref=? AND evidence_claim_id=?",
            (project_key, event_ref, evidence_claim_id)).fetchone()
        if row:
            if reconfirm:
                self._evidence._conn.execute(
                    "UPDATE project_event_links SET last_seen=? "
                    "WHERE project_key=? AND event_ref=? AND evidence_claim_id=?",
                    (observed_at, project_key, event_ref, evidence_claim_id))
                self._evidence._conn.commit()
            return True, "ok", self._formal_row(row) if row else None
        self._evidence._conn.execute(
            "INSERT INTO project_event_links(project_key,event_ref,ref_kind,"
            "evidence_claim_id,relation,first_seen,last_seen) VALUES(?,?,?,?,?,?,?)",
            (project_key, event_ref, ref_kind, evidence_claim_id, relation,
             observed_at, observed_at))
        self._evidence._conn.commit()
        return True, "ok", None

    def formal_links_for_event(self, event_ref: str) -> List[dict]:
        rows = self._evidence._conn.execute(
            "SELECT project_key,event_ref,ref_kind,evidence_claim_id,relation,"
            "first_seen,last_seen FROM project_event_links WHERE event_ref=? "
            "ORDER BY project_key, evidence_claim_id", (event_ref,)).fetchall()
        return [self._formal_row(r) for r in rows]

    def formal_links_for_project(self, project_key: str) -> List[dict]:
        rows = self._evidence._conn.execute(
            "SELECT project_key,event_ref,ref_kind,evidence_claim_id,relation,"
            "first_seen,last_seen FROM project_event_links WHERE project_key=? "
            "ORDER BY event_ref, evidence_claim_id", (project_key,)).fetchall()
        return [self._formal_row(r) for r in rows]

    # -- reads ------------------------------------------------------------------

    def count_formal(self) -> int:
        return int(self._evidence._conn.execute(
            "SELECT COUNT(*) FROM project_event_links").fetchone()[0])

    def count_candidates(self) -> int:
        return int(self._pconn.execute(
            "SELECT COUNT(*) FROM candidate_links").fetchone()[0])

    def _formal_row(self, r: tuple) -> dict:
        return {"project_key": r[0], "event_ref": r[1], "ref_kind": r[2],
                "evidence_claim_id": r[3], "relation": r[4],
                "first_seen": r[5], "last_seen": r[6]}
