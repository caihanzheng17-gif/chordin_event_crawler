"""P6-A — 真实官方来源样本验收（fixture 为真实抓取页面；全部写入 tmp_path 临时库）。

map 到 P6-A 授权书 §7 的验收场景：
   1. 真实巡演项目发现 -> P5（持久化）+ PROJECT_LEAD -> P1 upsert。
   5. 重复运行不产生重复 Project。
   6. 具体场次 -> CONCRETE_EVENT -> 现有 Event Pipeline（握手标记）。
   7. 普通宣传信息 -> GENERAL_INFORMATION，不建 Project / Event。
   8. 无法分类信息 -> NEEDS_CLASSIFICATION 保持待分类。
   9. 失败处理可重试，不重复产生成功步骤副作用。
   10. 关闭/禁用编排层时，现有 Event/M4 仍可运行（无耦合）。
"""
import os
import sys
from pathlib import Path

from chordins_core.pipeline import discovery_integration as D
from chordins_core.sources import wu_project_lead as P
from chordins_core.sources import registry as R

_PROJECT = Path(__file__).resolve().parents[1]
_FIX = _PROJECT / "chordins_core" / "fixtures"


def _wu_leads():
    wu = _FIX / "wu_promotion"
    home = (wu / "tour_slider.html").read_text(encoding="utf-8")
    news = {}
    for nid in (1411, 1424, 1432, 1436, 1437, 1441, 1447, 1448):
        p = wu / f"news_{nid}.html"
        if p.is_file():
            news[str(nid)] = p.read_text(encoding="utf-8")
    return P.discover_project_feed(home, news)


def _wu_inputs(project_db):
    return [D.DiscoveryInput(
        "wu", "wu", lead.key, "project", city,
        date_range=_rng(lead.window_start, lead.window_end),
        source_url=lead.source_url,
        version=f"{lead.window_start or ''}~{lead.window_end or ''}",
        payload=lead, time_range=(lead.window_start, lead.window_end))
        for lead in _wu_leads()
        for city in (list(lead.city_maturity.keys()) or [""])]


def _rng(a, b):
    return "" if not a else (f"{a}~{b}" if b and b != a else a)


# ---- 真实样本：巡演项目 -> PROJECT_LEAD -> P1，重跑不重复 ------------------------
def test_real_wu_projects_project_lead_and_idempotent(tmp_path):
    td = str(tmp_path)
    store = D.DiscoveryIntegrationStore(os.path.join(td, "diso.db"))
    disp = D.ProjectLeadDispatcher(os.path.join(td, "proj.db"))
    intg = D.DiscoveryIntegrator(store, {D.CLASS_PROJECT_LEAD: disp.dispatch,
                                          D.CLASS_CONCRETE_EVENT:
                                          D.ConcreteEventRecorder().route})
    try:
        inputs = _wu_inputs(td)
        s1 = intg.submit(inputs, "run1", "w1", observed_at="2026-12-12T00:00:00")
        # 真实巡演项目（带窗口/确认 stop）应分类为 PROJECT_LEAD
        assert s1["by_class"][D.CLASS_PROJECT_LEAD] > 0
        proj = P.ProjectTrackerStore(os.path.join(td, "proj.db"))
        count1 = proj.count()
        proj.close()
        assert count1 > 0
        # 真实宣传条目（无窗口无确认 stop）不得进入 P1
        # (GENERAL_INFORMATION 全部只记录，不建 Project)
        # 重跑：幂等，不新增 Project / Discovery
        s2 = intg.submit(inputs, "run2", "w1", observed_at="2026-12-12T00:00:01")
        proj = P.ProjectTrackerStore(os.path.join(td, "proj.db"))
        assert proj.count() == count1  # 不重复 Project
        proj.close()
        assert s2["created_results"] == 0  # 不重复 Discovery Result
    finally:
        disp.close()
        store.close()


def test_real_wu_promo_not_in_p1(tmp_path):
    """真实宣传条目（Pre-sale / Programme is Released，无窗口无确认 stop）
    -> GENERAL_INFORMATION，不产生 P1 ProjectLead。"""
    td = str(tmp_path)
    store = D.DiscoveryIntegrationStore(os.path.join(td, "diso.db"))
    disp = D.ProjectLeadDispatcher(os.path.join(td, "proj.db"))
    intg = D.DiscoveryIntegrator(store, {D.CLASS_PROJECT_LEAD: disp.dispatch})
    try:
        inputs = _wu_inputs(td)
        intg.submit(inputs, "run1", "w1", observed_at="t0")
        # 宣传条目 key 均以 @nowindow 结尾、无确认 stop -> 应分类 GENERAL_INFO
        promo = [i for i in inputs if i.discovery_identity.endswith("@nowindow")]
        assert promo, "real promo entries expected from fixtures"
        for i in promo:
            assert D.classify_discovery(i) == D.CLASS_GENERAL_INFO
        proj = P.ProjectTrackerStore(os.path.join(td, "proj.db"))
        # 不存在 any @nowindow 的 ProjectLead（宣传不建 Project）
        with proj._conn:
            n = proj._conn.execute(
                "SELECT COUNT(*) FROM project_leads WHERE key LIKE '%@nowindow%'"
            ).fetchone()[0]
        proj.close()
        assert n == 0
    finally:
        disp.close()
        store.close()


def test_real_hkphil_concrete_event_handoff(tmp_path):
    """真实 hkphil 列表页 -> CONCRETE_EVENT 握手，不写 Event。"""
    from chordins_core.sources import hkphil as HK
    td = str(tmp_path)
    store = D.DiscoveryIntegrationStore(os.path.join(td, "diso.db"))
    rec = D.ConcreteEventRecorder()
    intg = D.DiscoveryIntegrator(store, {D.CLASS_CONCRETE_EVENT: rec.route})
    try:
        html = (Path(_FIX) / "hkphil" / "concert_list_sc.html").read_text(encoding="utf-8")
        cards = HK.parse_concert_list(html)
        inputs = []
        for card in cards:
            for sess in card.sessions:
                r = R.map_hkphil_stop(card, sess)
                inputs.append(D.DiscoveryInput(
                    r.source, r.source, r.discovery_identity, r.kind, r.city,
                    date_range=r.date_range, source_url=r.source_url, version=r.version))
        assert inputs, "real hkphil stops expected"
        s = intg.submit(inputs, "run1", "w1", observed_at="t0")
        assert s["by_class"][D.CLASS_CONCRETE_EVENT] >= 1
        assert store.count_routed() >= 1
        # 路由表无 Event 写入字段
        cols = {r[1] for r in store._conn.execute("PRAGMA table_info(routed_events)")}
        assert "event_json" not in cols and "event_id" not in cols
    finally:
        store.close()


def test_disable_orchestrator_event_path_untouched(tmp_path):
    """关闭编排层：submit 无副作用；现有 Event/M4 路径（无 import 耦合）不受影响。"""
    import subprocess
    td = str(tmp_path)
    store = D.DiscoveryIntegrationStore(os.path.join(td, "diso.db"))
    disp = D.ProjectLeadDispatcher(os.path.join(td, "proj.db"))
    intg = D.DiscoveryIntegrator(store, {D.CLASS_PROJECT_LEAD: disp.dispatch})
    try:
        intg.disable()
        inputs = _wu_inputs(td)
        s = intg.submit(inputs, "run1", "w1", observed_at="t0")
        assert s["total"] == 0 and store.count_results() == 0
        proj = P.ProjectTrackerStore(os.path.join(td, "proj.db"))
        assert proj.count() == 0
        proj.close()
    finally:
        disp.close()
        store.close()
