"""P6-C — Project Lead ↔ Event 证据驱动关联（候选识别 + Ownership 校验 + 正式 Link）。

完成 P6 最后一个阶段：把真实 P1 Project Lead 与现有 Event Pipeline 确认的具体
Event，在 P4 既有接口与规则约束下做**候选关联**，并仅由**有效 ``project_ownership``
Claim** 驱动建立**正式关联**。

* **C1（候选关联）**：用项目（key/group/window/city_maturity）与真实 Event
  （event_ref/city/date/artists）做**低精度、非升级**的候选匹配——同一城市、日期落在
  项目窗口内、或艺术家与项目 group 相似，任一命中即可作候选。候选
  （``POSSIBLE``）经 P4 ``add_candidate`` 写入 project 自有库，**永不自动升级**为正式。
  * 明确边界：城市有确认场次（STOP_CONFIRMED）≠ 项目归属；仅凭城市/艺术家/标题/日期
    相似，不能建立正式关联（P4 §四）。
* **C2（正式关联与 Ownership Claim 校验）**：对候选，在 P2 中查找谓词为
  ``project_ownership``、``subject_uri==event_ref``、``object_json==project_key`` 的
  Claim；逐条经 **P4 ``validate_ownership_claim``** 校验（存在/未撤回/未被替代/谓词语义/
  主体一致性），通过才经 **P4 ``ensure_formal``** 建立正式 ``CONFIRMED`` Link。
  * P6 **不新增、不伪造、不自动生成归属 Claim**——归属证据必须已存在于证据层（由来源
    明确陈述），P6 只做校验与落 Link；缺失 → 仅保留候选。
* **C3（接入 P6 编排）**：以可注入模块复用 P4 ``ProjectEventLinkStore``；幂等（P4
  ``add_candidate`` / ``ensure_formal`` 均幂等）；**不新增独立关联数据库**、不重复建设
  P4；不写 Event / M4 / Frozen Core / 正式数据 / current_run。

真实业务验证会显式区分：
  * **真实候选数量**（POSSIBLE，来自真实 P1 + 真实 Event 匹配）；
  * **正式 Link 数量**（CONFIRMED，仅由有效归属 Claim 支撑）。
"""
from __future__ import annotations

import json
import re
from typing import Dict, Iterable, List, Optional

from chordins_core.pipeline import evidence_claim as _E
from chordins_core.pipeline import project_event_link as P4


class EventRef:
    """现有 Event Pipeline 确认的一个具体 Event 的**只读输入信封**（非新数据库）。

    ``event_ref`` 用该来源的稳定场次身份（与 Event Pipeline 逐 session 身份一致，
    例如 hkphil ``slug#date`` / tjyy8 ``pid:session``）。
    """

    def __init__(self, event_ref: str, city: str = "", date_iso: str = "",
                 artists: Optional[List[str]] = None, title: str = ""):
        self.event_ref = event_ref
        self.city = city or ""
        self.date_iso = date_iso or ""
        self.artists = [str(a) for a in (artists or [])]
        self.title = title or ""


class ProjectEventLinker:
    """P6-C 编排器：候选识别 + Ownership 校验 + 正式 Link，全部经 P4 接口。

    ``project_db_path``：P1 project_leads + P4 candidate_links（project 自有库）。
    ``evidence_db_path``：P2 + P3 + P4 project_event_links（evidence 库）。
    """

    #: 归属 Claim 谓词白名单（与 P4 默认一致；不自行扩到普通事实谓词）。
    OWNERSHIP = P4.OWNERSHIP_PREDICATE

    def __init__(self, project_db_path: str, evidence_db_path: str):
        self._p4 = P4.ProjectEventLinkStore(project_db_path, evidence_db_path)
        self._evidence = self._p4._evidence          # 只读 P2 归属 Claim 查询

    def close(self) -> None:
        self._p4.close()

    # ------------------------------------------------------------------
    # C1：候选识别（真实 P1 项目 × 真实 Event）
    # ------------------------------------------------------------------
    def candidate_projects(self) -> List[dict]:
        """枚举 project_leads 的全部项目（读 current JSON，含 city_maturity）。"""
        rows = self._p4._pconn.execute(
            "SELECT key,current FROM project_leads").fetchall()
        out = []
        for key, cur in rows:
            try:
                obj = json.loads(cur or "{}")
            except (TypeError, ValueError):
                obj = {}
            out.append({
                "project_key": key,
                "group": obj.get("group", ""),
                "window_start": obj.get("window_start"),
                "window_end": obj.get("window_end"),
                "source_url": obj.get("source_url", ""),
                "city_maturity": obj.get("city_maturity", {}) or {},
            })
        return out

    def match_candidates(self, projects: Iterable[dict],
                         events: Iterable[EventRef],
                         observed_at: str = "") -> Dict[str, int]:
        """把项目集合与真实 Event 集合做候选匹配，写入 P4 candidate_links。

        匹配信号（只作 candidate，永不作 formal）：
          * 同城（项目 city_maturity 含 event 城市，STOP_CONFIRMED 或 ANNOUNCED）；
          * 城市确认场次 + 日期落在项目窗口内；
          * 艺术家与项目 group 名称片段重叠。
        任一命中即建候选；全部不命中不建。返回 {candidates, projects, events}。
        """
        obs = observed_at or ""
        events = list(events)
        projects = list(projects)
        cand = 0
        for proj in projects:
            pk = proj["project_key"]
            for ev in events:
                reason = self._match_signal(proj, ev)
                if reason is None:
                    continue
                self._p4.add_candidate(
                    project_key=pk, city=ev.city or None,
                    uncertain_reason=reason,
                    source_hint=proj.get("source_url") or None,
                    event_ref=ev.event_ref, observed_at=obs)
                cand += 1
        return {"candidates": cand,
                "projects_with_match": len({p["project_key"] for p in projects
                                            if self._candidate_hits(p, events)}),
                "events": len(events)}

    def _candidate_hits(self, proj: dict, events: List[EventRef]) -> bool:
        return any(self._match_signal(proj, ev) is not None for ev in events)

    def _match_signal(self, proj: dict, ev: EventRef) -> Optional[str]:
        """返回命中信号描述；无命中返回 None。信号只用于候选，绝不证明归属。"""
        cm = proj.get("city_maturity", {}) or {}
        city_hit = ev.city in cm
        date_hit = self._in_window(ev.date_iso, proj.get("window_start"),
                                   proj.get("window_end"))
        artist_hit = self._artist_overlap(proj.get("group", ""), ev.artists)

        if city_hit and date_hit and artist_hit:
            return ("same_city+window+artist (candidate only, ownership unproven; "
                    "STOP_CONFIRMED ≠ ownership)")
        if city_hit and artist_hit:
            return "same_city+artist (candidate only, no date/window proof)"
        if city_hit and date_hit:
            return "same_city+window (candidate only, no artist proof)"
        if artist_hit and date_hit:
            return "artist+window (candidate only, no city proof)"
        if artist_hit:
            return "artist overlap (candidate only, weak signal)"
        if city_hit:
            # 仅城市：只作城市级线索，明确标注不确定
            return "city-only clue (candidate only, no event identity anchor)"
        return None

    @staticmethod
    def _in_window(date_iso: str, ws: Optional[str], we: Optional[str]) -> bool:
        if not date_iso or not ws:
            return False
        if date_iso < ws:
            return False
        if we and date_iso > we:
            return False
        return True

    @staticmethod
    def _artist_overlap(group: str, artists: List[str]) -> bool:
        g = (group or "").strip().lower()
        if not g:
            return False
        tokens = {t for t in re.split(r"[^a-z0-9]+", g) if len(t) >= 3}
        if not tokens:
            return False
        for a in artists:
            at = {t for t in re.split(r"[^a-z0-9]+", a.lower()) if len(t) >= 3}
            if tokens & at:
                return True
        return False

    # ------------------------------------------------------------------
    # C2：Ownership Claim 校验 + 正式 Link（经 P4）
    # ------------------------------------------------------------------
    def ownership_claim_ids(self, event_ref: str, project_key: str) -> List[str]:
        """在 P2 查找语义精确的归属 Claim（不自动生成；只读现有证据）。"""
        rows = self._evidence._conn.execute(
            "SELECT claim_id,subject_uri,object_json FROM evidence_claims "
            "WHERE predicate=? AND subject_uri=?",
            (self.OWNERSHIP, event_ref)).fetchall()
        out = []
        for cid, subj, obj in rows:
            try:
                if json.loads(obj or "null") == project_key:
                    out.append(cid)
            except (TypeError, ValueError):
                continue
        return out

    def link_event_to_project(self, event_ref: str, project_key: str,
                              observed_at: str = "") -> Dict[str, int]:
        """为 (event, project) 建正式 Link：仅当存在有效归属 Claim。

        逐条候选 Claim 经 P4 ``validate_ownership_claim`` + ``ensure_formal``。
        无有效归属 Claim -> 不建正式（调用方应先用 match_candidates 留候选）。
        返回 {"formal": 新增正式, "valid_claims": 通过的有效归属数,
              "invalid_claims": 被 P4 拒绝的归属数, "no_claim": 无归属是否缺证据}。
        """
        obs = observed_at or ""
        cid_list = self.ownership_claim_ids(event_ref, project_key)
        formal = 0
        valid = 0
        invalid = 0
        for cid in cid_list:
            ok, reason = self._p4.validate_ownership_claim(cid, project_key, event_ref)
            if not ok:
                invalid += 1
                continue
            valid += 1
            ok2, _r2, _row = self._p4.ensure_formal(project_key, event_ref,
                                                    cid, obs)
            if ok2:
                formal += 1
        return {"formal": formal, "valid_claims": valid,
                "invalid_claims": invalid, "no_claim": len(cid_list) == 0}

    def link_candidates(self, observed_at: str = "") -> Dict[str, int]:
        """对已存在的全部候选，凡有有效归属 Claim 就升级为正式 Link（幂等）。

        候选行保留作溯源，不在原地改为 formal（P4 语义）；正式在
        ``project_event_links`` 另行建立。返回正式新增总数。
        """
        obs = observed_at or ""
        total = 0
        for cand in self._p4.candidates_for():
            pr = cand.get("project_key")
            evref = cand.get("event_ref")
            if evref is None:
                continue
            res = self.link_event_to_project(evref, pr, obs)
            total += res["formal"]
        return {"formal_added": total}

    # -- 读回（区分候选与正式数量） ----------------------------------------------
    @property
    def candidate_count(self) -> int:
        return self._p4.count_candidates()

    @property
    def formal_count(self) -> int:
        return self._p4.count_formal()

    def candidates(self) -> List[dict]:
        return self._p4.candidates_for()

    def formal_for_event(self, event_ref: str) -> List[dict]:
        return self._p4.formal_links_for_event(event_ref)

    def formal_for_project(self, project_key: str) -> List[dict]:
        return self._p4.formal_links_for_project(project_key)
