"""HPO 海报核验字段接入测试（2026-12-19，隔离；不读海报图、不触正式库）。

覆盖：
  * A) P2 / P3 接入：93/96/97 六字段 -> 6 P2 Claims + P3 Assessments；92/95 的
    UNKNOWN 字段**不产生**任何 Claim/Assessment（不把 UNKNOWN 转成已确认事实）。
  * B) 幂等：重复写入 -> P2 Claim 零新增、零误关；P3 追加式评估不破坏既有记录。
  * C) Event 构建注入：93/96/97 携带 start_time=19:30 + venue=杭州大剧院·音乐厅 ->
    VERIFIED + CLASSICAL + is_recommendable；92/95 保持 None -> NEEDS_CHECK 非推荐。
  * D) M4 窗口判定：today=2026-12-19 -> 金笛之夜(01-15) INCLUDED；宁峰 I/II(01-23/24)
    VERIFIED+recommendable 但在 30 天窗外 -> OUTSIDE_WINDOW；92/95 不公设。

边界：只改 `scripts/m7/hangzhou/hpo_poster_claim.py` 的输入 JSON 与隔离临时 DB；不改 Frozen
Core / 正式 evidence_claims.db / M4 current_run。未触发真实网络。
"""
import json
import os
import sqlite3
import subprocess
import sys
from datetime import date

import pytest

from chordins_core.pipeline import evidence_claim
from chordins_core.pipeline import fact_assessment
from chordins_core.pipeline import recommend
from chordins_core.pipeline.recommendation_filter import classify
from chordins_core.sources import hpo_discovery as HPO
from chordins_core.models.event import DataStatus

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
FIXTURE_DIR = os.path.join(ROOT, "chordins_core", "fixtures", "hpo")

NOW = "2026-12-19T12:00:00"


def _ver_json(tmp_path) -> str:
    """写一份与正式核验 JSON 等价的临时 JSON（5 场，93/96/97 CONFIRMED，92/95 UNKNOWN）。"""
    ver = {
        "verification_date": "2026-12-19",
        "events": [
            {"detail_id": "92", "official_title": "悲喜同源【大师】余隆的俄罗斯之夜",
             "official_date": "2027-03-27",
             "poster_url": "https://x/4b95e531.jpg",
             "start_time": {"value": None, "status": "UNKNOWN", "evidence_text": None,
                            "image_location": "海报未见时间文字"},
             "venue": {"value": None, "status": "UNKNOWN", "evidence_text": None,
                       "image_location": "海报未见场馆文字"}},
            {"detail_id": "93", "official_title": "杨洋×帕胡德：金笛之夜（贝多芬200周年Ⅰ）",
             "official_date": "2027-01-15", "poster_url": "https://x/fdeddc12.png",
             "start_time": {"value": "19:30", "status": "CONFIRMED",
                            "evidence_text": "19:30", "image_location": "海报右下角日期下方"},
             "venue": {"value": "杭州大剧院·音乐厅", "status": "CONFIRMED",
                       "evidence_text": "杭州大剧院·音乐厅", "image_location": "海报右下方演出信息区"}},
            {"detail_id": "95", "official_title": "四季无界【大师】帕格尼尼金奖之夜",
             "official_date": "2027-04-11",
             "poster_url": "https://x/f6aded3f.png",
             "start_time": {"value": None, "status": "UNKNOWN"},
             "venue": {"value": None, "status": "UNKNOWN"}},
            {"detail_id": "96", "official_title": "极致弦音 宁峰莫扎特小协 I",
             "official_date": "2027-01-23", "poster_url": "https://x/009d7048.png",
             "start_time": {"value": "19:30", "status": "CONFIRMED",
                            "evidence_text": "19:30", "image_location": "海报右上角日期下方"},
             "venue": {"value": "杭州大剧院·音乐厅", "status": "CONFIRMED",
                       "evidence_text": "杭州大剧院·音乐厅", "image_location": "海报底部演出信息区"}},
            {"detail_id": "97", "official_title": "极致弦音 宁峰莫扎特小协 II",
             "official_date": "2027-01-24", "poster_url": "https://x/1f223ac0.png",
             "start_time": {"value": "19:30", "status": "CONFIRMED",
                            "evidence_text": "19:30", "image_location": "海报右上方日期下方"},
             "venue": {"value": "杭州大剧院·音乐厅", "status": "CONFIRMED",
                       "evidence_text": "杭州大剧院·音乐厅", "image_location": "海报右上方时间下方"}},
        ],
    }
    p = os.path.join(str(tmp_path), "ver.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(ver, f, ensure_ascii=False)
    return p


def _load_season_events():
    evs = []
    for name in sorted(os.listdir(FIXTURE_DIR)):
        if not name.startswith("plan") or not name.endswith(".html"):
            continue
        with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8",
                  errors="replace") as f:
            evs.extend(HPO.parse_plan_page(f.read(), base_url=HPO.PLAN_URL))
    seen, out = set(), []
    for e in evs:
        k = (e.full_date, e.title)
        if k in seen:
            continue
        seen.add(k)
        out.append(e)
    return out


# ---------------------------------------------------------------------------
# A) P2/P3 接入：六字段已确认 -> 6 Claim + Assessment；UNKNOWN 不产
# ---------------------------------------------------------------------------
def test_claim_importer_writes_six_and_skips_unknown(tmp_path):
    import scripts.m7.hangzhou.hpo_poster_claim as P
    ver = json.load(open(_ver_json(tmp_path), encoding="utf-8"))
    db = os.path.join(str(tmp_path), "ev.db")
    # dry-run：确认只 6 个已确认字段
    s = P.dry_run_summary(ver)
    assert s["confirmed_fields"] == 6
    assert {d for d, _ in s["events"]} == {"92", "93", "95", "96", "97"}
    store = evidence_claim.EvidenceStore(db)
    fa = fact_assessment.FactAssessmentStore(db)
    try:
        res = P.run_store(store, fa, ver, NOW)
    finally:
        fa.close(); store.close()
    assert res["claims_created"] == 6
    assert res["assessed"] >= 6

    con = sqlite3.connect(db)
    n_claims = con.execute("SELECT COUNT(*) FROM evidence_claims").fetchone()[0]
    n_assess = con.execute("SELECT COUNT(*) FROM fact_assessments "
                           "WHERE superseded_by IS NULL OR superseded_by=''").fetchone()[0]
    # 92/95 的 UNKNOWN 字段绝不产生 Claim
    subjects = {r[0] for r in con.execute("SELECT subject_uri FROM evidence_claims")}
    assert not any(s_ in subjects for s_ in ("hpo:92:field:poster_start_time",
                                             "hpo:92:field:poster_venue",
                                             "hpo:95:field:poster_start_time",
                                             "hpo:95:field:poster_venue"))
    # 93/96/97 各两字段全部写入
    for did in ("93", "96", "97"):
        for pred in ("poster_start_time", "poster_venue"):
            assert f"hpo:{did}:field:{pred}" in subjects
    # 证据属性保留
    obj = json.loads(con.execute(
        "SELECT object_json FROM evidence_claims WHERE subject_uri=?"
        , ("hpo:93:field:poster_start_time",)).fetchone()[0])
    assert obj["value"] == "19:30"
    assert obj["status"] == "CONFIRMED"
    assert obj["verification_source"] == "independent_codex_visual"
    assert obj["verification_date"] == "2026-12-19"
    assert obj["official_title"].startswith("杨洋×帕胡德")
    assert obj["official_date"] == "2027-01-15"
    assert obj["poster_url"].startswith("https://x/fdeddc12")
    assert obj["evidence_text"] == "19:30"
    assert obj["image_location"]
    con.close()
    assert n_claims == 6
    assert n_assess == 6


# ---------------------------------------------------------------------------
# B) 幂等：重复写入 -> P2 Claim 零新增，不误关/不重复
# ---------------------------------------------------------------------------
def test_claim_importer_idempotent(tmp_path):
    import scripts.m7.hangzhou.hpo_poster_claim as P
    ver = json.load(open(_ver_json(tmp_path), encoding="utf-8"))
    db = os.path.join(str(tmp_path), "ev.db")
    for _ in range(2):
        store = evidence_claim.EvidenceStore(db)
        fa = fact_assessment.FactAssessmentStore(db)
        try:
            res = P.run_store(store, fa, ver, NOW)
        finally:
            fa.close(); store.close()
        assert res["claims_created"] == 6 if res["claims_existing"] == 0 else True
    # 第二次跑后：claim 仍恰 6（无重复）
    con = sqlite3.connect(db)
    assert con.execute("SELECT COUNT(*) FROM evidence_claims").fetchone()[0] == 6
    # 无任何 claim 被撤回/误关
    assert con.execute("SELECT COUNT(*) FROM claim_withdrawals").fetchone()[0] == 0
    con.close()


# ---------------------------------------------------------------------------
# C) Event 构建注入：93/96/97 VERIFIED+CLASSICAL+recommendable，92/95 NEEDS_CHECK
# ---------------------------------------------------------------------------
def test_event_injection_confirmed_vs_unknown(tmp_path):
    from scripts.m7.hangzhou.run_hpo import _apply_verified_fields, _confirmed_fields_by_date
    ver = json.load(open(_ver_json(tmp_path), encoding="utf-8"))
    by_date = _confirmed_fields_by_date(ver)
    # 只认 CONFIRMED 且非空；92/95 日期不在映射内
    assert set(by_date) == {"2027-01-15", "2027-01-23", "2027-01-24"}

    events = _apply_verified_fields(_load_season_events(), ver)
    by_date_ev = {e.full_date: e for e in events}
    assert by_date_ev["2027-01-15"].start_time == "19:30"
    assert by_date_ev["2027-01-15"].venue == "杭州大剧院·音乐厅"
    assert by_date_ev["2027-01-23"].start_time == "19:30"
    assert by_date_ev["2027-01-24"].start_time == "19:30"
    assert by_date_ev["2027-03-27"].start_time is None   # 92 保持
    assert by_date_ev["2027-03-27"].venue is None
    assert by_date_ev["2027-04-11"].start_time is None   # 95 保持
    assert by_date_ev["2027-04-11"].venue is None

    built = {ev.event_date: ev for ev in
             [HPO.build_event_for(e) for e in _apply_verified_fields(_load_season_events(), ver)]}
    for d in ("2027-01-15", "2027-01-23", "2027-01-24"):
        ev = built[d]
        assert ev.start_time == "19:30"
        # 场馆规范化：venue 无尾随分隔符，hall 单独保留（HPO 适配层修复）
        assert ev.venue == "杭州大剧院"
        assert ev.venue_hall == "音乐厅"
        assert ev.venue and not ev.venue[-1] in ("·", "・", "-", "—", "/", "：", ":")
        assert ev.data_status == DataStatus.VERIFIED, d
        assert str(ev.music_scope) == "CLASSICAL", d
        assert recommend.is_recommendable(ev), d
    for d in ("2027-03-27", "2027-04-11"):
        ev = built[d]
        assert ev.start_time is None
        assert not ev.venue
        assert ev.data_status == DataStatus.NEEDS_CHECK, d
        assert not recommend.is_recommendable(ev), d


# ---------------------------------------------------------------------------
# D) M4 窗口判定：金笛之夜 INCLUDED；宁峰 I/II 窗外；92/95 不公设
# ---------------------------------------------------------------------------
def test_m4_window_classification(tmp_path):
    from scripts.m7.hangzhou.run_hpo import _apply_verified_fields
    TODAY = date(2026, 12, 19)
    ver = json.load(open(_ver_json(tmp_path), encoding="utf-8"))
    evs = [HPO.build_event_for(e) for e in _apply_verified_fields(_load_season_events(), ver)]
    status = {}
    for ev in evs:
        row = {"event_date": ev.event_date, "city": ev.city, "event_name": ev.event_name,
               "program": ev.program or "", "performers": ev.performers or "",
               "ticket_status": ev.ticket_status}
        r = classify(row, TODAY)
        status[ev.event_date] = (ev.data_status, r["recommendation_status"])
    # 金笛之夜 01-15 在窗且 VERIFIED -> INCLUDED
    ds, rs = status["2027-01-15"]
    assert ds == DataStatus.VERIFIED and rs == "INCLUDED"
    # 宁峰 I/II 01-23/24 窗外 -> OUTSIDE_WINDOW（VERIFIED+recommendable 但超窗）
    assert status["2027-01-23"] == (DataStatus.VERIFIED, "OUTSIDE_WINDOW")
    assert status["2027-01-24"] == (DataStatus.VERIFIED, "OUTSIDE_WINDOW")
    # 92/95 保持 NEEDS_CHECK（不因杭州大剧院惯用而推断）
    assert status["2027-03-27"][0] == DataStatus.NEEDS_CHECK
    assert status["2027-04-11"][0] == DataStatus.NEEDS_CHECK
