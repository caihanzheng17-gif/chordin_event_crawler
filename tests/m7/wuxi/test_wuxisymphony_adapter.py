"""无锡交响乐团官网 REST (chanId=37) Adapter -> M4 Event 接入测试（隔离；fixture based）。

DP/M7-无锡：官网 SPA 节目数据走公开 ``/customRest/query?chanId=37``，返回逐场音乐会真实
JSON（recon + 当日实测 2026-12-18）。本模块冻结边界不变：不改 Core/Event/classify/
validate/sqlite_store/registry。

诚实证据边界（核心契约）：
  * ``concerttime_new`` 给完整「日期 + 开演钟点」（Asia/Shanghai 墙钟）→ 真实可用，
    可建完整 VERIFIED Event；缺时间条目不产 Event（不猜）。
  * **城市门**：只保留**无锡**场馆场次；巡演停靠（上海/苏州/宜兴…）是非无锡场次，不归
    city=无锡，排除。
  * ``music_scope`` 由冻结 ``classify`` 据真实曲目(Info)/艺术家(staff)/标题裁决；来源自标
    ``concert_type``（交响乐/室内乐）**不直接写入 music_scope**（乐团自称其演出为交响乐
    属反射性标签，非独立证据）。
  * ``ticket_status`` 恒 UNKNOWN（``buyTickets`` 链接不构成在售态证据，不虚构）。
  * 不跨来源合并：《天方夜谭》(2027-01-16) 亦在保利 wxdjy；依冻结 F 身份（全字段具体 ->
    canonical id 忽略 source）收敛为同一真实 Event，不双计。
"""
import json
import os
import sqlite3
import subprocess
import sys

import pytest

from chordins_core.sources import wuxisymphony as W
from chordins_core.pipeline import recommend
from chordins_core.models.event import DataStatus, TicketStatus

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core",
                           "fixtures", "wuxisymphony")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def _query_text() -> str:
    with open(os.path.join(FIXTURE_DIR, "query_chan37.json"), encoding="utf-8") as f:
        return f.read()


def _build_all():
    return W.build_all(query_text=_query_text())


# ---------------------------------------------------------------------------
# 1) 发现层：chanId=37 REST 解析 + 城市门
# ---------------------------------------------------------------------------
def test_parse_all_topics_with_wuxi_venue_gate():
    cons = W.parse_query(_query_text())
    # 76 条 topic 中，仅无锡场馆场次进入（巡演/外地停靠排除）
    assert 70 <= len(cons) <= 72
    for c in cons:
        assert c.is_wuxi_venue()          # 全部为无锡场馆
        assert c.event_datetime           # 完整日期+钟点


def test_concert_type_is_source_reflexive_not_music_scope():
    cons = W.parse_query(_query_text())
    # 来源自标 concert_type 是乐团自我标签（交响乐/室内乐），adapter 不直接当 music_scope
    for c in cons:
        assert c.concert_type in ("交响乐", "室内乐")


def test_non_wuxi_touring_stops_excluded():
    cons = W.parse_query(_query_text())
    venues = {c.venue for c in cons}
    # 外地巡演场馆（上海保利/苏州保利/宜兴…）不得进入
    assert not any(v for v in venues if any(t in v for t in ("上海", "苏州", "宜兴")))


def test_discovery_identity_is_source_id():
    cons = W.parse_query(_query_text())
    ids = [c.discovery_identity() for c in cons]
    assert len(ids) == len(set(ids))


# ---------------------------------------------------------------------------
# 2) 时间解析：完整日期+钟点；缺钟点/占位 -> None
# ---------------------------------------------------------------------------
def test_parse_datetime_full():
    assert W._parse_datetime("2024-01-01 19:30:00") == "2024-01-01 19:30"
    assert W._parse_datetime("2027-01-16 19:30:00") == "2027-01-16 19:30"


def test_parse_datetime_missing_returns_none():
    assert W._parse_datetime("2027-01-16") is None
    assert W._parse_datetime("待公布") is None
    assert W._parse_datetime("") is None


# ---------------------------------------------------------------------------
# 3) 冻结 Event 链：真实字段、UNKNOWN、classify 裁决
# ---------------------------------------------------------------------------
def test_build_all_produces_recommendable_classical_from_real_programme():
    events = _build_all()
    assert len(events) == 71
    from collections import Counter
    assert Counter(e.music_scope for e in events)["CLASSICAL"] >= 60
    for ev in events:
        assert ev.source == "wuxisymphony"
        assert ev.city == "无锡"
        assert ev.event_date and ev.start_time
        assert ev.venue
        assert ev.ticket_status == TicketStatus.UNKNOWN


def test_genuine_classical_orchestra_is_verified_and_recommendable():
    # 《天方夜谭》2027-01-16（真实曲目/作曲家证据 -> CLASSICAL + VERIFIED）
    ev = next(e for e in _build_all() if "天方夜谭" in e.event_name)
    assert ev.event_date == "2027-01-16"
    assert ev.start_time == "19:30"
    assert ev.venue
    assert ev.data_status == DataStatus.VERIFIED
    assert recommend.is_recommendable(ev)     # VERIFIED AND CLASSICAL
    assert ev.music_scope == "CLASSICAL"


def test_future_window_recommendable_set():
    # Event 层 is_recommendable 只表达「VERIFIED AND CLASSICAL」，不含日期窗；
    # 历史门（runner）+ 推荐窗（M4-S3）在下游处理。此处只断言未来 + 真实曲目在窗内推荐。
    events = _build_all()
    rec = [e for e in events if recommend.is_recommendable(e)]
    assert len(rec) >= 60                 # 大量真实曲目命中的 CLASSICAL+VERIFIED
    # 今日起未来 + 窗内（today..+30）：2026-12-18 ~ 2027-01-17
    in_window = [e for e in rec
                 if "2026-12-18" <= e.event_date <= "2027-01-17"]
    names = {e.event_name for e in in_window}
    assert any("天方夜谭" in n for n in names)     # 2027-01-16
    assert any("新年音乐会" in n for n in names)   # 2027-01-01


# ---------------------------------------------------------------------------
# 4) Runner 端到端（隔离）
# ---------------------------------------------------------------------------
def test_runner_isolated(tmp_path):
    audit = tmp_path / "audit"
    out = tmp_path / "wuxisymphony.sqlite"
    audit.mkdir()
    r = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "run_wuxisymphony.py"),
         "--audit-dir", str(audit), "--out", str(out), "--today", "2026-12-18"],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "REBUILD_STATUS=OK" in r.stdout
    assert "EVENTS_RECORDED: 2" in r.stdout       # 历史门后：仅 2027 两场未来
    assert out.exists()
    conn = sqlite3.connect(str(out))
    n = conn.execute("select count(*) from events").fetchone()[0]
    conn.close()
    assert n == 2


# ---------------------------------------------------------------------------
# 5) 跨来源不双计：《天方夜谭》wuxisymphony vs wxdjy 收敛为同一 F 身份
# ---------------------------------------------------------------------------
def test_cross_source_tianfangyetan_shared_f_id():
    from chordins_core.sources import wxdjy
    fd = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core",
                      "fixtures", "wxdjy")
    # wuxisymphony 天方夜谭（真实，含曲目 -> CLASSICAL）
    ws_ev = next(e for e in _build_all() if "天方夜谭" in e.event_name)
    # wxdjy 同场（10204100, 2027-01-16 无锡交响音乐厅）——显式构造（非 billboard 产品）
    sess = wxdjy.parse_shows_json(
        open(os.path.join(fd, "shows_10204100.json"), encoding="utf-8").read())
    assert len(sess) == 1 and sess[0].show_datetime == "2027-01-16 19:30"
    prod = wxdjy.PolyProduct(
        product_id="10204100",
        title="《天方夜谭》——无锡交响乐团《锡交·锡骄！》系列音乐会",
        place_cname="无锡交响音乐厅", show_start_to_end="2027.01.16",
        min_price=None, max_price=None,
        source_url="https://wxdjy.polyt.cn/#/detail?productId=10204100")
    wd_ev = wxdjy.build_event_for(prod, sess[0])
    # 全字段具体 -> 冻结 F 身份忽略 source -> 同一 canonical id（不双计、不重复推荐）
    assert wd_ev.event_id == ws_ev.event_id
