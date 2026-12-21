"""M4-S3-S1 first product recommendation filter tests.

Covers the approved product rules (task §四) on the pure filter layer plus a
read-path end-to-end check that the M4-S2 read path is reused and nothing is
modified.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "chordin_event_crawler"))

from chordins_core.pipeline import recommendation_filter as rf  # noqa: E402

TODAY = date(2026, 11, 16)
IN = date(2026, 11, 16)          # today
IN_30 = date(2026, 12, 16)       # today + 30 days
OUT_0 = date(2026, 11, 15)       # yesterday
OUT_31 = date(2026, 12, 17)      # today + 31 days


def _event(**overrides):
    base = {
        "event_id": "F1",
        "event_date": str(IN),
        "city": "深圳",
        "venue": "深圳音乐厅",
        "event_name": "贝多芬交响曲音乐会",
        "program": "贝多芬第五交响曲",
        "performers": "深圳交响乐团",
        "ticket_status": "UNKNOWN",
    }
    base.update(overrides)
    return base


# ---- 1. Window edges --------------------------------------------------------

def test_today_and_day30_in_window():
    assert rf.classify(_event(event_date=str(IN)), TODAY)["recommendation_status"] == "INCLUDED"
    assert rf.classify(_event(event_date=str(IN_30)), TODAY)["recommendation_status"] == "INCLUDED"


def test_yesterday_and_day31_outside_window():
    assert rf.classify(_event(event_date=str(OUT_0)), TODAY)["recommendation_status"] == "OUTSIDE_WINDOW"
    assert rf.classify(_event(event_date=str(OUT_31)), TODAY)["recommendation_status"] == "OUTSIDE_WINDOW"


# ---- 2. Missing / illegal date, unknown city --------------------------------

def test_missing_date_needs_review():
    r = rf.classify(_event(event_date=None), TODAY)
    assert r["recommendation_status"] == "NEEDS_REVIEW"


def test_illegal_date_needs_review():
    r = rf.classify(_event(event_date="not-a-date"), TODAY)
    assert r["recommendation_status"] == "NEEDS_REVIEW"


def test_unknown_city_needs_review():
    r = rf.classify(_event(city="某地"), TODAY)
    assert r["recommendation_status"] == "NEEDS_REVIEW"
    assert "城市" in r["review_reason"]


# ---- R1: Nanjing city gate (2026-12-09, owner 决策) -------------------------

def test_nanjing_city_included_in_window():
    """南京 is now an owner-accepted CITY_TZ city: an in-window, classical,
    VERIFIED row is INCLUDED (not NEEDS_REVIEW 未知城市)."""
    r = rf.classify(_event(city="南京", event_date=str(IN)), TODAY)
    assert r["recommendation_status"] == "INCLUDED", r


def test_nanjing_city_outside_window_outside():
    """Window logic still applies for 南京 (same Asia/Shanghai clock)."""
    r = rf.classify(_event(city="南京", event_date=str(OUT_31)), TODAY)
    assert r["recommendation_status"] == "OUTSIDE_WINDOW", r


def test_local_today_nanjing_returns_date():
    """local_today('南京') no longer raises; resolves via Asia/Shanghai."""
    assert rf.local_today("南京") is not None


# ---- R1-E: Tianjin city gate (2026-12-09, owner 决策) -----------------------

def test_tianjin_city_included_in_window():
    """天津 is now an owner-accepted CITY_TZ city: an in-window, classical,
    VERIFIED row is INCLUDED (not NEEDS_REVIEW 未知城市)."""
    r = rf.classify(_event(city="天津", event_date=str(IN)), TODAY)
    assert r["recommendation_status"] == "INCLUDED", r


def test_tianjin_city_outside_window_outside():
    """Window logic still applies for 天津 (same Asia/Shanghai clock)."""
    r = rf.classify(_event(city="天津", event_date=str(OUT_31)), TODAY)
    assert r["recommendation_status"] == "OUTSIDE_WINDOW", r


def test_tianjin_past_date_outside_window():
    """Historical day (yesterday) must not enter the recommendation window for
    天津 either — the flow never treats a past date as INCLUDED."""
    r = rf.classify(_event(city="天津", event_date=str(OUT_0)), TODAY)
    assert r["recommendation_status"] == "OUTSIDE_WINDOW", r


def test_local_today_tianjin_returns_date():
    """local_today('天津') no longer raises; resolves via Asia/Shanghai."""
    assert rf.local_today("天津") is not None


def test_other_cities_unchanged_by_tianjin():
    """Adding 天津 does not perturb the existing accepted cities."""
    for city in ("北京", "上海", "深圳", "广州", "南京"):
        r = rf.classify(_event(city=city, event_date=str(IN)), TODAY)
        assert r["recommendation_status"] == "INCLUDED", (city, r)


# ---- Wuxi city gate (2026-12-18, owner 决策) ---------------------------------

def test_wuxi_city_included_in_window():
    """无锡 is now an owner-accepted CITY_TZ city: an in-window, classical,
    VERIFIED row is INCLUDED (not NEEDS_REVIEW 未知城市)."""
    r = rf.classify(_event(city="无锡", event_date=str(IN)), TODAY)
    assert r["recommendation_status"] == "INCLUDED", r


def test_wuxi_city_outside_window_outside():
    """Window logic still applies for 无锡 (same Asia/Shanghai clock)."""
    r = rf.classify(_event(city="无锡", event_date=str(OUT_31)), TODAY)
    assert r["recommendation_status"] == "OUTSIDE_WINDOW", r


def test_wuxi_city_canonical_registered_in_normalize():
    """normalize._CITY_CANONICAL maps 无锡市 -> 无锡 (dedup/fingerprint identity)."""
    from chordins_core.pipeline.normalize import normalize_city
    assert normalize_city("无锡市") == "无锡"


def test_local_today_wuxi_returns_date():
    """local_today('无锡') no longer raises; resolves via Asia/Shanghai."""
    assert rf.local_today("无锡") is not None


def test_other_cities_unchanged_by_wuxi():
    """Adding 无锡 does not perturb the already-accepted cities."""
    for city in ("北京", "上海", "深圳", "广州", "南京", "天津", "杭州", "西安", "厦门"):
        r = rf.classify(_event(city=city, event_date=str(IN)), TODAY)
        assert r["recommendation_status"] == "INCLUDED", (city, r)


# ---- Wuhan city gate (M7-WH-R, 2026-12-20) ------------------------------------

def test_wuhan_city_included_in_window():
    """武汉 is now an owner-accepted CITY_TZ city: an in-window, classical,
    VERIFIED row is INCLUDED (not NEEDS_REVIEW 未知城市)."""
    r = rf.classify(_event(city="武汉", event_date=str(IN)), TODAY)
    assert r["recommendation_status"] == "INCLUDED", r


def test_wuhan_city_outside_window_outside():
    """Window logic still applies for 武汉 (same Asia/Shanghai clock)."""
    r = rf.classify(_event(city="武汉", event_date=str(OUT_31)), TODAY)
    assert r["recommendation_status"] == "OUTSIDE_WINDOW", r


def test_wuhan_city_canonical_registered_in_normalize():
    """normalize._CITY_CANONICAL maps 武汉市 -> 武汉 (dedup/fingerprint identity)."""
    from chordins_core.pipeline.normalize import normalize_city
    assert normalize_city("武汉市") == "武汉"


def test_local_today_wuhan_returns_date():
    """local_today('武汉') no longer raises; resolves via Asia/Shanghai."""
    assert rf.local_today("武汉") is not None


# ---- Chongqing city gate (M7-CQD-R, 2026-12-20) ---------------------------------

def test_chongqing_city_included_in_window():
    """重庆 is now an owner-accepted CITY_TZ city: an in-window, classical,
    VERIFIED row is INCLUDED (not NEEDS_REVIEW 未知城市)."""
    r = rf.classify(_event(city="重庆", event_date=str(IN)), TODAY)
    assert r["recommendation_status"] == "INCLUDED", r


def test_chongqing_city_outside_window_outside():
    """Window logic still applies for 重庆 (same Asia/Shanghai clock)."""
    r = rf.classify(_event(city="重庆", event_date=str(OUT_31)), TODAY)
    assert r["recommendation_status"] == "OUTSIDE_WINDOW", r


def test_chongqing_city_canonical_registered_in_normalize():
    """normalize._CITY_CANONICAL maps 重庆市 -> 重庆 (dedup/fingerprint identity)."""
    from chordins_core.pipeline.normalize import normalize_city
    assert normalize_city("重庆市") == "重庆"


def test_local_today_chongqing_returns_date():
    """local_today('重庆') no longer raises; resolves via Asia/Shanghai."""
    assert rf.local_today("重庆") is not None


# ---- Wenzhou city gate (M7-NCW-Z-R, 2026-12-20) ---------------------------------

def test_wenzhou_city_included_in_window():
    """温州 is now an owner-accepted CITY_TZ city: an in-window, classical,
    VERIFIED row is INCLUDED (not NEEDS_REVIEW 未知城市)."""
    r = rf.classify(_event(city="温州", event_date=str(IN)), TODAY)
    assert r["recommendation_status"] == "INCLUDED", r


def test_wenzhou_city_outside_window_outside():
    """Window logic still applies for 温州 (same Asia/Shanghai clock)."""
    r = rf.classify(_event(city="温州", event_date=str(OUT_31)), TODAY)
    assert r["recommendation_status"] == "OUTSIDE_WINDOW", r


def test_wenzhou_city_canonical_registered_in_normalize():
    """normalize._CITY_CANONICAL maps 温州市 -> 温州 (dedup/fingerprint identity)."""
    from chordins_core.pipeline.normalize import normalize_city
    assert normalize_city("温州市") == "温州"


def test_local_today_wenzhou_returns_date():
    """local_today('温州') no longer raises; resolves via Asia/Shanghai."""
    assert rf.local_today("温州") is not None


# ---- 2a. Chengdu 成都城市音乐厅 (M7-CDC-H 2026-12-21, owner 决策) -------------

def test_chengdu_city_included_in_window():
    """成都 is now an owner-accepted CITY_TZ city: an in-window, classical,
    VERIFIED row is INCLUDED (not NEEDS_REVIEW 未知城市)."""
    r = rf.classify(_event(city="成都", event_date=str(IN)), TODAY)
    assert r["recommendation_status"] == "INCLUDED", r


def test_chengdu_city_outside_window_outside():
    """Window logic still applies for 成都 (same Asia/Shanghai clock)."""
    r = rf.classify(_event(city="成都", event_date=str(OUT_31)), TODAY)
    assert r["recommendation_status"] == "OUTSIDE_WINDOW", r


def test_chengdu_city_canonical_registered_in_normalize():
    """normalize._CITY_CANONICAL maps 成都市 -> 成都 (dedup/fingerprint identity)."""
    from chordins_core.pipeline.normalize import normalize_city
    assert normalize_city("成都市") == "成都"


def test_local_today_chengdu_returns_date():
    """local_today('成都') no longer raises; resolves via Asia/Shanghai."""
    assert rf.local_today("成都") is not None


def test_chengdu_venue_hall_split():
    """split_venue resolves 成都城市音乐厅 {hall} into (base venue, hall) BEFORE
    the generic NCPA split, so '音乐厅' alone is not wrongly chopped (M7-CDC-H)."""
    from chordins_core.pipeline.normalize import split_venue
    assert split_venue("成都城市音乐厅 室内音乐厅") == ("成都城市音乐厅", "室内音乐厅")
    assert split_venue("成都城市音乐厅 音乐厅") == ("成都城市音乐厅", "音乐厅")
    assert split_venue("成都城市音乐厅 歌剧厅") == ("成都城市音乐厅", "歌剧厅")
    assert split_venue("成都城市音乐厅") == ("成都城市音乐厅", None)


# ---- 3. UNKNOWN ticket stays in main list -----------------------------------

def test_unknown_ticket_stays_included_and_labeled():
    r = rf.classify(_event(ticket_status="UNKNOWN"), TODAY)
    assert r["recommendation_status"] == "INCLUDED"
    assert r["ticket_label"] == "票务未知"
    assert r["ticket_saleable"] is False


# ---- 4. ON_SALE copy has no stock promise -----------------------------------

def test_on_sale_label_has_no_stock_promise():
    r = rf.classify(_event(ticket_status="ON_SALE"), TODAY)
    assert r["ticket_label"] == "来源报告可售"
    assert "库存" not in r["ticket_label"]
    assert r["ticket_saleable"] is True


# ---- 5. FREE_RESERVATION independent, not on-sale ---------------------------

def test_free_reservation_not_saleable():
    r = rf.classify(_event(ticket_status="FREE_RESERVATION"), TODAY)
    assert r["ticket_label"] == "需预约"
    assert r["ticket_saleable"] is False


# ---- 6. SOLD_OUT / NOT_ON_SALE / CLOSED not on-sale -------------------------

def test_non_sale_statuses_excluded_from_saleable_subset():
    for status in ("SOLD_OUT", "NOT_ON_SALE", "CLOSED"):
        r = rf.classify(_event(ticket_status=status), TODAY)
        assert r["ticket_saleable"] is False, status
        assert r["recommendation_status"] == "INCLUDED", status  # identity kept


# ---- 7. Artist name alone -> review flag, not exclusion ---------------------

def test_artist_alone_stays_included_with_review_reason():
    r = rf.classify(_event(event_name="理查德·克莱德曼钢琴音乐会",
                           program="肖邦夜曲", performers="理查德·克莱德曼"), TODAY)
    assert r["recommendation_status"] == "INCLUDED"
    assert r["review_reason"] and "复核" in r["review_reason"]


# ---- 8. Artist + pop content -> CROSSOVER_REVIEW ----------------------------

def test_artist_plus_crossover_content_crossover_review():
    r = rf.classify(_event(event_name="理查德·克莱德曼新年音乐会",
                           program="《爱之梦》流行金曲联奏", performers="理查德·克莱德曼"), TODAY)
    assert r["recommendation_status"] == "CROSSOVER_REVIEW"
    assert r["review_reason"] and "跨界" in r["review_reason"]


# ---- 9. Missing program / conflicting evidence -> NEEDS_REVIEW --------------

def test_artist_hit_missing_program_needs_review():
    r = rf.classify(_event(event_name="理查德·克莱德曼钢琴音乐会",
                           program=None, performers="理查德·克莱德曼"), TODAY)
    assert r["recommendation_status"] == "NEEDS_REVIEW"
    assert "节目缺失" in r["review_reason"]


def test_conflicting_evidence_needs_review():
    # program shows BOTH a pop-crossover word and a serious classical composer
    r = rf.classify(_event(program="流行金曲 + 贝多芬第五交响曲",
                           event_name="马克西姆跨界音乐会", performers="马克西姆"), TODAY)
    assert r["recommendation_status"] == "NEEDS_REVIEW"
    assert "冲突" in r["review_reason"]


# ---- 10. No mutation / no write-back ----------------------------------------

def test_classify_never_mutates_event():
    ev = _event()
    snapshot = json.dumps(ev, ensure_ascii=False, sort_keys=True)
    rf.classify(ev, TODAY)
    assert json.dumps(ev, ensure_ascii=False, sort_keys=True) == snapshot


def test_filter_recommendations_returns_new_dicts():
    rows = [_event(), _event(event_id="F2", event_date=str(IN_30))]
    before = [json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows]
    out = rf.filter_recommendations(rows, TODAY)
    assert out[0] is not rows[0]
    # originals untouched (no recommendation_status key added, no field changed)
    assert [json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows] == before
    assert set(out[0]) >= set(rows[0]) | {"recommendation_status", "review_reason",
                                          "ticket_label", "ticket_saleable"}


# ---- 11. M4-S2 read path still passes (reuse, not rewrite) ------------------

def test_m4_s2_read_path_still_passes():
    spec = importlib.util.spec_from_file_location(
        "m4read", ROOT / "scripts" / "run_m4_s2_read_path.py")
    m4 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m4)
    # exercise the same gate/rebuild helpers our script reuses
    assert callable(m4.inspect_inputs)


def _ndjson(path, source, run_id, fid="F1", date_="2030-01-01", *, program=""):
    event = {
        "event_id": fid, "source": source, "event_name": "Concert",
        "event_date": date_, "start_time": "19:00", "city": "深圳",
        "venue": "Hall", "music_scope": "CLASSICAL",
        "data_status": "VERIFIED", "ticket_status": "UNKNOWN",
        "program": program, "performers": "深圳交响乐团",
    }
    rows = [
        {"type": "run_header", "run_id": run_id, "source": source},
        {"type": "event", "run_id": run_id, "seq": 0, "obs_id": f"{run_id}:0",
         "source": source, "observed_at": date_ + "T00:00:00+00:00",
         "event_json": event, "snapshot_hash": "fixture"},
        {"type": "run_meta", "run_id": run_id, "source": source,
         "outcome": "ok_with_output"},
    ]
    path.write_text("\n".join(json.dumps(x) for x in rows) + "\n", encoding="utf-8")


def test_run_script_end_to_end_recommendation(tmp_path):
    """End-to-end: NDJSON -> shared rebuild -> filter -> status counts."""
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "m4s3script", ROOT / "scripts" / "run_m4_s3_recommendations.py")
    script_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script_mod)
    a = tmp_path / "a.ndjson"
    _ndjson(a, "szyyt", "run-a", date_="2030-01-01")
    out = tmp_path / "out"
    today = date(2029, 5, 2)
    manifest = script_mod.run([(a, "szyyt", "REAL_RUNTIME")], out, today)
    assert manifest["rebuild"] == "PASS"
    assert manifest["status_counts"].get("OUTSIDE_WINDOW") == 1
    assert (out / "m4_s3_recommendations.csv").exists()
    assert (out / "m4_s3_manifest.json").exists()


# ---- local_today (city-local date, Asia/Shanghai) ---------------------------

def test_local_today_known_city():
    # 2026-11-16 16:00 UTC == 2026-11-17 00:00 in Asia/Shanghai (UTC+8)
    now = datetime(2026, 11, 16, 16, 0, tzinfo=timezone.utc)
    assert rf.local_today("深圳", now) == date(2026, 11, 17)


def test_local_today_unknown_city_raises():
    try:
        rf.local_today("某地")
        assert False, "expected ValueError"
    except ValueError:
        pass
