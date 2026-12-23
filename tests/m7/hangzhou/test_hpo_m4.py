"""HPO 乐季场次 -> M4 Event 接入测试（隔离；fixture based, no network）。

DP/M8 前承接：在既有 HPO Discovery（c537d15）之上，把乐季**具体场次**经冻结
``build_event`` / ``validate`` / ``classify`` / ``audit_log`` / ``sqlite_store``
送入 M4 主链。冻结边界不变：不改 Core/Event/classify/validate/sqlite_store。

诚实证据边界（本模块核心契约，全体测共同保证）：
  * 官网乐季页只给「标题 + 完整绝对日期」；``start_time`` / ``venue`` 恒为 None，
    **绝不推断/补全**。
  * 因此 validate 判定 ``data_status = NEEDS_CHECK``（非 VERIFIED）→
    ``recommend.is_recommendable``（VERIFIED AND CLASSICAL）恒 False →
    HPO 具体场次**不会进入 M4 推荐 / M4-S3 INCLUDED**。
  * ticket_status 缺声明 -> UNKNOWN。music_scope 由冻结分类器决定（真实曲目标题
    可能为 CLASSICAL，但单有 CLASSICAL 不构成 VERIFIED）。
  * HPO 维持独立来源身份（source=hpo），不与 ZJSO 自动合并/覆盖。
"""
import json
import os
import sqlite3
import subprocess
import sys
from datetime import date

import pytest

from chordins_core.sources import hpo_discovery as HPO
from chordins_core.pipeline import recommend
from chordins_core.models.event import DataStatus, TicketStatus

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core",
                           "fixtures", "hpo")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def _fixture_events():
    """从 fixtures/hpo/plan*.html 解析并按 (date,title) 去重。"""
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


def _build_all():
    return [HPO.build_event_for(e) for e in _fixture_events()]


# ---------------------------------------------------------------------------
# 1) 冻结 Event 链：10 场都建出来，字段诚实保留
# ---------------------------------------------------------------------------
def test_build_event_for_all_fixture_stops():
    events = _build_all()
    assert len(events) == 10
    for ev in events:
        assert ev.city == "杭州"
        assert ev.event_date           # 完整绝对日期
        assert ev.event_name
        assert ev.start_time is None   # 官网不提供 -> 恒 None，不推断
        assert not ev.venue            # 官网不提供 -> 空，不推断
        assert ev.source == HPO.HPO_SOURCE


# ---------------------------------------------------------------------------
# 2) 诚实证据边界：start_time/venue 缺失 -> NEEDS_CHECK，绝非 VERIFIED
# ---------------------------------------------------------------------------
def test_missing_time_and_venue_never_verified():
    events = _build_all()
    assert len(events) == 10
    for ev in events:
        assert ev.data_status == DataStatus.NEEDS_CHECK, ev.event_name
    assert all(ev.data_status == DataStatus.NEEDS_CHECK for ev in events)
    assert not any(ev.data_status == DataStatus.VERIFIED for ev in events)


# ---------------------------------------------------------------------------
# 3) 推荐条件：NEEDS_CHECK 且（仅部分 CLASSICAL）-> 一律 is_recommendable=0
# ---------------------------------------------------------------------------
def test_never_recommendable_despite_classical_titles():
    events = _build_all()
    classical = [ev for ev in events if str(ev.music_scope) == "CLASSICAL"]
    assert len(classical) == 5          # 真实曲目标题：瓦格纳/贝多芬/莫扎特等
    # 即使 CLASSICAL，也因 data_status=NEEDS_CHECK 而不可推荐
    assert all(not recommend.is_recommendable(ev) for ev in events)
    assert all(not recommend.is_recommendable(ev) for ev in classical)


# ---------------------------------------------------------------------------
# 4) ticket_status 缺声明 -> UNKNOWN（不虚构在售态）
# ---------------------------------------------------------------------------
def test_ticket_status_unknown():
    events = _build_all()
    assert all(ev.ticket_status == TicketStatus.UNKNOWN for ev in events)


# ---------------------------------------------------------------------------
# 5) M4 窗口：金笛之夜 2027-01-15 是未来，可过历史门（但只到 NEEDS_CHECK）
# ---------------------------------------------------------------------------
def test_past_date_gate_keeps_future_drops_history():
    from scripts.m7.hangzhou.run_hpo import _apply_past_date_gate, _collect_events_offline
    events = _build_all()
    # today=2026-12-18 -> 保留 today..未来；丢弃 2026-09/11/12 场次
    kept = _apply_past_date_gate(events, date(2026, 12, 18))
    kept_dates = {ev.event_date for ev in kept}
    assert "2027-01-15" in kept_dates          # 金笛之夜（窗口内）
    assert "2027-01-23" in kept_dates          # 宁峰 I
    assert "2026-09-12" not in kept_dates      # 罗马之光（历史，丢弃）
    assert "2026-12-12" not in kept_dates
    # 历史门后的场次仍未达到 VERIFIED
    assert all(ev.data_status == DataStatus.NEEDS_CHECK for ev in kept)
    assert all(not recommend.is_recommendable(ev) for ev in kept)


# ---------------------------------------------------------------------------
# 6) HPO 独立来源身份：source=hpo；不与 ZJSO 合并/覆盖（F 键不同源沿用）
# ---------------------------------------------------------------------------
def test_hpo_source_identity_and_zjso_non_merge(tmp_path):
    events = _build_all()
    assert {ev.source for ev in events} == {"hpo"}
    # 每个 event_id 稳定且字段级可复现（幂等 identity）
    again = _build_all()
    assert [a.event_id for a in events] == [b.event_id for b in again]
    # 无任何 ZJSO 特征：source 不是 zjso，event 不指向 zjso.org
    assert not any(ev.source == "zjso" for ev in events)
    assert not any(ev.source_url and "zjso.org" in ev.source_url for ev in events)


# ---------------------------------------------------------------------------
# 7) scripts/m7/hangzhou/run_hpo.py runner 端到端（offline，隔离 audit-dir + out-db）
# ---------------------------------------------------------------------------
def test_runner_offline_end_to_end_isolated(tmp_path):
    audit = os.path.join(str(tmp_path), "audit")
    os.makedirs(audit)
    out = os.path.join(str(tmp_path), "out_hpo.db")
    env = dict(os.environ, PYTHONUTF8="1")
    r = subprocess.run(
        [sys.executable, "-I", os.path.join(ROOT, "scripts", "m7", "hangzhou", "run_hpo.py"),
         "--audit-dir", audit, "--out", out, "--today", "2026-12-18"],
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    assert r.returncode == 0, r.stderr
    # 今天 2026-12-18：保留 12-18..未来；10 场中 5 场未来（01-15/01-23/01-24/03-27/04-11）
    assert "EVENTS_RECORDED: 5" in r.stdout
    con = sqlite3.connect(out)
    n = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    nv = con.execute("SELECT COUNT(*) FROM events WHERE data_status='VERIFIED'").fetchone()[0]
    ni = con.execute("SELECT COUNT(*) FROM events WHERE is_recommendable=1").fetchone()[0]
    nce = con.execute("SELECT COUNT(*) FROM events WHERE data_status='NEEDS_CHECK'").fetchone()[0]
    con.close()
    assert n == 5
    assert nv == 0
    assert nce == 5
    assert ni == 0


# ---------------------------------------------------------------------------
# 8) dry-run 语义（可选）：无 --today 默认今天；但不覆盖正式数据（审计/out 均传入目录）
# ---------------------------------------------------------------------------
def test_runner_requires_audit_and_out(tmp_path):
    env = dict(os.environ, PYTHONUTF8="1")
    # 不给 --out -> 参数错误（拒写无目标）
    r = subprocess.run(
        [sys.executable, "-I", os.path.join(ROOT, "scripts", "m7", "hangzhou", "run_hpo.py"),
         "--audit-dir", str(tmp_path), "--today", "2026-12-18"],
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    assert r.returncode != 0
