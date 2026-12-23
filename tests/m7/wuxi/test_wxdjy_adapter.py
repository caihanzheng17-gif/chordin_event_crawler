"""无锡保利平台 (wxdjy.polyt.cn) Adapter -> M4 Event 接入测试（隔离；fixture based, no network）。

DP/M7-无锡：在 recon（M7_WUXI_CITYWIDE_CLASSICAL_SUPPLY_RECON_20261218.md）验证的公开
``/platform-backend`` 契约之上，建正式 Discovery Adapter/Runner/Registry。冻结边界不变。

诚实证据边界（本模块核心契约，全体测共同保证）：
  * ``good/shows/{productId}`` 的 ``showTime`` 直接给出「完整绝对日期 + 开演钟点」（Asia/
    Shanghai 墙钟）→ ``start_time`` **真实可得**（与 HPO 不同，可建完整 VERIFIED Event）。
    但只有 showTime 同时含日期+钟点才建 Event；缺失则留发现层，**绝不猜**。
  * ``ticket_status`` 恒 UNKNOWN：保利 ``stopSale`` 标志与 ``showStatusName`` 标签含歧义，
    **不虚构在售态**（ON_SALE 不成立即不断言）。
  * ``music_scope`` 由冻结 ``classify`` 裁决，adapter 绝不自行标 CLASSICAL；跨界钢琴
    （克莱德曼/马克西姆）由 M4-S3 CROSSOVER 机制（预存冻结行为）标"待复核"，不自动推荐。
  * 同一 productId 多场（如《垂虹别意·唐寅》12-31 与 01-01）→ 每场一个 Event。
  * 不跨来源合并权威 Event：《天方夜谭》（2027-01-16）在 wxdjy 与 wuxisymphony 双渠道出现，
    依冻结 F 身份（全字段具体 -> canonical id 忽略 source）收敛为同一真实 Event。
"""
import json
import os
import sqlite3
import subprocess
import sys

import pytest

from chordins_core.sources import wxdjy
from chordins_core.pipeline import recommend
from chordins_core.models.event import DataStatus, TicketStatus

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core",
                           "fixtures", "wxdjy")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def _billboard_text() -> str:
    with open(os.path.join(FIXTURE_DIR, "floor_billboard.json"),
              encoding="utf-8") as f:
        return f.read()


def _shows_fetcher(pid):
    p = os.path.join(FIXTURE_DIR, f"shows_{pid}.json")
    if not os.path.exists(p):
        return b'{"code":"200","data":{"showInfoDetailList":[]}}'
    with open(p, "rb") as f:
        return f.read()


def _build_all():
    return wxdjy.build_all(billboard_text=_billboard_text(),
                           shows_fetcher=_shows_fetcher)


# ---------------------------------------------------------------------------
# 1) 发现层：floor-bill-board 解析（City-Code 320200 无锡产品）
# ---------------------------------------------------------------------------
def test_discover_parses_all_billboard_products():
    products = wxdjy.parse_billboard(_billboard_text())
    # 16 个真实无锡产品（本轮 recon 采集）
    assert len(products) == 16
    for p in products:
        assert p.product_id
        assert p.title
        assert p.place_cname          # 场馆（无锡大剧院/无锡交响音乐厅/宜兴保利/WOOBOX）
        assert "polyt.cn" in p.source_url
        assert p.discovery_identity() == p.product_id   # 稳定身份 = productId


def test_discover_keeps_original_source_identity():
    products = wxdjy.parse_billboard(_billboard_text())
    ids = [p.discovery_identity() for p in products]
    assert len(ids) == len(set(ids))          # productId 唯一
    # 关键样本（recon）：
    assert "10091700" in ids                  # 圣彼得堡爱乐
    assert "9834300" in ids                   # 奥地利维也纳之声
    assert "9921200" in ids                   # 马克西姆
    assert "9786200" in ids                   # 克莱德曼


# ---------------------------------------------------------------------------
# 2) 详情层：showTime -> 完整绝对日期 + 开演钟点
# ---------------------------------------------------------------------------
def test_parse_show_datetime_full():
    assert wxdjy._parse_show_datetime("2027.01.03 星期日 19:30") == "2027-01-03 19:30"
    assert wxdjy._parse_show_datetime("2026.12.26 星期六 19:30") == "2026-12-26 19:30"


def test_parse_show_datetime_missing_time_returns_none():
    # 无钟点/占位 -> 不猜（不建 Event）
    assert wxdjy._parse_show_datetime("2027.01.03 星期日") is None
    assert wxdjy._parse_show_datetime("待公布") is None
    assert wxdjy._parse_show_datetime("") is None


def test_shows_parse_concrete_sessions():
    # 圣彼得堡爱乐 (10091700) -> 2027-01-03 无锡交响音乐厅
    sess = wxdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_10091700.json"), encoding="utf-8").read())
    assert any(s.show_datetime == "2027-01-03 19:30" for s in sess)
    for s in sess:
        assert s.place_cname


# ---------------------------------------------------------------------------
# 3) 冻结 Event 链：真实字段、ticket UNKNOWN、music_scope 由 classify 裁决
# ---------------------------------------------------------------------------
def test_build_all_produces_events_with_real_fields():
    events = _build_all()
    assert len(events) >= 20          # 16 产品，多场展开
    for ev in events:
        assert ev.source == "wxdjy"
        assert ev.city == "无锡"
        assert ev.event_date and ev.start_time    # showTime 真实给出
        assert ev.venue               # placeCname
        assert ev.event_name
        assert ev.ticket_status == TicketStatus.UNKNOWN   # 不虚构在售态


def test_ticket_status_never_on_sale():
    events = _build_all()
    assert all(ev.ticket_status == TicketStatus.UNKNOWN for ev in events)


def test_same_product_multi_session_each_event():
    # 《垂虹别意·唐寅》(9897100) 12-31 + 01-01 两场 -> 两个事件
    products = wxdjy.parse_billboard(_billboard_text())
    pid = next(p.product_id for p in products if "唐寅" in p.title)
    sess = wxdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, f"shows_{pid}.json"), encoding="utf-8").read())
    evs = [wxdjy.build_event_for(
        next(p for p in products if p.product_id == pid), s) for s in sess]
    dates = {(e.event_date, e.start_time) for e in evs}
    assert len(dates) == len(evs)            # 每场一个 Event，不折叠


# ---------------------------------------------------------------------------
# 4) 诚实边界：国际乐团 title 无曲目证据 -> 不自动 CLASSICAL/VERIFIED
# ---------------------------------------------------------------------------
def test_international_orchestra_without_program_is_honest():
    products = wxdjy.parse_billboard(_billboard_text())
    # 圣彼得堡爱乐（title 含"爱乐/新年音乐会"，均为泛词；无曲目）-> classify 不判 CLASSICAL
    p = next(p for p in products if p.product_id == "10091700")
    sess = wxdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_10091700.json"), encoding="utf-8").read())
    ev = wxdjy.build_event_for(p, sess[0])
    # 时间/场馆/城市均具（真实），但 music_scope 需 classify 证据；无曲目 -> 不推荐
    assert ev.event_date == "2027-01-03"
    assert ev.start_time == "19:30"
    assert ev.venue
    assert not recommend.is_recommendable(ev)   # VERIFIED AND CLASSICAL 未双满足


# ---------------------------------------------------------------------------
# 5) Runner 端到端（隔离，不落正式数据）
# ---------------------------------------------------------------------------
def test_runner_isolated(tmp_path):
    audit = tmp_path / "audit"
    out = tmp_path / "wxdjy.sqlite"
    audit.mkdir()
    r = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "run_wxdjy.py"),
         "--audit-dir", str(audit), "--out", str(out), "--today", "2026-12-18"],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "REBUILD_STATUS=OK" in r.stdout
    assert "EVENTS_RECORDED: 23" in r.stdout
    assert out.exists()
    conn = sqlite3.connect(str(out))
    n = conn.execute("select count(*) from events").fetchone()[0]
    conn.close()
    assert n == 23
    assert not (ROOT and ("M4_S3_CURRENT" in r.stdout))  # 未触碰正式指针
