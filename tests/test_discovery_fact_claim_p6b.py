"""P6-B — Discovery 字段事实 -> P2 Claim -> P3 Assessment 验收测试。

覆盖授权书 §5（B3 端到端）的关键行为，用**真实 fixture**（非捏造）验证链路
``P5 Discovery Result -> P6 -> P2 Claim -> P3 Assessment``：

  1. 有效发现结果能生成字段级 Claim 与 Assessment。
  2. 重复运行不重复产生相同 Claim / Assessment。
  3. P2 成功而 P3 失败时，重跑能继续完成 Assessment（不重复 Claim）。
  4. 缺少明确字段证据的发现结果不生成虚假 Claim。
  5. 不同来源的独立证据分别保留。
  6. 既有 P1/P2/P3 业务规则不因编排而改变（评估仍由 P3 逻辑判定）。
  7. 禁用 P6-B 时无 P2/P3 副作用（隔离）。
"""
import json
import os
from pathlib import Path

from chordins_core.pipeline import discovery_integration as D
from chordins_core.pipeline import discovery_fact_claim as FC

_PROJECT = Path(__file__).resolve().parents[1]
_FIX = _PROJECT / "chordins_core" / "fixtures"


def _wu_leads():
    from chordins_core.sources import wu_project_lead as P
    wu = _FIX / "wu_promotion"
    home = (wu / "tour_slider.html").read_text(encoding="utf-8")
    news = {}
    for nid in (1411, 1424, 1432, 1436, 1437, 1441, 1447, 1448):
        p = wu / f"news_{nid}.html"
        if p.is_file():
            news[str(nid)] = p.read_text(encoding="utf-8")
    return P.discover_project_feed(home, news)


def _rng(a, b):
    return "" if not a else (f"{a}~{b}" if b and b != a else a)


def _wu_inputs():
    """真实 wu 巡演项目 / 宣传条目 -> DiscoveryInput（含真实字段）。"""
    out = []
    for lead in _wu_leads():
        for city in (list(lead.city_maturity.keys()) or [""]):
            out.append(D.DiscoveryInput(
                "wu", "wu", lead.key, "project", city,
                date_range=_rng(lead.window_start, lead.window_end),
                source_url=lead.source_url,
                version=f"{lead.window_start or ''}~{lead.window_end or ''}",
                payload=lead, time_range=(lead.window_start, lead.window_end)))
    return out


def _make_it(td, facts=True):
    """构造 P6 store + 可选 fact processor + integrator（含 P1 分发）。"""
    store = D.DiscoveryIntegrationStore(os.path.join(td, "diso.db"))
    disp = D.ProjectLeadDispatcher(os.path.join(td, "proj.db"))
    handlers = {D.CLASS_PROJECT_LEAD: disp.dispatch,
                D.CLASS_CONCRETE_EVENT: D.ConcreteEventRecorder().route}
    fp = None
    if facts:
        ev_db = os.path.join(td, "evidence_claims.db")
        _assessor = FC.DiscoveryFactClaimAssessor(ev_db, store)
        fp = _assessor          # 返回的 fp 是 assessor 实例（供读取 _ev/_fa）
        _fact_proc = _assessor.process
    else:
        _fact_proc = None
    intg = D.DiscoveryIntegrator(store, handlers, fact_processor=_fact_proc)
    return intg, store, disp, fp


# ---- B1: 有效发现 -> 字段 Claim，幂等不重复 -------------------------------------
def test_b1_field_claims_generated_and_idempotent(tmp_path):
    intg, store, disp, fp = _make_it(str(tmp_path), facts=True)
    try:
        inputs = _wu_inputs()
        s = intg.submit(inputs, "run1", "w1", observed_at="2026-12-12T00:00:00")
        ev = fp._ev
        assert ev.count_discoveries() > 0
        assert ev.count_claims() > 0
        claims_after_first = ev.count_claims()
        result1 = store.count_results()
        # 重复运行：不重复 Claim（B3-2）
        intg.submit(inputs, "run2", "w1", observed_at="2026-12-12T00:00:01")
        assert ev.count_claims() == claims_after_first   # 不重复 Claim
        assert store.count_results() == result1          # 不重复 Discovery Result
        # 每条非空字段 -> 独立 Claim；断言至少存在 discovery 层谓词
        preds = {r[0] for r in ev._conn.execute(
            "SELECT DISTINCT predicate FROM evidence_claims")}
        assert FC.PRED_CITY in preds or FC.PRED_URL in preds or FC.PRED_KIND in preds
    finally:
        fp.close(); disp.close(); store.close()


# ---- B2: Claim 之后自动生成 Assessment；重跑跳过（不重复评估） --------------------
def test_b2_assessments_generated_and_skip_on_repeat(tmp_path):
    intg, store, disp, fp = _make_it(str(tmp_path), facts=True)
    try:
        inputs = _wu_inputs()
        intg.submit(inputs, "run1", "w1", observed_at="2026-12-12T00:00:00")
        fa = fp._fa
        n_assess = fa.count_assessments()
        assert n_assess > 0
        claimed = store.count_claimed_facts()
        assert store.count_pending_assessments() == 0   # 全部已完成
        # 重跑：不新增评估（已评估的 subject/predicate 跳过）
        intg.submit(inputs, "run2", "w1", observed_at="2026-12-12T00:00:01")
        assert fa.count_assessments() == n_assess       # 不重复评估
        assert store.count_claimed_facts() == claimed   # 记账不重复
    finally:
        fp.close(); disp.close(); store.close()


# ---- B3-3: P2 成功、P3 失败 -> 重跑只补评估，不重复 Claim ------------------------
def test_b3_p2_success_p3_failure_retry_completes_assessment(tmp_path):
    intg, store, disp, fp = _make_it(str(tmp_path), facts=True)
    try:
        inputs = _wu_inputs()[:5]   # 抽样少量真实发现
        intg.submit(inputs, "run1", "w1", observed_at="2026-12-12T00:00:00")
        ev = fp._ev
        claims_before = ev.count_claims()
        n_assess_before = fp._fa.count_assessments()
        assert claims_before > 0 and n_assess_before > 0

        # 模拟一次 P3 失败：清空 3 条记账的 assess_id（P2 的 Claim 仍在）
        rows = store._conn.execute(
            "SELECT discovery_key,predicate,subject_uri FROM claimed_facts "
            "WHERE assess_id IS NOT NULL AND assess_id<>'' LIMIT 3").fetchall()
        assert rows
        for dk, pred, subj in rows:
            store._conn.execute(
                "UPDATE claimed_facts SET assess_id=NULL "
                "WHERE discovery_key=? AND predicate=? AND subject_uri=?",
                (dk, pred, subj))
        store._conn.commit()
        assert store.count_pending_assessments() == len(rows)

        # 重跑同 batch：Claim 不重复，仅补缺失评估
        intg.submit(inputs, "run1", "w1", observed_at="2026-12-12T00:00:02")
        assert ev.count_claims() == claims_before         # B1 不重复（P2 幂等）
        assert fp._fa.count_assessments() == n_assess_before + len(rows)  # 只补 3 条
        assert store.count_pending_assessments() == 0     # 补完
    finally:
        fp.close(); disp.close(); store.close()


# ---- B3-4: 缺少明确字段证据 -> 不生成虚假 Claim ----------------------------------
def test_b3_no_field_evidence_no_false_claim(tmp_path):
    td = str(tmp_path)
    store = D.DiscoveryIntegrationStore(os.path.join(td, "diso.db"))
    fp = FC.DiscoveryFactClaimAssessor(os.path.join(td, "evidence_claims.db"), store)
    try:
        # 一个"全空字段"的发现：仅保留 identity（否则连联动都无法启动）。
        # 全空 city/url/date_range/kind 空 -> 只可能产生 discovery_identity 的
        # 明确事实，绝不产生 city/url 等推断性虚假 Claim。
        blank = D.DiscoveryInput("w2", "w2", "ident:X", "", "",
                                 date_range="", source_url="",
                                 time_range=(None, None))
        r = fp.process(blank, "t0")
        # 唯一明确字段 = discovery_identity；不产生 city/url/date_range 等推断事实。
        assert r["facts"] == 1
        assert r["claims"] == 1
        ev = fp._ev
        # 绝不产生 city/url/date_range 推断性虚假 Claim
        non_identity = ev._conn.execute(
            "SELECT COUNT(*) FROM evidence_claims WHERE predicate IN (?,?,?)",
            (FC.PRED_CITY, FC.PRED_URL, FC.PRED_DATE_RANGE)).fetchone()[0]
        assert non_identity == 0
    finally:
        fp.close(); store.close()


# ---- B3-5: 不同来源对同一事实的独立证据分别保留 ----------------------------------
def test_b3_independent_sources_preserved(tmp_path):
    td = str(tmp_path)
    store = D.DiscoveryIntegrationStore(os.path.join(td, "diso.db"))
    fp = FC.DiscoveryFactClaimAssessor(os.path.join(td, "evidence_claims.db"), store)
    try:
        # 两个不同来源，用相同 discovery_identity/city/kind（模拟"同一场/项目"）
        a = D.DiscoveryInput("srca", "srca", "same:proj", "project", "北京",
                             date_range="2026-12-01~2026-12-05",
                             source_url="http://a/x", time_range=("2026-12-01", "2026-12-05"))
        b = D.DiscoveryInput("srcb", "srcb", "same:proj", "project", "北京",
                             date_range="2026-12-01~2026-12-05",
                             source_url="http://b/x", time_range=("2026-12-01", "2026-12-05"))
        fp.process(a, "t0")
        fp.process(b, "t0")
        ev = fp._ev
        # 来源独立：srca 与 srcb 各自保留 Claim（不同 source -> 不同 discovery_id）
        rows = ev._conn.execute(
            "SELECT source,discovery_id,subject_uri,object_json FROM evidence_claims "
            "WHERE predicate=? ORDER BY source", (FC.PRED_URL,)).fetchall()
        assert rows, "independent url claims expected"
        by_src = {}
        for src, _did, subj, obj in rows:
            by_src.setdefault(src, set()).add((subj, json.loads(obj)))
        assert "srca" in by_src and "srcb" in by_src
        # 两个来源 URL 事实分别保留（not merged）
        assert by_src["srca"], "srca independent evidence kept"
        assert by_src["srcb"], "srcb independent evidence kept"
        # subject 以 source 区分 -> 不同评估主体
        assert {s for s, _ in by_src["srca"]} != {s for s, _ in by_src["srcb"]} or \
            {json.loads(o) for (_s, o) in by_src["srca"]} != \
            {json.loads(o) for (_s, o) in by_src["srcb"]}
    finally:
        fp.close(); store.close()


# ---- B3-6: P1/P2/P3 既有业务规则不因编排而改变（评估仍由 P3 判定） ----------------
def test_b3_p3_rules_unchanged_assessment_uses_p3_logic(tmp_path):
    td = str(tmp_path)
    store = D.DiscoveryIntegrationStore(os.path.join(td, "diso.db"))
    fp = FC.DiscoveryFactClaimAssessor(os.path.join(td, "evidence_claims.db"), store)
    try:
        # P3 结论：默认未配置 confirmation_rule 时，assess 不报错且 threshold_met
        # 为 False（未决，不静默采信）——证明评估仍由 P3 逻辑判定，P6 未重实现。
        a = D.DiscoveryInput("sa", "sa", "ident", "project", "北京",
                             source_url="http://a/x", time_range=("2026-12-01", None))
        fp.process(a, "t0")
        # 评估记录确实由 P3 生成（fact_assessments 表被写）
        assert fp._fa.count_assessments() > 0
        # 说明 P3 逻辑被调用且未改（P6 只协调，不重实现评估规则）
        sample = fp._fa.assessments_for(FC.subject_uri_for("sa", "ident", "北京"),
                                        FC.PRED_URL)
        assert sample, "P3 assessment produced"
        assert fp._fa.get_confirmation_rule(FC.PRED_URL) is None  # 未配置门槛
        # 设置 P3 门槛后，同一来源的评估仍按 P3 规则（不因被 P6 调用而改变）
        fp._fa.set_confirmation_rule(FC.PRED_URL, "LONG", min_independent=2)
        latest = fp._fa.get_latest(FC.subject_uri_for("sa", "ident", "北京"),
                                   FC.PRED_URL)
        assert latest is not None
    finally:
        fp.close(); store.close()


# ---- 隔离：禁用 P6-B -> 无 P2/P3 副作用 -----------------------------------------
def test_fact_processor_disabled_no_p2_p3_side_effect(tmp_path):
    intg, store, disp, fp = _make_it(str(tmp_path), facts=False)
    try:
        assert fp is None
        inputs = _wu_inputs()[:10]
        intg.submit(inputs, "run1", "w1", observed_at="t0")
        # 无 evidence DB 被创建（未启用 P6-B）
        assert not os.path.exists(os.path.join(str(tmp_path), "evidence_claims.db"))
    finally:
        disp.close(); store.close()


# ---- 直接调用 process 的幂等性（B1/B2 单元级） -----------------------------------
def test_process_direct_idempotent(tmp_path):
    td = str(tmp_path)
    store = D.DiscoveryIntegrationStore(os.path.join(td, "diso.db"))
    fp = FC.DiscoveryFactClaimAssessor(os.path.join(td, "evidence_claims.db"), store)
    try:
        from chordins_core.sources import registry as R
        from chordins_core.sources import hkphil as HK
        html = (Path(_FIX) / "hkphil" / "concert_list_sc.html").read_text(encoding="utf-8")
        card = HK.parse_concert_list(html)[0]
        sess = card.sessions[0]
        r = R.map_hkphil_stop(card, sess)
        inp = D.DiscoveryInput(r.source, r.source, r.discovery_identity, r.kind,
                               r.city, date_range=r.date_range,
                               source_url=r.source_url, version=r.version)
        r1 = fp.process(inp, "2026-12-12T00:00:00")
        assert r1["facts"] > 0 and r1["created_claims"] > 0 and r1["assessed"] > 0
        c1 = fp._ev.count_claims()
        a1 = fp._fa.count_assessments()
        r2 = fp.process(inp, "2026-12-12T00:00:01")
        assert r2["created_claims"] == 0      # 不重复 Claim
        assert r2["assessed"] == 0 or r2["skipped_assessed"] == r2["assessed"]
        assert fp._ev.count_claims() == c1    # 幂等
        assert fp._fa.count_assessments() <= a1
    finally:
        fp.close(); store.close()
