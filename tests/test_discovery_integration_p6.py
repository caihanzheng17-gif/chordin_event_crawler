"""P6-A — Discovery Integration Orchestrator 单元测试（fixture 可）。

覆盖：
  A. 业务分类（PROJECT_LEAD / CONCRETE_EVENT / GENERAL_INFORMATION /
     NEEDS_CLASSIFICATION）
  B. 持久化：自有 SQLite schema（不并入 P1/P2），稳定键幂等
  C. 幂等：重复提交不重复 Discovery Result / 不重复 Project / 不重复路由
  D. 处理状态机：尚未处理/处理中/已成功/待重试/不符合准入 + 失败原因
  E. 失败重试：不重放已成功步骤、不删除既有副作用
  F. CONCRETE_EVENT 只握手不写 Event
  G. 关闭编排器不影响 Event/M4（隔离）
  H. Frozen Core / Event 写入模块隔离（镜像 P5 测试）
"""
import os
import sqlite3
import tempfile

from chordins_core.pipeline import discovery_integration as D
from chordins_core.sources import wu_project_lead as P
from chordins_core.sources import registry as R


# ---- helpers ----------------------------------------------------------------

def _store(td):
    return D.DiscoveryIntegrationStore(os.path.join(td, "diso.db"))


def _project_input(td, key="wu:Ger@2026-09-16", group="Kirill Gerstein",
                   ws="2026-09-16", we="2026-09-27", confirmed=("北京",)):
    lead = P.ProjectLead(key, group, ws, we, "http://wu",
                         city_maturity={c: P.STAGE_STOP_CONFIRMED for c in confirmed})
    return D.DiscoveryInput("wu", "wu", key, "project", "北京",
                            source_url="http://wu", payload=lead,
                            time_range=(ws, we))


def _promo_input():
    # 真实 wu 宣传/节目单条目：无窗口、无确认 stop
    return D.DiscoveryInput("wu", "wu", "wu:Pre-sale@nowindow", "project", "",
                            source_url="http://wu", payload=None)


def _concrete_input():
    return D.DiscoveryInput("hkphil", "hkphil", "slug#2026-12-18",
                            "concrete_stop", "香港", source_url="http://hkphil")


# ---- A) 业务分类 --------------------------------------------------------------
def test_classify_project_lead():
    assert D.classify_discovery(_project_input("td")) == D.CLASS_PROJECT_LEAD


def test_classify_promo_general_information():
    assert D.classify_discovery(_promo_input()) == D.CLASS_GENERAL_INFO


def test_classify_concrete_event():
    assert D.classify_discovery(_concrete_input()) == D.CLASS_CONCRETE_EVENT


def test_classify_needs_classification():
    # 缺 discovery_identity -> 无法可靠判定
    inp = D.DiscoveryInput("wu", "wu", "", "project", "北京")
    assert D.classify_discovery(inp) == D.CLASS_NEEDS_CLASSIFICATION


def test_classify_needs_for_unknown_kind():
    inp = D.DiscoveryInput("src", "src", "id", "unknown_kind", "北京")
    assert D.classify_discovery(inp) == D.CLASS_NEEDS_CLASSIFICATION


# ---- B) 持久化 + 自有 schema ----------------------------------------------------
def test_persistence_own_schema(tmp_path):
    store = _store(str(tmp_path))
    try:
        tables = {r[0] for r in store._conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        for t in ("discovery_results", "discovery_windows",
                  "discovery_process", "runs", "routed_events"):
            assert t in tables
    finally:
        store.close()


def test_upsert_not_duplicate(tmp_path):
    store = _store(str(tmp_path))
    try:
        i1 = _concrete_input()
        assert store.upsert_result(i1, "t0") is True
        assert store.upsert_result(i1, "t1") is False  # same stable key -> no dup
        assert store.count_results() == 1
    finally:
        store.close()


# ---- C) 幂等 --------------------------------------------------------------------
def test_resubmit_same_run_no_dup_project(tmp_path):
    td = str(tmp_path)
    store = _store(td)
    disp = D.ProjectLeadDispatcher(os.path.join(td, "proj.db"))
    intg = D.DiscoveryIntegrator(
        store, {D.CLASS_PROJECT_LEAD: disp.dispatch,
                D.CLASS_CONCRETE_EVENT: D.ConcreteEventRecorder().route})
    try:
        inp = _project_input(td)
        s1 = intg.submit([inp], "run1", "w1", observed_at="2026-12-12T00:00:00")
        s2 = intg.submit([inp], "run1", "w1", observed_at="2026-12-12T00:00:01")
        assert s2["created_results"] == 0
        assert store.count_results() == 1
        proj = P.ProjectTrackerStore(os.path.join(td, "proj.db"))
        assert proj.count() == 1  # 不重复建 Project
        proj.close()
    finally:
        disp.close()
        store.close()


def test_concrete_routed_once(tmp_path):
    td = str(tmp_path)
    store = _store(td)
    rec = D.ConcreteEventRecorder()
    intg = D.DiscoveryIntegrator(store, {D.CLASS_CONCRETE_EVENT: rec.route})
    try:
        inp = _concrete_input()
        intg.submit([inp], "run1", "w1", observed_at="t0")
        intg.submit([inp], "run1", "w1", observed_at="t1")
        assert store.count_routed() == 1
    finally:
        store.close()


# ---- D) 状态机 -------------------------------------------------------------------
def test_state_machine_full(tmp_path):
    td = str(tmp_path)
    store = _store(td)
    try:
        assert store.list_process("runX") == []
        inp = _concrete_input()
        pk = store.begin(inp, "runX")
        store.set_class(pk, D.CLASS_CONCRETE_EVENT)
        st = store.status_for(inp.stable_key(), "runX")
        assert st["status"] == D.ST_PROCESSING
        store.succeed(pk, dispatched_at="t0")
        assert store.status_for(inp.stable_key(), "runX")["status"] == D.ST_SUCCEEDED
    finally:
        store.close()


def test_fail_rejected_with_reason(tmp_path):
    td = str(tmp_path)
    store = _store(td)
    try:
        inp = _project_input(td)
        pk = store.begin(inp, "runR")
        store.fail(pk, "no project payload", retryable=True)
        st = store.status_for(inp.stable_key(), "runR")
        assert st["status"] == D.ST_RETRYABLE
        assert st["failure_reason"] == "no project payload"
        store.fail(pk, "max attempts", retryable=False)
        assert store.status_for(inp.stable_key(), "runR")["status"] == D.ST_REJECTED
    finally:
        store.close()


# ---- E) 失败重试：不重放已成功步骤、不删除既有副作用 ------------------------------
def test_retry_no_dup_side_effect(tmp_path):
    td = str(tmp_path)
    pdb = os.path.join(td, "proj.db")
    store = _store(td)
    calls = {"n": 0}

    def handler(inp, observed_at):
        calls["n"] += 1
        if inp.discovery_identity == "FLAG" and calls["n"] == 1:
            raise RuntimeError("transient")
        proj = P.ProjectTrackerStore(pdb)
        proj.upsert(inp.payload, observed_at)
        proj.close()
        return inp.payload.key

    intg = D.DiscoveryIntegrator(store, {D.CLASS_PROJECT_LEAD: handler})
    try:
        inp = D.DiscoveryInput("wu", "wu", "FLAG", "project", "北京",
                               source_url="http://wu", payload=_project_input(td).payload,
                               time_range=("2026-09-16", "2026-09-27"))
        intg.submit([inp], "run1", "w1", observed_at="2026-12-12T00:00:00")
        st = store.status_for(inp.stable_key(), "run1")
        assert st["status"] == D.ST_RETRYABLE
        res = intg.retry("run1", observed_at="2026-12-12T00:00:05")
        assert res["succeeded"] == 1
        assert store.status_for(inp.stable_key(), "run1")["status"] == D.ST_SUCCEEDED
        proj = P.ProjectTrackerStore(pdb)
        assert proj.count() == 1  # 重试不重复副作用
        proj.close()
    finally:
        store.close()


def test_success_row_not_redone_on_retry(tmp_path):
    td = str(tmp_path)
    pdb = os.path.join(td, "proj.db")
    store = _store(td)
    calls = {"n": 0}

    def handler(inp, observed_at):
        calls["n"] += 1
        proj = P.ProjectTrackerStore(pdb)
        proj.upsert(inp.payload, observed_at)
        proj.close()
        return inp.payload.key

    intg = D.DiscoveryIntegrator(store, {D.CLASS_PROJECT_LEAD: handler})
    try:
        inp = _project_input(td)
        intg.submit([inp], "run1", "w1", observed_at="t0")
        # 已成功行在 retry 中不被重放
        res = intg.retry("run1", observed_at="t1")
        assert res["skipped_success"] == 0
        assert res["retried"] == 0
        assert calls["n"] == 1  # 未再次 dispatch
    finally:
        store.close()


# ---- F) CONCRETE_EVENT 只握手不写 Event ------------------------------------------
def test_concrete_record_only_no_event(tmp_path):
    td = str(tmp_path)
    store = _store(td)
    rec = D.ConcreteEventRecorder()
    intg = D.DiscoveryIntegrator(store, {D.CLASS_CONCRETE_EVENT: rec.route})
    try:
        inp = _concrete_input()
        intg.submit([inp], "run1", "w1", observed_at="t0")
        assert store.count_routed() == 1
        # 无任何 Event 表 / 事件写入（自有库路由表仅握手）
        cols = {r[1] for r in store._conn.execute("PRAGMA table_info(routed_events)")}
        assert "event_id" not in cols
        assert "event_json" not in cols
    finally:
        store.close()


# ---- G) 关闭编排器：不产生副作用，Event/M4 不受影响 --------------------------------
def test_disable_no_side_effect(tmp_path):
    td = str(tmp_path)
    store = _store(td)
    disp = D.ProjectLeadDispatcher(os.path.join(td, "proj.db"))
    intg = D.DiscoveryIntegrator(store, {D.CLASS_PROJECT_LEAD: disp.dispatch})
    try:
        intg.disable()
        inp = _project_input(td)
        s = intg.submit([inp], "run1", "w1", observed_at="t0")
        assert s["total"] == 0 and s["by_status"] == {}
        assert store.count_results() == 0  # 无副作用
        proj = P.ProjectTrackerStore(os.path.join(td, "proj.db"))
        assert proj.count() == 0
        proj.close()
    finally:
        disp.close()
        store.close()


# ---- H) Frozen Core / Event 写入模块隔离（镜像 P5 测试） ---------------------------
def test_frozen_core_isolation():
    src = open(D.__file__, encoding="utf-8").read()
    # 不允许出现在**顶层 import** 的 Event 写入 / 推荐 / 冻结核心模块
    import re
    # 仅顶层（列 0）import 属于模块级耦合面；方法内 import 不构成模块 import 面
    imports = re.findall(r"^(?:import|from)\s+([\w.]+)", src, re.M)
    for mod in imports:
        for forbidden in ("sqlite_store", "recommend", "recommendation_filter",
                          "pipeline.identity", "pipeline.dedup",
                          "pipeline.quality_flags", "models", "build_event",
                          "audit_log", "fact_assessment", "project_event_link",
                          "evidence_claim"):
            assert forbidden not in mod, f"integration must not import {mod}"
    # 顶层 import 仅允许：registry（P5，只读复用）+ 标准库
    allowed = {"json", "os", "sqlite3", "typing", "__future__",
               "chordins_core.sources.registry", "chordins_core.sources"}
    for mod in imports:
        assert mod in allowed, f"unexpected import: {mod}"
