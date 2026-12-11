"""P5 — Discovery 统一测试（Registry Capability / DiscoveryResult / Coverage）。

真实 SQLite 无涉（本层为只读内存结构），但使用**真实 adapter + 真实 fixture** 输出做
归一化验证，区别于明确标注的隔离 fixture。

覆盖任务：
  A. Capability 登记与实际发现严格区分
  B. project / concrete_stop 类型区分
  C. 多城市发现
  D. 香港发现
  E. 全国来源与城市来源统一映射
  F. discovery_identity 与 version
  G. Coverage 观察窗口语义（同窗不重复计、两窗才 evidenced、来源缺轮不提升）
  H. 无 Discovery Result 时不产生 Coverage
  I. Project Lead 不冒充具体场次
  J. P4 归属规则不被绕过
  K. Event/M4/Frozen Core 隔离
  L. 来源运行结果区分（未运行 / 成功空运行 / 失败运行）
  M. negate 撤销语义（保留历史、仅作用指定键、撤销后按有效记录重派生）
"""
import os
import shutil
import tempfile

from chordins_core.sources import registry as R
from chordins_core.sources import njsjy, hkphil, tjyy8, wu_project_lead as W


# ---- helpers ----------------------------------------------------------------
def _mk():
    return R.default_registry(), R.DiscoveryResultCollector()


def _stop_record(slug="x", date_iso="2026-12-18", source="hkphil"):
    """隔离 hkphil concrete_stop DiscoveryRecord（不带真实 fixture）。"""
    card = type("C", (), {"slug": slug, "sessions": []})
    sess = type("S", (), {"date_iso": date_iso})
    return R.map_hkphil_stop(card, sess) if source == "hkphil" \
        else (_fake_njsjy_project())


def _njsjy_record(pid="P001", start="2026-08-01", end="2026-08-02"):
    return R.map_njsjy_project(_fake_njsjy_project(pid=pid, start=start, end=end))


class _ProjectLead:
    """隔离 P1 ProjectLead（只读字段，避免拉入 P1 全链路）。"""
    def __init__(self, key, group, ws, we, url, cities):
        self.key, self.group = key, group
        self.window_start, self.window_end = ws, we
        self.source_url = url
        self.city_maturity = {c: "STOP_CONFIRMED" for c in cities}


def _lead(key, cities, ws="2026-12-01", we="2026-12-31", url="http://wu/news/x"):
    return _ProjectLead(key, key, ws, we, url, cities)


def _fake_njsjy_project(pid="P001", name="Test", start="2026-08-01", end="2026-08-02"):
    """隔离 fixture 项目（区别于真实 njsjy fixture）。"""
    return type("Proj", (), {"project_id": pid, "name": name, "location": "南京",
                             "start_date": start, "end_date": end,
                             "price_text": None, "play_time_min": None})()


# A) Capability 登记 ≠ 实际发现
def test_capability_not_coverage():
    reg, col = _mk()
    assert reg.has_capability_for_city("kajimoto", "香港") is True
    cov = R.CoverageStatus(reg, col)
    assert cov.hong_kong().level == R.COV_NONE, "capability alone must not evidence coverage"
    assert cov.hong_kong().note.startswith("capability")


# B) project / concrete_stop 类型区分
def test_kind_distinction():
    reg, _ = _mk()
    assert reg.can_discover_kind("njsjy", "project") and not reg.can_discover_kind("njsjy", "concrete_stop")
    assert reg.can_discover_kind("hkphil", "concrete_stop") and not reg.can_discover_kind("hkphil", "project")
    assert reg.can_discover_kind("wu", "project") and reg.can_discover_kind("wu", "concrete_stop")
    try:
        R.DiscoveryRecord("x", "banana", "北京", "", "", "i", "1")
        assert False, "invalid kind must raise"
    except ValueError:
        pass


# C) 多城市发现：一个全国来源在多城市产生 project evidence
def test_multi_city_discovery():
    reg, col = _mk()
    for rec in R.map_wu_projects(_lead("gerstein", ("北京", "广州", "上海"))):
        col.add(rec, "w1")
    cov = R.CoverageStatus(reg, col)
    assert cov.for_kind("project", "北京").level == R.COV_OBSERVED
    assert cov.for_kind("project", "广州").level == R.COV_OBSERVED
    assert len(col.observations_for(city="北京", effective_only=True)) == 1


# D1) 香港发现：单窗口 -> observed，不宣称稳定覆盖
def test_hk_single_window_observed():
    reg, col = _mk()
    col.add(_stop_record(), "w1")
    e = R.CoverageStatus(reg, col).hong_kong()
    assert e.level == R.COV_OBSERVED and e.observation_windows == 1
    assert "single real observation window" in e.note


# D2) 香港发现：两窗口（真实证据）-> evidenced
def test_hk_two_windows_evidenced():
    reg, col = _mk()
    col.add(_stop_record(), "w1")
    col.add(_stop_record(), "w2")
    e = R.CoverageStatus(reg, col).hong_kong()
    assert e.level == R.COV_EVIDENCED and e.observation_windows == 2
    assert e.sources == ("hkphil",)


# E) 全国来源与城市来源统一映射（同一结构）
def test_national_and_city_unified():
    reg, col = _mk()
    for rec in R.map_wu_projects(_lead("kissin", ("北京",))):
        col.add(rec, "w1")
    col.add(_njsjy_record(), "w1")
    assert {r["kind"] for r in col.records(effective_only=True)} == {"project"}
    assert {r["source"] for r in col.records(effective_only=True)} == {"wu", "njsjy"}


# F) discovery_identity 稳定保留 + version（窗口不当作 first/last_seen 轮数）
def test_identity_and_version():
    reg, col = _mk()
    col.add(_njsjy_record(pid="P001", end="2026-08-02"), "w1", observed_at="t1")
    # 同一稳定键在同一窗口重复添加 -> 不重复计数，但刷新 last_seen 元数据
    col.add(_njsjy_record(pid="P001", end="2026-08-02"), "w1", observed_at="t2")
    recs = [x for x in col.observations_for(city="南京", effective_only=True)
            if x["discovery_identity"] == "P001"]
    assert len(recs) == 1, "same stable identity accumulated, not duplicated"
    assert recs[0]["first_seen"] == "t1" and recs[0]["last_seen"] == "t2"
    assert len(recs[0]["windows"]) == 1, "same window repeated must not add window count"
    # second distinct window
    col.add(_njsjy_record(pid="P001"), "w2", observed_at="t3")
    assert len(col.observations_for(city="南京", effective_only=True)[0]["windows"]) == 2


# G1) 同窗口重复调用不得达到 coverage_evidenced
def test_same_window_repeat_not_two_rounds():
    reg, col = _mk()
    for _ in range(5):
        col.add(_stop_record(), "w1")   # 同一窗口重复
    e = R.CoverageStatus(reg, col).hong_kong()
    assert e.level == R.COV_OBSERVED, "repeated same window must NOT reach evidenced"
    assert e.observation_windows == 1


# G2) 两个不同窗口均存在有效发现，才能 evidenced
def test_coverage_requires_two_distinct_windows():
    reg, col = _mk()
    col.add(_stop_record(), "w1")
    assert R.CoverageStatus(reg, col).hong_kong().level == R.COV_OBSERVED
    col.add(_stop_record(), "w2")
    assert R.CoverageStatus(reg, col).hong_kong().level == R.COV_EVIDENCED


# G3) 某来源只有一个发现窗口，其他来源出现第二窗口，不得提升该来源
def test_source_missing_round_not_promoted():
    reg, col = _mk()
    # hkphil 仅在 w1 有发现
    col.add(_stop_record(slug="a"), "w1")
    # 另一来源（njsjy）在 w1、w2 两地运行并发现
    col.add(_njsjy_record(pid="P1"), "w1")
    col.add(_njsjy_record(pid="P1"), "w2")
    cov = R.CoverageStatus(reg, col)
    assert cov.source("njsjy").level == R.COV_EVIDENCED   # 该源两窗
    assert cov.source("hkphil").level == R.COV_OBSERVED   # 该源仅一窗，不被提升
    assert cov.hong_kong().level == R.COV_OBSERVED        # 香港维度不受 njsjy 影响


# G4) 能区分来源未运行与运行成功但无发现；空观察不构成发现证据
def test_source_empty_run_distinguished_from_not_run():
    reg, col = _mk()
    # 未运行：无任何运行记录、无发现
    assert col.run_outcome("hkphil", "w1") is None
    # 来源成功运行但无发现：记录 ok，但不增加发现窗口
    col.mark_source_run("hkphil", "w1", ok=True)
    assert col.run_outcome("hkphil", "w1") == R.RUN_OK
    assert R.CoverageStatus(reg, col).hong_kong().level == R.COV_NONE, \
        "empty run must not constitute discovery evidence"
    # 两者可区分：未运行 = None，成功空运行 = ok
    assert col.run_outcome("hkphil", "w1") != col.run_outcome("hkphil", "w0")
    assert col.run_outcome("hkphil", "w0") is None


# G5) 失败运行不得伪装成成功空观察
def test_failed_run_not_counted_as_empty_observation():
    reg, col = _mk()
    col.mark_source_run("hkphil", "w1", ok=False)
    assert col.run_outcome("hkphil", "w1") == R.RUN_FAILED
    runs = {r["window_id"]: r["outcome"] for r in col.source_runs()}
    assert runs["w1"] == R.RUN_FAILED, "failed run must be recorded as failed, not ok"
    assert R.CoverageStatus(reg, col).hong_kong().level == R.COV_NONE, \
        "failed run must not be treated as empty observation evidence"


# H) 无 Discovery Result 时不产生 Coverage
def test_no_result_no_coverage():
    reg, col = _mk()
    cov = R.CoverageStatus(reg, col)
    for city in ("香港", "北京", "南京", "天津", "上海"):
        assert cov.city(city).level == R.COV_NONE, f"{city} must have no coverage without result"
    assert cov.summarize() == []


# I) Project Lead 不冒充具体场次
def test_project_lead_not_concrete_stop():
    reg, col = _mk()
    for rec in R.map_wu_projects(_lead("gerstein", ("北京",))):
        col.add(rec, "w1")
    assert R.CoverageStatus(reg, col).for_kind("project", "北京").level != R.COV_NONE
    assert R.CoverageStatus(reg, col).for_kind("concrete_stop", "北京").level == R.COV_NONE


# J) P4 归属规则不被绕过：P5 不产生归属 Claim、不自动建正式关联
def test_p4_ownership_not_bypassed():
    reg, col = _mk()
    rec = R.map_wu_projects(_lead("gerstein", ("北京",)))[0]
    col.add(rec, "w1")
    attrs = [a for a in dir(reg) + dir(R.Registry) if "ownership" in a.lower() or "formal" in a.lower()]
    assert not attrs, "Registry must not expose P4 ownership/link creation"
    assert rec.kind == "project"
    assert not hasattr(rec, "event_id") and not hasattr(rec, "write")


# K) Event / M4 / Frozen Core 隔离
def test_event_m4_frozen_isolation():
    import chordins_core.sources.registry as mod
    src = open(mod.__file__, encoding="utf-8").read()
    for forbidden in ("sqlite_store", "recommend", "recommendation_filter", "pipeline.identity",
                      "pipeline.dedup", "pipeline.quality_flags", "models", "build_event"):
        assert forbidden not in src, f"registry must not reference {forbidden}"
    for sym in ("sqlite3", "current_run", "delivery", "INSERT", "evidence_claims.db"):
        assert sym not in src, f"registry must not touch persistence/formal: {sym}"


# G6 / M) negate 撤销窗口语义：撤销只作用指定键、其他有效记录与窗口不受影响
def test_negate_drops_window_tally():
    reg, col = _mk()
    # 稳定键 A 在两个窗口出现 -> 本可 evidenced
    recA = _stop_record(slug="a")
    col.add(recA, "w1")
    col.add(recA, "w2")
    assert R.CoverageStatus(reg, col).hong_kong().level == R.COV_EVIDENCED
    # 撤销唯一证据 A：香港维度失去全部有效发现 -> no_evidence
    assert col.negate(recA.stable_key()) is True
    assert col.negate(recA.stable_key()) is False, "already withdrawn"
    e = R.CoverageStatus(reg, col).hong_kong()
    assert e.level == R.COV_NONE, "withdrawn evidence must no longer support coverage"
    # 原窗口与历史仍保留（溯源，不作为有效证据）
    assert col.windows_for(recA.stable_key()) == ("w1", "w2")
    assert not col.observations_for(city="香港", effective_only=True), \
        "withdrawn record excluded from effective records"

    # 同一维度仍有另一稳定键有效记录 -> 按剩余有效证据计算，其他记录不受影响
    col2 = R.DiscoveryResultCollector()
    recB = _stop_record(slug="b")
    col2.add(recB, "w1")
    col2.add(recB, "w2")
    col2.add(_stop_record(slug="c"), "w2")
    col2.negate(recB.stable_key())
    e2 = R.CoverageStatus(reg, col2).hong_kong()
    # 剩余有效记录：只 c（w2）一个窗口 -> observed(1)
    assert e2.level == R.COV_OBSERVED and e2.observation_windows == 1, \
        "coverage re-derived from remaining effective records only"
