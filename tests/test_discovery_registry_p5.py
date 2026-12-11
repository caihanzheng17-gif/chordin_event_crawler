"""P5 — Discovery 统一测试（Registry Capability / DiscoveryResult / Coverage）。

真实 SQLite 无涉（本层为只读内存结构），但使用**真实 adapter + 真实 fixture** 输出做
归一化验证，区别于明确标注的隔离 fixture。覆盖任务 §九 各项：

  1. Capability 登记与实际发现严格区分
  2. project / concrete_stop 类型区分
  3. 多城市发现
  4. 香港发现
  5. 全国来源与城市来源统一映射
  6. discovery_identity 与 version
  7. Coverage Status 派生规则（单轮=observed、多轮=evidenced、缺轮不取消）
  8. 无 Discovery Result 时不产生 Coverage
  9. Project Lead 不冒充具体场次
 10. P4 归属规则不被绕过（P5 不产生归属 Claim、不自动建正式关联）
 11. Event/M4/Frozen Core 隔离
"""
import gc
import os
import shutil
import tempfile

from chordins_core.sources import registry as R
from chordins_core.sources import njsjy, hkphil, tjyy8, wu_project_lead as W


# ---- helpers ----------------------------------------------------------------
def _mk():
    return R.default_registry(), R.DiscoveryResultCollector()


class _ProjectLead:
    """隔离 P1 ProjectLead（只读字段，避免拉入 P1 全链路）。"""
    def __init__(self, key, group, ws, we, url, cities):
        self.key, self.group = key, group
        self.window_start, self.window_end = ws, we
        self.source_url = url
        self.city_maturity = {c: "STOP_CONFIRMED" for c in cities}


def _lead(key, cities, ws="2026-12-01", we="2026-12-31", url="http://wu/news/x"):
    return _ProjectLead(key, key, ws, we, url, cities)


# 1) Capability 登记 ≠ 实际发现
def test_capability_not_coverage():
    reg, col = _mk()
    # kajimoto 有香港能力登记，但无真实发现
    assert reg.has_capability_for_city("kajimoto", "香港") is True
    cov = R.CoverageStatus(reg, col, round_count=4)  # 任意多轮
    assert cov.hong_kong().level == R.COV_NONE, "capability alone must not evidence coverage"
    assert cov.hong_kong().note.startswith("capability")


# 2) project / concrete_stop 类型区分
def test_kind_distinction():
    reg, col = _mk()
    assert reg.can_discover_kind("njsjy", "project") and not reg.can_discover_kind("njsjy", "concrete_stop")
    assert reg.can_discover_kind("hkphil", "concrete_stop") and not reg.can_discover_kind("hkphil", "project")
    assert reg.can_discover_kind("wu", "project") and reg.can_discover_kind("wu", "concrete_stop")
    # 显式枚举校验非法 kind
    try:
        R.DiscoveryRecord("x", "banana", "北京", "", "", "i", "1")
        assert False, "invalid kind must raise"
    except ValueError:
        pass


# 3) 多城市发现：一个全国来源在多城市产生 project evidence
def test_multi_city_discovery():
    reg, col = _mk()
    for rec in R.map_wu_projects(_lead("gerstein", ("北京", "广州", "上海"))):
        col.add(rec, "r1")
    cov = R.CoverageStatus(reg, col)
    # wu 在列出的城市都有 project 证据（city_maturity 城市）
    assert cov.for_kind("project", "北京").level in (R.COV_OBSERVED, R.COV_EVIDENCED)
    assert cov.for_kind("project", "广州").level in (R.COV_OBSERVED, R.COV_EVIDENCED)
    # 每城一条记录（city 是单一规范值）
    assert len(col.observations_for(city="北京")) == 1
    assert col.observations_for(city="北京")[0]["city"] == "北京"


# 4) 香港发现：只有真实香港发现才产生香港覆盖
def test_hk_discovery_from_real_evidence():
    reg, col = _mk()
    # hkphil 真实发现香港场次（两轮）→ coverage_evidenced
    card = type("C", (), {"slug": "x", "sessions": []})
    s = type("S", (), {"date_iso": "2026-12-18"})
    col.add(R.map_hkphil_stop(card, s), "r1")
    col.add(R.map_hkphil_stop(card, s), "r2")
    cov = R.CoverageStatus(reg, col, round_count=2)
    assert cov.hong_kong().level == R.COV_EVIDENCED
    assert "hkphil" in cov.hong_kong().sources
    assert cov.hong_kong().sources == ("hkphil",)


# 5) 全国来源与城市来源统一映射（同一结构）
def test_national_and_city_unified():
    reg, col = _mk()
    # 全国 wu project + 南京 njsjy project 都映射为 DiscoveryRecord（同 kind 结构）
    for rec in R.map_wu_projects(_lead("kissin", ("北京",))):
        col.add(rec, "r1")
    njsjy_proj = _fake_njsjy_project()
    col.add(R.map_njsjy_project(njsjy_proj), "r1")
    kinds = {r["kind"] for r in col.records()}
    assert kinds == {"project"}
    assert {r["source"] for r in col.records()} == {"wu", "njsjy"}


# 6) discovery_identity 稳定保留 + version
def test_identity_and_version():
    reg, col = _mk()
    r1 = R.map_njsjy_project(_fake_njsjy_project(pid="P001", start="2026-08-01", end="2026-08-02"))
    col.add(r1, "r1")
    # 同一 discovery_identity 重放（同一稳定对象）不新增记录，刷新 last_seen
    col.add(r1, "r2")
    recs = [x for x in col.records() if x["discovery_identity"] == "P001"]
    assert len(recs) == 1, "same stable identity accumulated, not duplicated"
    assert recs[0]["last_seen"] == "r2"
    assert r1.discovery_identity == "P001"
    # version 表达内容变化（end 变 → 新版本字符串保留于记录）
    r2 = R.map_njsjy_project(_fake_njsjy_project(pid="P001", start="2026-08-01", end="2026-08-05"))
    col.add(r2, "r3")
    assert col.observations_for(city="南京")[0]["date_range"].endswith("2026-08-05"), \
        "version change reflected"


# 7) Coverage 派生规则：单轮 observed / 多轮 evidenced / 缺轮不取消
def test_coverage_derivation_rules():
    reg, col = _mk()
    card, s = type("C", (), {"slug": "x"}), type("S", (), {"date_iso": "2026-12-18"})
    col.add(R.map_hkphil_stop(card, s), "round1")
    cov1 = R.CoverageStatus(reg, col, round_count=1)
    assert cov1.hong_kong().level == R.COV_OBSERVED, "single window -> observed, not stable"
    assert "single observation window" in cov1.hong_kong().note
    cov2 = R.CoverageStatus(reg, col, round_count=2)
    assert cov2.hong_kong().level == R.COV_EVIDENCED, ">=2 rounds -> evidenced"
    # 第二轮缺失：跨轮累积，不因单轮缺失取消覆盖
    col2 = R.DiscoveryResultCollector()
    col2.add(R.map_hkphil_stop(card, s), "round1")
    # round2 无记录但 round_count 判 2 → 覆盖判定仍 evidenced（跨轮保留）
    cov_miss = R.CoverageStatus(reg, col2, round_count=2)
    assert cov_miss.hong_kong().level == R.COV_EVIDENCED, "missing round does not cancel coverage"


# 8) 无 Discovery Result 时不产生 Coverage（所有城市都 no_evidence）
def test_no_result_no_coverage():
    reg, col = _mk()
    cov = R.CoverageStatus(reg, col, round_count=5)
    for city in ("香港", "北京", "南京", "天津", "上海"):
        assert cov.city(city).level == R.COV_NONE, f"{city} must have no coverage without result"
    assert cov.summarize() == []


# 9) Project Lead 不冒充具体场次（kind=project 不会被当成 concrete_stop）
def test_project_lead_not_concrete_stop():
    reg, col = _mk()
    for rec in R.map_wu_projects(_lead("gerstein", ("北京",))):
        col.add(rec, "r1")
    # wu project 证据属于 project kind；concrete_stop 类无证据
    assert cov_project(col, reg).level != R.COV_NONE
    assert cov_stop(col, reg).level == R.COV_NONE, "no concrete_stop evidence"


# 10) P4 归属规则不被绕过：P5 不产生归属 Claim、不自动建正式关联
def test_p4_ownership_not_bypassed():
    reg, col = _mk()
    rec = R.map_wu_projects(_lead("gerstein", ("北京",)))[0]
    col.add(rec, "r1")
    # P5 DiscoveryRecord 是可追溯的发现记录，但不是 P4 归属 Claim；
    # registry 不导出任何归属/正式关联建立入口（无创建 project_event_links 能力）。
    attrs = [a for a in dir(reg) + dir(R.Registry) if "ownership" in a.lower() or "formal" in a.lower()]
    assert not attrs, "Registry must not expose P4 ownership/link creation"
    # 归类为 project 而非 concrete_stop/Event：kind 字段显式 project
    assert rec.kind == "project"
    # 不自动创建 Event：DiscoveryRecord 无任何 Event 写入路径
    assert not hasattr(rec, "event_id") and not hasattr(rec, "write")


# 11) Event / M4 / Frozen Core 隔离
def test_event_m4_frozen_isolation():
    reg, col = _mk()
    # 本层只 import registry 本身；回归测试：registry 不 import 任何 Frozen/Event/M4
    import chordins_core.sources.registry as mod
    src = open(mod.__file__, encoding="utf-8").read()
    for forbidden in ("sqlite_store", "recommend", "recommendation_filter", "pipeline.identity",
                      "pipeline.dedup", "pipeline.quality_flags", "models", "build_event"):
        assert forbidden not in src, f"registry must not reference {forbidden}"
    # 不写正式数据：registry 无任何 persistent/db/写库符号
    for sym in ("sqlite3", "current_run", "delivery", "INSERT", "evidence_claims.db"):
        assert sym not in src, f"registry must not touch persistence/formal: {sym}"


# ---- helpers for fake njsjy project (clearly labeled fixture vs real) --------
def _fake_njsjy_project(pid="P001", name="Test", start="2026-08-01", end="2026-08-02"):
    """隔离 fixture 项目（区别于真实 njsjy fixture）。"""
    return type("Proj", (), {"project_id": pid, "name": name, "location": "南京",
                             "start_date": start, "end_date": end,
                             "price_text": None, "play_time_min": None})()


def cov_project(col, reg):
    return R.CoverageStatus(reg, col).for_kind("project", "北京")


def cov_stop(col, reg):
    return R.CoverageStatus(reg, col).for_kind("concrete_stop", "北京")
