"""厦门爱乐 xmpo adapter tests — fixture based (no network).

Fixtures: ``chordins_core/fixtures/xmpo/news_20261216.json`` = 真实快照
（2026-12-16 06:16 抓取，NewsList.ashx TypeId=10001，30 条/页，新闻+演出混合）。

Covered (Phase 2 厦门 xmpo 验收)：
  1. fixture 解析 -> 30 条 item
  2. 日期规范化（AddDate "2026.12.25" -> "2026-12-25"）+ 源时分（Source "19:30 PM" -> 19:30）
  3. 仅未来单日演出产 Event（past gate + 无 start_time 公告/区间不产）
  4. 完整 Event（city=厦门、钟点、场馆、曲目/演奏者证据从 Content 提取）
  5. 古典分类诚实：Content 有曲目（格林卡 歌剧序曲）仍不强标，冻结 classify=None
  6. ticket_status 默认 UNKNOWN
  7. registry 能力（sources_for_city(厦门) 含 xmpo）
  8. runner offline 端到端（audit NDJSON + sqlite_store rebuild）
  9. 反爬 403 -> SourceAccessError（如实上报，不当作空集）
"""
import json
import os
import sqlite3
import subprocess
import sys
from datetime import date

from chordins_core.models.event import DataStatus, MusicScope, TicketStatus
from chordins_core.pipeline.recommend import is_recommendable
from chordins_core.sources import xmpo

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core",
                           "fixtures", "xmpo")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
TODAY = date(2026, 12, 16)


def _payload():
    return json.load(open(os.path.join(FIXTURE_DIR, "news_20261216.json"),
                          encoding="utf-8"))


def _items():
    return xmpo.parse_items(_payload())


# ---------------------------------------------------------------------------
# 1) 解析
# ---------------------------------------------------------------------------
def test_parse_all_items():
    assert len(_items()) == 30


def test_date_and_time_norm():
    it = next(i for i in _items() if "俄罗斯的虹光" in (i.get("Title") or ""))
    c = xmpo.item_to_concert(it)
    assert c.event_date == "2026-12-25"
    assert c.start_time == "19:30"


# ---------------------------------------------------------------------------
# 3) 过滤：仅未来单日演出
# ---------------------------------------------------------------------------
def test_only_future_single_day_events():
    events = xmpo.build_concert_events(_items(), TODAY)
    # 30 条中仅俄罗斯的虹光（未来单日）产 Event
    assert len(events) == 1
    assert all(e.event_date >= "2026-12-16" for e in events)
    assert all(e.start_time for e in events)


def test_past_and_announcements_not_events():
    # 历史音乐会（莫扎特/拉赫玛尼诺夫等 12 月前）+ 区间公告（THE UPBEAT 无单日）
    # 均不产 Event
    events = xmpo.build_concert_events(_items(), TODAY)
    names = [e.event_name for e in events]
    assert not any("莫扎特" in n for n in names)
    assert not any("拉赫玛尼诺夫" in n for n in names)
    assert all(e.event_date >= "2026-12-16" for e in events)


# ---------------------------------------------------------------------------
# 4) Event 构建
# ---------------------------------------------------------------------------
def test_build_event_complete_fields():
    events = xmpo.build_concert_events(_items(), TODAY)
    e = events[0]
    assert e.city == "厦门"
    assert e.event_date == "2026-12-25"
    assert e.start_time == "19:30"
    # 地点提取自 Content「地点：厦门国际会议中心音乐厅…」；normalize 可能拆分/截断后缀
    assert e.venue.startswith("厦门国际会议中心")
    assert e.source == "xmpo"
    assert e.performers and "指挥" in e.performers
    assert e.program and "格林卡" in e.program


# ---------------------------------------------------------------------------
# 5) 古典分类诚实
# ---------------------------------------------------------------------------
def test_classical_classification_honest():
    events = xmpo.build_concert_events(_items(), TODAY)
    e = events[0]
    # Content 载曲目（格林卡 歌剧《鲁斯兰与柳德米拉》序曲）与演奏者。曲目段含
    # 歌剧（CLASSICAL_FORM_WORDS）→ CLASSICAL。演奏者姓名「阿比赛尔·捷杰耶夫」
    # 虽内嵌「比赛」子串，但不参与教育上下文过滤（DP task），不再误伤为 None。
    assert e.music_scope == MusicScope.CLASSICAL
    # 曲目段含歌剧古典形式词 -> validate 将含纲领证据的事件定为 VERIFIED。
    assert e.data_status == DataStatus.VERIFIED


def test_recommendable_one_rainbow():
    events = xmpo.build_concert_events(_items(), TODAY)
    rec = [e for e in events if is_recommendable(e)]
    # 唯一未来场次「俄罗斯的虹光」曲目段含歌剧（CLASSICAL），演奏者姓名内嵌
    # 「比赛」不再误伤 -> 恢复为 CLASSICAL 且 VERIFIED -> 1 推荐（DP task 修复）。
    assert len(rec) == 1
    assert "虹光" in rec[0].event_name


# ---------------------------------------------------------------------------
# 6) ticket_status UNKNOWN
# ---------------------------------------------------------------------------
def test_ticket_status_unknown():
    events = xmpo.build_concert_events(_items(), TODAY)
    assert events
    for e in events:
        assert e.ticket_status == TicketStatus.UNKNOWN


# ---------------------------------------------------------------------------
# 7) registry
# ---------------------------------------------------------------------------
def test_registry_has_xmpo():
    from chordins_core.sources import registry as R
    reg = R.default_registry()
    cap = reg.capability("xmpo")
    assert cap is not None and "厦门" in cap.cities
    assert "xmpo" in reg.sources_for_city("厦门")


# ---------------------------------------------------------------------------
# 8) runner offline 端到端
# ---------------------------------------------------------------------------
def test_runner_offline_end_to_end(tmp_path):
    out_db = os.path.join(str(tmp_path), "xmpo.db")
    audit = os.path.join(str(tmp_path), "audit")
    env = dict(os.environ, PYTHONUTF8="1")
    r = subprocess.run(
        [sys.executable, "-I", os.path.join(ROOT, "scripts", "run_xmpo.py"),
         "--audit-dir", audit, "--out", out_db, "--today", "2026-12-16"],
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    assert r.returncode == 0, r.stderr
    assert "EVENTS_RECORDED: 1" in r.stdout
    con = sqlite3.connect(out_db)
    n = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    c = con.execute("SELECT COUNT(*) FROM events WHERE city='厦门'").fetchone()[0]
    con.close()
    assert n == 1
    assert c == 1


# ---------------------------------------------------------------------------
# 9) 反爬 403 如实上报
# ---------------------------------------------------------------------------
def test_live_403_raises_source_access_error():
    def _failing(req):
        raise xmpo.SourceAccessError("xmpo API 403 (anti-bot wtime/wtoken)")
    import pytest
    with pytest.raises(xmpo.SourceAccessError):
        xmpo.fetch_future_events(TODAY, fetcher=_failing)
