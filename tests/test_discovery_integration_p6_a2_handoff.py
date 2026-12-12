"""P6-A A2 — CONCRETE_EVENT 接口交接验证（真实来源，含 fixture 与可选 real）。

目标：证明 P6 的 `routed_events` 中的具体场次与现有 Event Pipeline 的**输入兼容**。

关键诚实结论（先检查现有 Event Pipeline 真实入口后得出）：
  * 现有 Event Pipeline 入口 = 各来源 run 脚本（run_hkphil.py / run_tjyy8.py）：
    ``adapter discover -> 逐 session 构建 Event（frozen build_event）-> past-date
    gate -> audit NDJSON -> sqlite_store.rebuild``。
  * 它**不读** ``routed_events`` —— 它独立重跑同一来源的发现。
  因此 P6-A 的 ``routed_events`` 是**路由/协调登记**，不是该管线的直接输入。
  接口交接的证明 = **身份对应 + 输入兼容**：routed 的 ``event_ref`` 与该管线
  逐 session 构建所用的 ``(source, 具体场次身份)`` 一一对应，且同一真实场次可经
  该管线**不变地**用 frozen builder 构建成 Event（本测试仅内存构建，不写正式库）。

差异与最小适配说明（见下述 docstring）：若日后要让 Event Pipeline **直接消费**
路由结果，最小适配是给 run 脚本加一个可选的"场次清单"入口参数；但那会改动现有
来源脚本，本任务**不做**（授权书：不改变现有来源脚本运行流程）。
"""
import os
import sqlite3

from chordins_core.sources import hkphil as HK
from chordins_core.sources import registry as R
from chordins_core.pipeline import discovery_integration as D


def _eph_hkphil_discover(fixture_html):
    """现有 Event Pipeline 用到的真实入口：hkphil discover（离线 fixture 或 real）。"""
    if fixture_html is not None:
        return HK.parse_concert_list(fixture_html)
    return HK.discover()


def _route_hkphil(cards, store, run_id="A2-1", window="w1"):
    """把真实 hkphil 场次经 P6 Orchestrator 路由为 CONCRETE_EVENT。"""
    rec = D.ConcreteEventRecorder()
    intg = D.DiscoveryIntegrator(store, {D.CLASS_CONCRETE_EVENT: rec.route})
    inputs = []
    for card in cards:
        for sess in card.sessions:
            rr = R.map_hkphil_stop(card, sess)
            inputs.append(D.DiscoveryInput(
                rr.source, rr.source, rr.discovery_identity, rr.kind, rr.city,
                date_range=rr.date_range, source_url=rr.source_url, version=rr.version))
    s = intg.submit(inputs, run_id, window)
    return inputs, s


def test_routed_ref_maps_to_pipeline_session_input(tmp_path):
    """A2 身份对应：routed_events.event_ref 能 1:1 回溯到管线逐 session 输入。"""
    fix = os.path.join(os.path.dirname(__file__), "..", "chordins_core",
                       "fixtures", "hkphil", "concert_list_sc.html")
    html = open(fix, encoding="utf-8").read()
    cards = _eph_hkphil_discover(html)   # 现有管线入口
    store = D.DiscoveryIntegrationStore(os.path.join(str(tmp_path), "diso.db"))
    try:
        inputs, s = _route_hkphil(cards, store)
        assert s["by_class"][D.CLASS_CONCRETE_EVENT] >= 1
        refs = [r[0] for r in store._conn.execute("SELECT event_ref FROM routed_events")]
        # 所有 routed ref 都必须回溯到某个真实 (card.slug, session.date_iso)
        source_identities = {rr.discovery_identity for rr in inputs}
        # 管线构建身份 = f"{card.slug}#{session.date_iso}"
        pipeline_sessions = {
            (c.slug, s2.date_iso)
            for c in cards for s2 in c.sessions}
        assert refs, "routed_events must be non-empty"
        for ref in refs:
            assert ref in source_identities, f"routed ref lost: {ref}"
            slug, _, date_iso = ref.rpartition("#")
            assert (slug, date_iso) in pipeline_sessions, \
                f"routed ref not a pipeline session: {ref}"
    finally:
        store.close()


def test_routed_stop_builds_into_pipeline_event_in_memory(tmp_path):
    """A2 输入兼容：routed 具体场次可用管线同名 frozen builder 构建成 Event
    （仅内存，不写正式 Event DB / 不改 M4）。"""
    fix = os.path.join(os.path.dirname(__file__), "..", "chordins_core",
                       "fixtures", "hkphil", "concert_list_sc.html")
    html = open(fix, encoding="utf-8").read()
    cards = _eph_hkphil_discover(html)
    # (card, session) 索引，模拟管线逐 session 输入
    by_identity = {}
    for card in cards:
        for sess in card.sessions:
            by_identity[f"{card.slug}#{sess.date_iso}"] = (card, sess)
    store = D.DiscoveryIntegrationStore(os.path.join(str(tmp_path), "diso.db"))
    try:
        inputs, s = _route_hkphil(cards, store)
        refs = [r[0] for r in store._conn.execute("SELECT event_ref FROM routed_events")]
        built = 0
        for ref in refs[:20]:   # 抽样：每个 routed 场次都可用管线 builder 内存构建
            assert ref in by_identity, ref
            card, sess = by_identity[ref]
            event = HK.build_session_event(card, sess)   # 与 run_hkphil 同款 frozen 构建
            assert event is not None
            assert event.event_date          # 可解析出真实日期
            assert event.source_url          # 官方详情/列表 URL
            built += 1
        assert built == min(len(refs), 20)
        # 未写正式 Event 库：自有库仅 routed_events（无 event_json/event_id 字段）
        cols = {r[1] for r in store._conn.execute("PRAGMA table_info(routed_events)")}
        assert "event_json" not in cols and "event_id" not in cols
    finally:
        store.close()


def test_offline_vs_pipeline_identity_consistency(tmp_path):
    """A2 一致性：P6 路由身份 == 管线构建身份（同一真实来源，同一 discovery_identity）。"""
    fix = os.path.join(os.path.dirname(__file__), "..", "chordins_core",
                       "fixtures", "hkphil", "concert_list_sc.html")
    html = open(fix, encoding="utf-8").read()
    cards = _eph_hkphil_discover(html)
    store = D.DiscoveryIntegrationStore(os.path.join(str(tmp_path), "diso.db"))
    try:
        inputs, _ = _route_hkphil(cards, store)
        # 管线逐 session 身份（用现有 create_session_event 下方同一 raw）
        for card in cards:
            for sess in card.sessions:
                rec = R.map_hkphil_stop(card, sess)
                assert rec.discovery_identity == f"{card.slug}#{sess.date_iso}"
                assert (rec.source, rec.discovery_identity, rec.kind, rec.city) \
                    == (rec.source, rec.discovery_identity, "concrete_stop", "香港")
    finally:
        store.close()
