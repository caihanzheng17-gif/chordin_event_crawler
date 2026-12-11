"""P4 — Project Lead ↔ Event Many-to-Many 测试（真实 SQLite 隔离库，非 mock）。

覆盖任务 §八 13 项验收行为。用隔离临时 project 库 + evidence 库；归属 Claim 为
**明确标注的 fixture 测试 Claim**（source="fixture"），区别于真实来源证据。
验证：STOP_CONFIRMED≠项目归属、Claim 有效性校验、多对多、幂等、候选不自动升级、
迁移保 P1/P2/P3、重开一致、不写 Event/M4。
"""
import gc
import json
import os
import shutil
import sqlite3
import tempfile
from contextlib import contextmanager

from chordins_core.pipeline import evidence_claim as _E
from chordins_core.pipeline import fact_assessment as _F
from chordins_core.pipeline import project_event_link as P
from chordins_core.sources import wu_project_lead as _W


@contextmanager
def _dir():
    td = tempfile.mkdtemp()
    yield td
    gc.collect()
    shutil.rmtree(td, ignore_errors=True)


def _mkstore(td, seed_proj_p1=False):
    """建 two-DB store；可选先在 project 库建 P1 project_leads 表。"""
    pdb = os.path.join(td, "proj.db")
    edb = os.path.join(td, "evidence_claims.db")
    if seed_proj_p1:
        # P1 ProjectTrackerStore 在 project 库建 P1 表并插入一行
        _W.ProjectTrackerStore(pdb)
    e = _E.EvidenceStore(edb)
    s = P.ProjectEventLinkStore(pdb, edb)
    return s, pdb, edb, e


def _ownership_claim(e, src, did, ver, event_ref, project_key, fs="t1", pred="project_ownership"):
    """构造一条明确标注的 fixture 归属 Claim（source 用 "fixture"）。"""
    e.record_discovery(src, did, f"http://fixture/{did}", "x", fs)
    return e.add_claim(src, did, ver, pred, event_ref, json.dumps(project_key),
                       independence=_E.INDEPENDENT, first_seen=fs)[0]


# 1) 有 STOP_CONFIRMED、但无归属 Claim：只进候选，不进正式
def test_stop_confirmed_without_ownership_claim_candidate_only():
    with _dir() as td:
        s, _p, _e, ev = _mkstore(td)
        try:
            # 城市级 STOP_CONFIRMED 线索（无 Event ID、无归属 Claim）
            s.add_candidate("gerstein-tour", "北京", "仅城市+日期，无逐场锚点/无归属 Claim",
                            source_hint="fixture:stop")
            assert s.count_candidates() == 1
            assert s.count_formal() == 0, "no ownership claim -> must NOT be formal"
            # 即使某谓词是普通事实（如 venue），也不能进正式
            c_venue = _ownership_claim(ev, "fixture", "d1", 1, "evt:bj-2026", "北京")
            # 改谓词为 venue 模拟普通事实
            ev._conn.execute("UPDATE evidence_claims SET predicate='venue' WHERE claim_id=?", (c_venue,))
            ev._conn.commit()
            ok, reason, _ = s.ensure_formal("gerstein-tour", "evt:bj-2026", c_venue, "t1")
            assert ok is False and s.count_formal() == 0
            assert "venue" in reason
        finally:
            s.close()


# 2) 有有效归属 Claim：允许建立正式关联
def test_valid_ownership_claim_allows_formal():
    with _dir() as td:
        s, _p, _e, ev = _mkstore(td)
        try:
            cid = _ownership_claim(ev, "fixture", "d1", 1, "evt:bj-2026", "gerstein-tour")
            ok, reason, _ = s.ensure_formal("gerstein-tour", "evt:bj-2026", cid, "t1")
            assert ok is True and s.count_formal() == 1
            rows = s.formal_links_for_event("evt:bj-2026")
            assert rows[0]["evidence_claim_id"] == cid
            assert rows[0]["ref_kind"] == "event_id"
        finally:
            s.close()


# 3) Claim 已撤回：拒绝建立正式关联
def test_withdrawn_claim_refused():
    with _dir() as td:
        s, _p, _e, ev = _mkstore(td)
        try:
            cid = _ownership_claim(ev, "fixture", "d1", 1, "evt:bj-2026", "gerstein-tour")
            ev.withdraw(cid, "source retracted", "t2", _E.WITHDRAWAL_LOCAL)
            ok, reason, _ = s.ensure_formal("gerstein-tour", "evt:bj-2026", cid, "t3")
            assert ok is False and "withdrawn" in reason
            assert s.count_formal() == 0
        finally:
            s.close()


# 4) 谓词只是城市/艺术家/标题/日期事实：拒绝（并覆盖主流谓词集）
def test_ordinary_fact_predicates_refused():
    with _dir() as td:
        s, _p, _e, ev = _mkstore(td)
        try:
            src, did = "fixture", "d1"
            ordinary = ["venue", "artist", "event_date", "program", "start_time",
                        "ticket_status", "cancelled"]
            for i, pred in enumerate(ordinary):
                cid = _ownership_claim(ev, src, did, 1, "evt:bj-2026", "gerstein-tour")
                ev._conn.execute("UPDATE evidence_claims SET predicate=? WHERE claim_id=?",
                                 (pred, cid))
                ev._conn.commit()
                ok, reason, _ = s.ensure_formal("gerstein-tour", "evt:bj-2026", cid, "t1")
                assert ok is False, f"predicate {pred} must be refused"
                assert "does not prove project ownership" in reason
            assert s.count_formal() == 0, "no ordinary fact claim may create formal link"
        finally:
            s.close()


# 5) 同一项目多个城市/场次：一个 Project Lead 关联多个 Event
def test_one_project_many_events():
    with _dir() as td:
        s, _p, _e, ev = _mkstore(td)
        try:
            for evt in ["evt:bj", "evt:sh", "evt:gz"]:
                cid = _ownership_claim(ev, "fixture", "d1", 1, evt, "gerstein-tour")
                ok, _, _ = s.ensure_formal("gerstein-tour", evt, cid, "t1")
                assert ok
            links = s.formal_links_for_project("gerstein-tour")
            assert {l["event_ref"] for l in links} == {"evt:bj", "evt:sh", "evt:gz"}
            assert s.count_formal() == 3
        finally:
            s.close()


# 6) 同一 Event 属于多个 Project Lead：多对多
def test_one_event_many_projects():
    with _dir() as td:
        s, _p, _e, ev = _mkstore(td)
        try:
            # 两个项目的来源公告是不同 discovery => 各自归属 Claim，subject=同一 event
            for did_i, proj in enumerate(["gerstein-tour", "kissin-tour"], 1):
                cid = _ownership_claim(ev, "fixture", f"d{did_i}", 1, "evt:bj-2026", proj)
                ok, _, _ = s.ensure_formal(proj, "evt:bj-2026", cid, "t1")
                assert ok
            links = s.formal_links_for_event("evt:bj-2026")
            assert {l["project_key"] for l in links} == {"gerstein-tour", "kissin-tour"}
        finally:
            s.close()


# 7) 同一正式关系重复写入：幂等，不产生重复记录，first_seen 保留
def test_repeat_formal_idempotent():
    with _dir() as td:
        s, _p, _e, ev = _mkstore(td)
        try:
            cid = _ownership_claim(ev, "fixture", "d1", 1, "evt:bj-2026", "gerstein-tour")
            s.ensure_formal("gerstein-tour", "evt:bj-2026", cid, "2026-12-11T10:00:00")
            # 重复运行（无 reconfirm）不新增、不刷新 last_seen
            ok, _, row = s.ensure_formal("gerstein-tour", "evt:bj-2026", cid, "2026-12-12T10:00:00")
            assert ok and s.count_formal() == 1
            assert row["first_seen"] == "2026-12-11T10:00:00", "first_seen preserved"
            assert row["last_seen"] == "2026-12-11T10:00:00", \
                "repetition without reconfirm must NOT rewrite last_seen"
            # 显式 reconfirm（真实再次观察）才刷新 last_seen
            s.ensure_formal("gerstein-tour", "evt:bj-2026", cid, "2026-12-13T10:00:00", reconfirm=True)
            assert s.formal_links_for_project("gerstein-tour")[0]["last_seen"] == "2026-12-13T10:00:00"
        finally:
            s.close()


# 8) 不同 Claim 支持同一项目—场次关系：保持证据可追溯（独立行）
def test_different_claims_same_relation_traceable():
    with _dir() as td:
        s, _p, _e, ev = _mkstore(td)
        try:
            cid1 = _ownership_claim(ev, "fixture", "d1", 1, "evt:bj-2026", "gerstein-tour", fs="t1")
            cid2 = _ownership_claim(ev, "fixture", "d2", 1, "evt:bj-2026", "gerstein-tour", fs="t2")
            s.ensure_formal("gerstein-tour", "evt:bj-2026", cid1, "t1")
            s.ensure_formal("gerstein-tour", "evt:bj-2026", cid2, "t2")
            rows = s.formal_links_for_project("gerstein-tour")
            assert len(rows) == 2, "each valid claim keeps its own traceable formal row"
            assert {r["evidence_claim_id"] for r in rows} == {cid1, cid2}
        finally:
            s.close()


# 9) 只有城市级线索、无 Event ID：允许保存候选关系
def test_city_only_candidate_allowed():
    with _dir() as td:
        s, _p, _e, ev = _mkstore(td)
        try:
            s.add_candidate("gerstein-tour", "南京", "仅城市级线索，无逐场锚点/无 Event ID")
            c = s.candidates_for("gerstein-tour")
            assert len(c) == 1 and c[0]["event_ref"] is None
            assert c[0]["relation"] == P.RELATION_POSSIBLE
            assert s.count_formal() == 0, "city-only clue never becomes formal"
        finally:
            s.close()


# 10) 候选关系不会因后续相似度/重复运行自动升级
def test_candidate_never_auto_promotes():
    with _dir() as td:
        s, _p, _e, ev = _mkstore(td)
        try:
            cid = _ownership_claim(ev, "fixture", "d1", 1, "evt:bj-2026", "gerstein-tour")
            s.add_candidate("gerstein-tour", "北京", "无归属 Claim 的城市线索", event_ref="evt:bj-2026")
            # 重复运行候选不自动升级；即使在场次证据出现也不自动写正式
            for _ in range(3):
                s.add_candidate("gerstein-tour", "北京", "无归属 Claim 的城市线索",
                                event_ref="evt:bj-2026")
            assert s.count_candidates() == 1, "candidate idempotent"
            assert s.count_formal() == 0, "candidate never auto-promotes"
            # 候选行 relation 保持 POSSIBLE（不被就地打成 CONFIRMED）
            assert s.candidates_for("gerstein-tour")[0]["relation"] == P.RELATION_POSSIBLE
        finally:
            s.close()


# 11) migration 前后的 P1/P2/P3 数据完整
def test_migration_preserves_p1_p2_p3():
    with _dir() as td:
        _s, pdb, edb, ev = _mkstore(td, seed_proj_p1=True)
        # P1 数据：插一行 project_leads
        _s._pconn.execute(
            "INSERT INTO project_leads(key,group_name,window_start,window_end,"
            "source_url,first_seen,last_seen,current) VALUES(?,?,?,?,?,?,?,?)",
            ("gerstein:2026-12-01", "G-test", "2026-12-01", "2026-12-31",
             "http://x", "t0", "t0", "x"))
        _s._pconn.commit()
        # P2 数据：归属 Claim
        cid = _ownership_claim(ev, "fixture", "d1", 1, "evt:bj-2026", "gerstein-tour")
        # P3 数据：facultative assessment
        fa = _F.FactAssessmentStore(edb)
        fa.set_confirmation_rule("venue", _F.TIER_LONG, min_independent=1)
        fa.assess("evt:bj-2026", "venue", "2026-12-11T10:00:00")
        # 打开 P4 store（触发 migration：candidate_links 建在 project 库，project_event_links 建在 evidence 库）
        s = P.ProjectEventLinkStore(pdb, edb)
        try:
            s.ensure_formal("gerstein-tour", "evt:bj-2026", cid, "t1")
            # P1 记录保留
            n_proj = s._pconn.execute("SELECT COUNT(*) FROM project_leads").fetchone()[0]
            assert n_proj == 1
            # P2 Claim 保留
            assert s._evidence.get_claim(cid) is not None
            # P3 Assessment 保留
            fa2 = _F.FactAssessmentStore(edb)
            try:
                assert fa2.count_assessments() == 1
            finally:
                fa2.close()
            # 表齐备
            ptabs = {r[0] for r in s._pconn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            assert "candidate_links" in ptabs and "project_leads" in ptabs
            etabs = {r[0] for r in s._evidence._conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            assert "project_event_links" in etabs and "evidence_claims" in etabs
        finally:
            s.close()


# 12) 数据库重开后关系记录仍然正确
def test_reopen_consistent():
    td = tempfile.mkdtemp()
    try:
        s = P.ProjectEventLinkStore(os.path.join(td, "proj.db"),
                                    os.path.join(td, "evidence_claims.db"))
        ev = _E.EvidenceStore(s.evidence_db_path)
        cid = _ownership_claim(ev, "fixture", "d1", 1, "evt:bj-2026", "gerstein-tour")
        s.ensure_formal("gerstein-tour", "evt:bj-2026", cid, "t1")
        s.add_candidate("gerstein-tour", "北京", "无归属", event_ref=None)
        s.close()
        s2 = P.ProjectEventLinkStore(os.path.join(td, "proj.db"),
                                     os.path.join(td, "evidence_claims.db"))
        try:
            assert s2.count_formal() == 1
            assert s2.count_candidates() == 1
            assert s2.formal_links_for_event("evt:bj-2026")[0]["evidence_claim_id"] == cid
        finally:
            s2.close()
    finally:
        gc.collect()
        shutil.rmtree(td, ignore_errors=True)


# 13) P4 不创建 Event、不写 M4、不修改正式数据
def test_p4_no_event_no_m4_no_formal():
    with _dir() as td:
        s, pdb, edb, ev = _mkstore(td)
        try:
            cid = _ownership_claim(ev, "fixture", "d1", 1, "evt:bj-2026", "gerstein-tour")
            s.ensure_formal("gerstein-tour", "evt:bj-2026", cid, "t1")
            # 两库所有表都不含 Event 主链/M4 表
            for conn, name in [(s._pconn, "project"), (s._evidence._conn, "evidence")]:
                tabs = {r[0] for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}
                for banned in ("events", "crawl_runs", "m4_recommendations",
                               "run_meta", "recommendations"):
                    assert banned not in tabs, f"{name} DB must not carry {banned}"
            # 仍未写正式数据（此临时库本身就是隔离库；无任何正式指针概念）
            assert s.count_formal() == 1
        finally:
            s.close()
