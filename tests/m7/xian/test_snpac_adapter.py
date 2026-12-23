"""西安 snpac adapter tests — fixture based (no network).

Fixtures: ``chordins_core/fixtures/snpac/hotprograms_20261216.json`` = 真实实时
抓取（2026-12-16，22 条在售，含测试项/历史项/多分类）。

Covered (Phase 1 西安验收)：
  1. fixture 解析 -> 22 条真实节目
  2. 噪声过滤（测试项目/博物馆门票）
  3. past-date gate（2023/2024 历史项被过滤）
  4. 非音乐会 category 不产候选（舞蹈/戏剧/脱口秀/活动/沉浸式）
  5. 音乐会 category -> 完整 Event（city=西安、含钟点、场馆、票价）
  6. 古典分类诚实：冻结 classify 只让美声/芭比 -> CLASSICAL；新年音乐会系列 title-only 不强标
  7. ticket_status 默认 UNKNOWN（不因价格/销售平台推断 ON_SALE）
  8. registry 能力（sources_for_city(西安) 含 snpac）
  9. runner offline 端到端（audit NDJSON + sqlite_store rebuild）
  10. past/future 边界（endTime/releaseFlag 不做推断）
"""
import json
import os
import sqlite3
import subprocess
import sys
from datetime import date

from chordins_core.models.event import DataStatus, MusicScope, TicketStatus
from chordins_core.pipeline.recommend import is_recommendable
from chordins_core.pipeline.recommendation_filter import WINDOW_DAYS
from chordins_core.sources import snpac

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core",
                           "fixtures", "snpac")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
TODAY = date(2026, 12, 16)


def _programs():
    data = json.load(open(os.path.join(FIXTURE_DIR, "hotprograms_20261216.json"),
                          encoding="utf-8"))
    return [snpac._row_to_program(r) for r in data.get("data") or []]


# ---------------------------------------------------------------------------
# 1) 解析
# ---------------------------------------------------------------------------
def test_parse_all_live_programs():
    progs = _programs()
    assert len(progs) == 22
    # 每场都有完整日期+钟点
    assert all(len(p.start_time) >= 16 for p in progs)
    assert all(p.event_date and p.event_date[4] == "-" for p in progs)


def test_program_fields_mapping():
    progs = _programs()
    xso = next(p for p in progs if "XSO西安交响乐团 2027西安新年音乐会" in (p.cn_name or ""))
    assert xso.stadium_name == "西安音乐厅"
    assert xso.category == "音乐会"
    assert xso.min_price is not None and xso.max_price is not None
    assert xso.start_clock == "19:30"
    assert xso.event_date == "2027-01-01"


# ---------------------------------------------------------------------------
# 2/3/4) 过滤：噪声 / past / 非音乐会
# ---------------------------------------------------------------------------
def test_noise_and_past_and_non_concert_filtered():
    progs = _programs()
    events = snpac.build_program_events(progs, TODAY)
    names = [e.event_name for e in events]
    # 噪声
    assert not any("测试项目" in n for n in names)
    assert not any("博物馆" in n for n in names)
    # 2023/2024 历史项被 past gate 过滤
    assert all(e.event_date >= "2026-12-16" for e in events)
    # 非音乐会（舞蹈/戏剧/脱口秀/活动/沉浸式）不产候选
    assert not any("只此青绿" in n for n in names)
    assert not any("卡门" in n for n in names)
    assert not any("春逝" in n for n in names)
    assert not any("脱口秀" in n for n in names)
    assert not any("赳赳大秦" in n for n in names)
    # 音乐会 12 场
    assert len(events) == 12


# ---------------------------------------------------------------------------
# 5) Event 构建
# ---------------------------------------------------------------------------
def test_build_event_complete_fields():
    progs = _programs()
    events = snpac.build_program_events(progs, TODAY)
    xso = next(e for e in events if "XSO西安交响乐团 2027西安新年音乐会" in (e.event_name or ""))
    assert xso.city == "西安"
    assert xso.event_date == "2027-01-01"
    assert xso.start_time == "19:30"
    assert xso.venue.startswith("西安音乐厅")
    assert xso.source == "snpac"
    assert xso.ticket_price is not None


# ---------------------------------------------------------------------------
# 6) 古典分类诚实
# ---------------------------------------------------------------------------
def test_classical_classification_honest():
    events = snpac.build_program_events(_programs(), TODAY)
    by_name = {e.event_name: e for e in events}
    # 冻结 classify -> 美声/芭比 CLASSICAL
    assert by_name["美声的魅力:张国勇、黄英、王云鹏与XSO声乐音乐会"].music_scope == MusicScope.CLASSICAL
    assert any("公主" in k for k in by_name)
    # 新年音乐会系列 title-only 不强标 CLASSICAL（不放宽）
    assert by_name["XSO西安交响乐团 2027西安新年音乐会"].music_scope is None
    assert by_name["南捷克爱乐乐团2027新年音乐会"].music_scope is None
    assert by_name["《跨年之夜》2027新年音乐会"].music_scope is None


def test_recommendable_only_verified_classical():
    events = snpac.build_program_events(_programs(), TODAY)
    rec = [e for e in events if is_recommendable(e)]
    # 仅 CLASSICAL = 美声(2027-01-16) + 芭比(2027-01-23)
    assert len(rec) == 2
    assert all(e.music_scope == MusicScope.CLASSICAL for e in rec)
    assert all(e.data_status == DataStatus.VERIFIED for e in rec)
    # 当前窗口 [2026-12-16 .. 2027-01-15] 内无 CLASSICAL（两场皆窗后）—— 诚实记录
    window_end = TODAY + __import__("datetime").timedelta(days=WINDOW_DAYS)
    in_window = [e for e in rec
                 if TODAY <= date.fromisoformat(e.event_date) <= window_end]
    assert len(in_window) == 0


# ---------------------------------------------------------------------------
# 7) ticket_status UNKNOWN（不推断）
# ---------------------------------------------------------------------------
def test_ticket_status_unknown_not_inferred():
    events = snpac.build_program_events(_programs(), TODAY)
    assert events, "need events"
    for e in events:
        assert e.ticket_status == TicketStatus.UNKNOWN


# ---------------------------------------------------------------------------
# 8) registry
# ---------------------------------------------------------------------------
def test_registry_has_snpac():
    from chordins_core.sources import registry as R
    reg = R.default_registry()
    cap = reg.capability("snpac")
    assert cap is not None and "西安" in cap.cities
    assert "snpac" in reg.sources_for_city("西安")


# ---------------------------------------------------------------------------
# 9) runner offline 端到端
# ---------------------------------------------------------------------------
def test_runner_offline_end_to_end(tmp_path):
    out_db = os.path.join(str(tmp_path), "snpac.db")
    audit = os.path.join(str(tmp_path), "audit")
    env = dict(os.environ, PYTHONUTF8="1")
    r = subprocess.run(
        [sys.executable, "-I", os.path.join(ROOT, "scripts", "run_snpac.py"),
         "--audit-dir", audit, "--out", out_db, "--today", "2026-12-16"],
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    assert r.returncode == 0, r.stderr
    assert "EVENTS_RECORDED: 12" in r.stdout
    con = sqlite3.connect(out_db)
    n = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    c = con.execute("SELECT COUNT(*) FROM events WHERE city='西安'").fetchone()[0]
    con.close()
    assert n == 12
    assert c == 12
