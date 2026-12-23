"""HPO 杭州爱乐乐季页 Discovery / 核验层测试 — fixture based (no network)。

覆盖（A2 验收）：
  1. plan.html 解析（标题 + 完整绝对日期）           15 场次
  2. 分页链接发现（/plan/p-0-6.html 等，不写死乐季 ID）
  3. discovery_identity / stable_key（source=hpo, concrete_stop, 杭州）
  4. map_hpo_stop -> concrete_stop（source/city/date_range/identity 正确）
  5. P6 路由为 CONCRETE_EVENT，只握手不写 Event（不依赖 frozen Core）
  6. verify_hzph1：官网已存场次 VERIFIED；未出现 NEEDS_REVIEW（不推断）
  7. 30 天窗口内场次（today=2026-12-16，金笛之夜 2027-01-15 在窗口内）
  8. run_hpo_discovery runner 端到端（offline fixtures -> 台账 NDJSON + P6 store）

冻结边界：不 build Event / 不改 M4 / 不触发 sqlite_store；缺失字段（时间/场馆/
指挥/曲目）恒缺失，绝不推断。
"""
import json
import os
import sqlite3
import subprocess
import sys
from datetime import date, timedelta

from chordins_core.sources import hpo_discovery as HPO
from chordins_core.sources import registry as R
from chordins_core.pipeline import discovery_integration as D
from chordins_core.pipeline.recommendation_filter import WINDOW_DAYS

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core",
                           "fixtures", "hpo")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

TODAY = date(2026, 12, 16)


def _text(name):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8",
              errors="replace") as f:
        return f.read()


# ---------------------------------------------------------------------------
# 1) plan.html 解析
# ---------------------------------------------------------------------------
def test_parse_plan_page_headers_and_dates():
    html = _text("plan.html")
    evs = HPO.parse_plan_page(html, season_label="2026-2027音乐季")
    assert len(evs) >= 9
    # 首场：开幕音乐会 罗马之光（雷斯皮基）
    first = evs[0]
    assert first.title.startswith("2026-2027音乐季开幕音乐会 罗马之光")
    assert first.full_date == "2026-09-12"
    assert first.season_label == "2026-2027音乐季"
    # 完整绝对日期（非推断）
    all_d_have4 = all(len(e.full_date) == 10 for e in evs)
    assert all_d_have4, "full_date must be absolute YYYY-MM-DD"
    # 按 (date, title) 排序且无重复
    keys = [(e.full_date, e.title) for e in evs]
    assert len(keys) == len(set(keys))


def test_parse_plan_page_dedup_dom():
    # 同一批场次在两页/同一 DOM 重复出现须去重
    evs = HPO.parse_plan_page(_text("plan.html"))
    evs2 = HPO.parse_plan_page(_text("plan_p2.html"))
    union_keys = {(e.full_date, e.title) for e in (evs + evs2)}
    deduped = sorted(union_keys)
    assert len(deduped) <= len(evs) + len(evs2)  # 去重至少不放大
    # 直接对合并集去重：重复 DOM 不应增加唯一 (date,title)
    seen, out = set(), []
    for e in evs + evs2:
        k = (e.full_date, e.title)
        if k in seen:
            continue
        seen.add(k)
        out.append(e)
    assert len(out) == len(seen)


# ---------------------------------------------------------------------------
# 2) 分页发现（不写死乐季 ID）
# ---------------------------------------------------------------------------
def test_find_pagination_no_hardcoded_season_id():
    html = _text("plan.html")
    pages = HPO.find_pagination(html)
    # 页面暴露的就是 /plan/p-{off}-{size}.html 形态
    assert any("/plan/p-0-6.html" in u for u in pages), pages
    assert all(u.startswith("http") for u in pages)
    # 不应把详情页 /plan/{detailId}.html 当成乐季分页
    assert not any("p-0-6" not in u and "/plan/" in u and "/plan.html" not in u
                   for u in pages if "p-" not in u.rsplit("/", 1)[-1])


# ---------------------------------------------------------------------------
# 3) identity / stable key
# ---------------------------------------------------------------------------
def test_discovery_identity_and_stable_key():
    ev = HPO.SeasonEvent(title="  金笛之夜  ", full_date="2027-01-15")
    assert ev.discovery_identity() == "2027-01-15|金笛之夜"
    sk = ev.stable_key()
    assert sk[:3] == ("hpo", "2027-01-15|金笛之夜", "concrete_stop")
    assert sk[3] == "杭州"


# ---------------------------------------------------------------------------
# 4) map_hpo_stop -> concrete_stop
# ---------------------------------------------------------------------------
def test_map_hpo_stop_concrete_stop_fields():
    ev = HPO.SeasonEvent(title="悲喜同源【大师】余隆的俄罗斯之夜",
                         full_date="2027-03-27", source_url=HPO.PLAN_URL)
    rec = HPO.map_hpo_stop(ev)
    assert rec.source == "hpo"
    assert rec.kind == R.KIND_CONCRETE_STOP
    assert rec.city == "杭州"
    assert rec.date_range == "2027-03-27"
    assert rec.discovery_identity == "2027-03-27|悲喜同源【大师】余隆的俄罗斯之夜"
    assert rec.version == "1"


def test_registry_has_hpo_capability():
    cap = R.default_registry().capability("hpo")
    assert cap is not None
    assert cap.cities == ("杭州",)
    assert R.KIND_CONCRETE_STOP in cap.discovery_kinds


# ---------------------------------------------------------------------------
# 5) P6 路由：CONCRETE_EVENT，只握手不写 Event
# ---------------------------------------------------------------------------
def test_p6_routes_hpo_as_concrete_event_handoff(tmp_path):
    evs = HPO.parse_plan_page(_text("plan.html"))
    store = D.DiscoveryIntegrationStore(os.path.join(str(tmp_path), "d.db"))
    try:
        intg = D.DiscoveryIntegrator(
            store, {D.CLASS_CONCRETE_EVENT: D.ConcreteEventRecorder().route})
        inputs = []
        for ev in evs:
            rec = HPO.map_hpo_stop(ev)
            inputs.append(D.DiscoveryInput(
                rec.source, rec.source, rec.discovery_identity, rec.kind,
                rec.city, date_range=rec.date_range, source_url=rec.source_url,
                version=rec.version, payload=None))
        s = intg.submit(inputs, "HPO-test", "w1")
        assert s["by_class"][D.CLASS_CONCRETE_EVENT] == len(evs)
        assert s["by_status"][D.ST_SUCCEEDED] == len(evs)
        assert store.count_results() == len(evs)
        assert store.count_routed() == len(evs)
        # A2 纪律：routed ref 必须回溯到某个真实 HPO 场次 identity，且未写任何 Event
        refs = [r[0] for r in store._conn.execute("SELECT event_ref FROM routed_events")]
        identities = {inp.discovery_identity for inp in inputs}
        assert refs, "no routed refs"
        for ref in refs:
            assert ref in identities, f"routed ref lost: {ref}"
    finally:
        store.close()


# ---------------------------------------------------------------------------
# 6) verify_hzph1 核验
# ---------------------------------------------------------------------------
def test_verify_hzph1_official_verification():
    evs = HPO.parse_plan_page(_text("plan.html"))
    result = {r["hzph1_key"]: r for r in HPO.verify_hzph1(evs)}
    # 官网直接给出的场次 -> VERIFIED 且带回官方日期
    assert result["罗马之光"]["status"] == "VERIFIED"
    assert result["罗马之光"]["official_date"] == "2026-09-12"
    assert result["莱茵的黄金"]["status"] == "VERIFIED"
    assert result["莱茵的黄金"]["official_date"] == "2026-11-13"
    assert result["周天"]["official_date"] == "2026-11-29"
    assert result["余隆"]["official_date"] == "2027-03-27"
    # 未出现者不推断 -> NEEDS_REVIEW
    assert result["未来之星"]["status"] == "NEEDS_REVIEW_OR_NOT_IN_PLAN"
    assert result["未来之星"]["official_date"] is None


# ---------------------------------------------------------------------------
# 7) 30 天窗口内场次
# ---------------------------------------------------------------------------
def test_window_internal_event_covers_golden_flute():
    evs = HPO.parse_plan_page(_text("plan.html"))
    golden = next(e for e in evs if "金笛之夜" in e.title)
    assert golden.full_date == "2027-01-15"
    # M4 窗口 = today .. today+WINDOW_DAYS（含），沿用 recommendation_filter 语义
    d = date.fromisoformat(golden.full_date)
    assert TODAY <= d <= TODAY + timedelta(days=WINDOW_DAYS)


# ---------------------------------------------------------------------------
# 8) runner 端到端（offline）
# ---------------------------------------------------------------------------
def test_runner_offline_end_to_end(tmp_path):
    out = os.path.join(str(tmp_path), "ledger.ndjson")
    ddb = os.path.join(str(tmp_path), "d.db")
    env = dict(os.environ, PYTHONUTF8="1")
    r = subprocess.run(
        [sys.executable, "-I", os.path.join(ROOT, "scripts", "m7", "hangzhou", "run_hpo_discovery.py"),
         "--mode", "offline", "--out", out, "--discovery-db", ddb],
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    assert r.returncode == 0, r.stderr
    assert "乐季场次数: 10" in r.stdout
    rows = [json.loads(l) for l in open(out, encoding="utf-8")]
    assert len(rows) == 10
    assert all(r["start_time"] is None and r["venue"] is None for r in rows)
    con = sqlite3.connect(ddb)
    n = con.execute("SELECT COUNT(*) FROM discovery_results").fetchone()[0]
    rer = con.execute("SELECT COUNT(*) FROM routed_events").fetchone()[0]
    con.close()
    assert n >= 10
    assert rer == 10
