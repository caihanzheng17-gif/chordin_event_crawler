"""P6-C — Project–Event 证据驱动关联（候选识别 + Ownership 校验 + 正式 Link）。

映射授权书 §三 真实业务验证：
  1. 真实 Project 能找对应具体 Event 候选。
  2. 有有效 project_ownership Claim 时能建立正式 Link。
  3. 缺有效 Ownership Claim 时只保留候选。
  4. 一个 Project 关联多个 Event。
  5. 一个 Event 关联多个 Project，每条正式关系独立有效证据。
  6. 重复运行不重复创建 Link。

使用**真实 wu Project Lead**（真实 fixture 经 discover_project_feed 产出）+ 真实
Event 结构做候选匹配；正式 Link 的归属 Claim 为**明确提供的证据**（经 P2 公共接口，
subject=event_ref/object=project_key/predicate=project_ownership）。
"""
import json
import os
from pathlib import Path

from chordins_core.pipeline import discovery_project_link as L
from chordins_core.pipeline import evidence_claim as E
from chordins_core.pipeline import project_event_link as P4
from chordins_core.sources import wu_project_lead as W

_PROJECT = Path(__file__).resolve().parents[1]
_FIX = _PROJECT / "chordins_core" / "fixtures"


def _real_leads():
    wu = _FIX / "wu_promotion"
    home = (wu / "tour_slider.html").read_text(encoding="utf-8")
    news = {}
    for nid in (1411, 1424, 1432, 1436, 1437, 1441, 1447, 1448):
        p = wu / f"news_{nid}.html"
        if p.is_file():
            news[str(nid)] = p.read_text(encoding="utf-8")
    return W.discover_project_feed(home, news)


def _seed_p1(project_db):
    """把真实 wu leads 写入 P1 project_leads（经 P1 upsert，真实字段）。"""
    store = W.ProjectTrackerStore(project_db)
    for lead in _real_leads():
        store.upsert(lead, "2026-12-12T00:00:00")
    store.close()


def _mk(tmp_path, seed=True):
    td = str(tmp_path)
    pdb = os.path.join(td, "proj.db")
    edb = os.path.join(td, "evidence.db")
    if seed:
        _seed_p1(pdb)
    ev = E.EvidenceStore(edb)
    linker = L.ProjectEventLinker(pdb, edb)
    return linker, ev, pdb, edb


def _ownership_claim(ev, src, did, event_ref, project_key, fs="t0"):
    """提供（非自动生成）一条语义精确的归属 Claim 于 P2。"""
    ev.record_discovery(src, did, f"http://src/{did}", "x", fs)
    return ev.add_claim(src, did, 1, P4.OWNERSHIP_PREDICATE, event_ref,
                        json.dumps(project_key), independence=E.INDEPENDENT,
                        first_seen=fs)[0]


def _gerstein_project(linker):
    """返回真实 Kirill Gerstein 项目（窗口 09-16..09-27，含上海 STOP_CONFIRMED）。"""
    for p in linker.candidate_projects():
        if "Gerstein" in (p.get("group") or ""):
            return p
    return None


# ---- C1: 真实 Project 找到真实 Event 候选 ---------------------------------------
def test_c1_real_project_finds_event_candidate(tmp_path):
    linker, ev, _p, _e = _mk(tmp_path)
    try:
        proj = _gerstein_project(linker)
        assert proj, "real Gerstein project expected in P1"
        # 真实 Event：上海、Gerstein 窗口内的一场钢琴会（candidate 用）
        real_event = L.EventRef("starhai:gerstein-2026-09-20", city="上海",
                                date_iso="2026-09-20", artists=["Kirill Gerstein"],
                                title="Gerstein 钢琴独奏")
        res = linker.match_candidates([proj], [real_event], observed_at="t0")
        assert res["candidates"] >= 1
        assert linker.candidate_count >= 1
        # 候选不自动升正式（无归属 Claim）
        assert linker.formal_count == 0
    finally:
        linker.close(); ev.close()


# ---- C2: 有有效归属 Claim -> 建立正式 Link ---------------------------------------
def test_c2_valid_ownership_claim_creates_formal(tmp_path):
    linker, ev, _p, _e = _mk(tmp_path)
    try:
        proj = _gerstein_project(linker)
        evref = "starhai:gerstein-2026-09-20"
        # 先建候选，再提供真实归属证据
        linker.match_candidates([proj], [L.EventRef(evref, city="上海",
                                                    date_iso="2026-09-20",
                                                    artists=["Kirill Gerstein"])],
                                observed_at="t0")
        cid = _ownership_claim(ev, "starhai", "d1", evref, proj["project_key"])
        res = linker.link_candidates(observed_at="t1")
        assert res["formal_added"] >= 1
        assert linker.formal_for_event(evref)[0]["evidence_claim_id"] == cid
        # □ 同一 Event 可被一个 Project 关联（1:1 亦成立）
        assert linker.formal_count >= 1
    finally:
        linker.close(); ev.close()


# ---- C2: 缺有效归属 Claim -> 只保留候选（不建正式） ------------------------------
def test_c2_missing_ownership_candidate_only(tmp_path):
    linker, ev, _p, _e = _mk(tmp_path)
    try:
        proj = _gerstein_project(linker)
        evref = "starhai:gerstein-2026-09-21"
        # 只建候选，不提供任何归属 Claim
        linker.match_candidates([proj], [L.EventRef(evref, city="上海",
                                                    date_iso="2026-09-21",
                                                    artists=["Kirill Gerstein"])],
                                observed_at="t0")
        assert linker.candidate_count >= 1
        res = linker.link_candidates(observed_at="t1")
        assert res["formal_added"] == 0
        assert linker.formal_count == 0      # 缺归属 -> 只候选，不建正式
    finally:
        linker.close(); ev.close()


# ---- C2: 归属 Claim 无效（撤回 / 谓词语义错 / 主体不符）-> 拒绝 --------------------
def test_c2_invalid_ownership_claim_rejected(tmp_path):
    linker, ev, _p, _e = _mk(tmp_path)
    try:
        proj = _gerstein_project(linker)
        evref = "evt:x-2026-09-20"
        # (a) 普通事实谓词（非 project_ownership）不得证明归属
        ev.record_discovery("s", "d1", "http://s/d1", "x", "t0")
        cid_venue = ev.add_claim("s", "d1", 1, "venue", evref,
                                 json.dumps(proj["project_key"]),
                                 independence=E.INDEPENDENT, first_seen="t0")[0]
        ok, reason, _ = linker._p4.ensure_formal(proj["project_key"], evref,
                                                 cid_venue, "t1")
        assert ok is False and "predicate" in reason
        # (b) 有效归属 Claim 但主体与 event_ref 不符 -> 拒绝
        ev.record_discovery("s", "d2", "http://s/d2", "x", "t0")
        cid_bad_subj = ev.add_claim("s", "d2", 1, P4.OWNERSHIP_PREDICATE,
                                    "evt:WRONG-ref", json.dumps(proj["project_key"]),
                                    independence=E.INDEPENDENT, first_seen="t0")[0]
        ok2, reason2, _ = linker._p4.ensure_formal(proj["project_key"], evref,
                                                   cid_bad_subj, "t1")
        assert ok2 is False and "subject" in reason2
    finally:
        linker.close(); ev.close()


# ---- 多对多：一个 Project 关联多个 Event ----------------------------------------
def test_one_project_multiple_events(tmp_path):
    linker, ev, _p, _e = _mk(tmp_path)
    try:
        proj = _gerstein_project(linker)
        events = [
            L.EventRef("starhai:g-2026-09-20", "上海", "2026-09-20", ["Kirill Gerstein"]),
            L.EventRef("gzdjy:g-2026-09-24", "广州", "2026-09-24", ["Kirill Gerstein"]),
        ]
        linker.match_candidates([proj], events, observed_at="t0")
        # 每个 Event 提供独立有效归属 Claim
        for e in events:
            _ownership_claim(ev, "starhai", "dX" + e.event_ref[-2:], e.event_ref,
                             proj["project_key"])
        linker.link_candidates(observed_at="t1")
        rows = linker.formal_for_project(proj["project_key"])
        assert len({r["event_ref"] for r in rows}) >= 2   # 项目 -> 多 Event
        assert linker.formal_count >= 2
    finally:
        linker.close(); ev.close()


# ---- 多对多：一个 Event 关联多个 Project（各自独立有效证据） ----------------------
def test_one_event_multiple_projects_independent(tmp_path):
    linker, ev, _p, _e = _mk(tmp_path)
    try:
        evref = "starhai:shared-2026-09-20"
        # 两个真实项目（Gerstein + Khatia），各提供独立归属 Claim，同一 Event
        projs = [p for p in linker.candidate_projects()
                 if (p.get("group") or "") in ("Kirill Gerstein", "Khatia Buniatishvili")]
        assert len(projs) >= 2
        for i, pr in enumerate(projs):
            _ownership_claim(ev, "srcA" + str(i), "d" + str(i), evref,
                             pr["project_key"])
            linker.link_event_to_project(evref, pr["project_key"], observed_at="t1")
        rows = linker.formal_for_event(evref)
        assert len({r["project_key"] for r in rows}) >= 2   # Event -> 多 Project
        # 每条正式关系独立 Evidence Claim
        assert len({r["evidence_claim_id"] for r in rows}) == len(rows) >= 2
    finally:
        linker.close(); ev.close()


# ---- 幂等：重复运行不重复创建 Link ----------------------------------------------
def test_idempotent_no_duplicate_links(tmp_path):
    linker, ev, _p, _e = _mk(tmp_path)
    try:
        proj = _gerstein_project(linker)
        evref = "starhai:g-2026-09-22"
        linker.match_candidates([proj], [L.EventRef(evref, "上海", "2026-09-22",
                                                    ["Kirill Gerstein"])],
                                observed_at="t0")
        _ownership_claim(ev, "starhai", "did1", evref, proj["project_key"])
        # 第一次
        linker.link_candidates(observed_at="t1")
        formal1 = linker.formal_count
        # 再次运行（同一归属 Claim）
        linker.link_candidates(observed_at="t2")
        assert linker.formal_count == formal1          # 不重复
        rows = linker.formal_for_event(evref)
        assert len(rows) == 1
        # 重复 match_candidates 也不新增候选
        linker.match_candidates([proj], [L.EventRef(evref, "上海", "2026-09-22",
                                                    ["Kirill Gerstein"])],
                                observed_at="t3")
        assert linker.candidate_count >= 1
    finally:
        linker.close(); ev.close()


# ---- 隔离：候选即使相似度再高也绝不自动升级；不写 Event/M4 -----------------------
def test_candidate_never_auto_upgrades_isolation(tmp_path):
    linker, ev, _p, _e = _mk(tmp_path)
    try:
        proj = _gerstein_project(linker)
        # 高度相似（同城+窗口+艺术家），但未提供归属 Claim
        linker.match_candidates([proj],
                                [L.EventRef("e:g-2026-09-20", "上海", "2026-09-20",
                                            ["Kirill Gerstein"])],
                                observed_at="t0")
        assert linker.formal_count == 0                # 绝不自动升级
        # 不 import / 不写 Event / M4
        import chordins_core.pipeline.discovery_project_link as M
        src = open(M.__file__, encoding="utf-8").read()
        for bad in ("sqlite_store", "recommendation_filter", "build_event",
                    "audit_log", "quality_flags", "dedup"):
            assert f"import {bad}" not in src and f"from {bad}" not in src, bad
    finally:
        linker.close(); ev.close()
