"""温州大剧院 (wzdjy.polyt.cn, 保利 platform-backend) Adapter -> M4 Event 接入测试。

M7-NCW-Z-R（2026-12-20）：历史调查（阶段2-4的新城市调查）曾判温州「暂缓」。本轮实测证伪：
`wzdjy.polyt.cn` 是与无锡 wxdjy / 武汉 whqt / 重庆 cqdjy 完全同构的保利 thpc-web 站点，带公开
`Channel: theatre_pc` 头 + `City-Code: 330300` 即返回温州大剧院真实逐场榜单（榜单夹带杭州/宁波
等邻市项目，本 Adapter 严格按 cityName==温州 且 placeCname 含"温州大剧院"过滤）。复用
floor-bill-board 发现 + good/shows 逐场详情契约。Frozen 边界不变（build_event/validate/
classify/dedup/normalize/recommend）。

诚实证据边界（本模块核心契约，全体测共同保证）：
  * 榜单含其他城市项目（杭州瓜马世界/蜂巢剧场、宁波罗城剧场）以及温州本地非温州大剧院场馆
    （吴家老宅庭院剧场）→ **必须全部过滤**，不允许把其他城市/其他场馆场次归入温州大剧院。
  * ``showTime`` 直接给出「完整绝对日期 + 开演钟点」（Asia/Shanghai 墙钟）→ ``start_time``
    **真实可得**（可建完整 Event）。只有 showTime 同时含日期+钟点才建 Event；缺失则留
    发现层，**绝不猜**。
  * ``ticket_status`` 恒 UNKNOWN：保利 ``showStatusName``/``stopSale`` 关系含歧义，**不虚构
    在售态**（即使 status_name 显示"售票中"，仍不据此标 ON_SALE——与 cqdjy/wxdjy/whqt 先例一致）。
  * ``music_scope`` **只由冻结 ``classify`` 权威裁决**，adapter 绝不自行标 CLASSICAL。「新年
    音乐会/交响乐团/芭蕾舞团/舞剧」等属设计上的裸泛词非古典信号 → 真实交响（维也纳皇家、
    格鲁吉亚国家爱乐）被判 None（NEEDS_CHECK）、芭蕾/舞剧被判 None —— 如实记录（冻结分类器
    覆盖局限，改 classify=Frozen Core 超本轮边界）。《肖邦全集I》因含"肖邦"被冻结 classify 判
    CLASSICAL+VERIFIED。
  * 同一 productId 多场（音乐剧《花夜前行·千面》）→ 每场一个 Event。
  * 不跨来源合并：make_event_id 含 source 前缀，source=wzdjy 与其他来源天然分键。
"""
import os
import sqlite3
import subprocess
import sys

import pytest

from chordins_core.sources import wzdjy
from chordins_core.pipeline import recommend
from chordins_core.models.event import DataStatus, TicketStatus

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core",
                           "fixtures", "wzdjy")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
TODAY = "2026-12-20"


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
    return wzdjy.build_all(billboard_text=_billboard_text(),
                           shows_fetcher=_shows_fetcher)


# ---------------------------------------------------------------------------
# 1) 发现层：floor-bill-board 解析（City-Code 330300，温州大剧院场馆过滤）
# ---------------------------------------------------------------------------
def test_discover_parses_grand_theatre_products_only():
    products = wzdjy.parse_billboard(_billboard_text())
    # 10 个真实温州大剧院唯一产品（本轮真实采集；吴家老宅庭院剧场/杭州/宁波等已被过滤）
    assert len(products) == 10
    for p in products:
        assert p.product_id
        assert p.title
        assert "温州大剧院" in p.place_cname       # 只取温州大剧院运营场馆
        assert "polyt.cn" in p.source_url
        assert p.discovery_identity() == p.product_id


def test_discover_keeps_original_source_identity():
    products = wzdjy.parse_billboard(_billboard_text())
    ids = [p.discovery_identity() for p in products]
    assert len(ids) == len(set(ids))
    # 关键样本（真实采集）：
    assert "10135700" in ids            # 格鲁吉亚国家爱乐乐团新年音乐会
    assert "9913700" in ids             # 维也纳皇家交响乐团2027新年音乐会
    assert "10177400" in ids            # 《肖邦全集I：溯源》
    assert "9949600" in ids             # 音乐剧《花夜前行·千面》


def test_billboard_excludes_other_cities_and_other_wenzhou_venues():
    # 榜单夹带杭州（瓜马世界/蜂巢剧场）、宁波（罗城剧场）以及温州本地非温州大剧院场馆
    # （吴家老宅庭院剧场） -> 必须全部过滤
    data = _billboard_text()
    products = wzdjy.parse_billboard(data)
    for p in products:
        assert p.place_cname == "温州大剧院" or "温州大剧院" in p.place_cname
    # 明确断言：吴家老宅庭院剧场与杭州/宁波条目不在结果中
    pids = [p.product_id for p in products]
    assert "23830210901" not in pids     # 温州丨吴家老宅（非温州大剧院运营）
    assert not any("50309702" in pid for pid in pids)   # 杭州瓜马世界
    assert not any("45986402" in pid for pid in pids)   # 宁波罗城剧场


# ---------------------------------------------------------------------------
# 2) 详情层：showTime -> 完整绝对日期 + 开演钟点
# ---------------------------------------------------------------------------
def test_parse_show_datetime_full():
    assert wzdjy._parse_show_datetime("2027.01.02 星期六 19:30") == "2027-01-02 19:30"
    assert wzdjy._parse_show_datetime("2026.12.28 星期一 19:30") == "2026-12-28 19:30"
    assert wzdjy._parse_show_datetime("2027.02.20 星期六 16:00") == "2027-02-20 16:00"


def test_parse_show_datetime_missing_time_returns_none():
    assert wzdjy._parse_show_datetime("2027.01.02 星期六") is None   # 无钟点
    assert wzdjy._parse_show_datetime("待公布") is None
    assert wzdjy._parse_show_datetime("") is None


def test_shows_parse_concrete_sessions():
    # 格鲁吉亚国家爱乐 (10135700) -> 2027-01-02 19:30，歌剧厅
    sess = wzdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_10135700.json"),
             encoding="utf-8").read())
    assert any(s.show_datetime == "2027-01-02 19:30" for s in sess)
    for s in sess:
        assert "温州大剧院" in s.place_cname
        assert s.venue_name            # 分剧厅（歌剧厅/音乐厅）


# ---------------------------------------------------------------------------
# 3) 冻结 Event 链：真实字段、ticket UNKNOWN、music_scope 由 classify 裁决
# ---------------------------------------------------------------------------
def test_build_all_produces_events_with_real_fields():
    events = _build_all()
    # 10 个有 shows fixture 的产品；音乐剧《花夜前行·千面》(9949600) 连演 12-25 + 12-26 两场
    # -> 10 产品 / 11 场逐场 Event
    assert len(events) == 11
    for ev in events:
        assert ev.source == "wzdjy"
        assert ev.city == "温州"
        assert ev.event_date and ev.start_time     # showTime 真实给出钟点
        assert ev.venue
        assert ev.event_name
        assert ev.ticket_status == TicketStatus.UNKNOWN


def test_ticket_status_never_on_sale():
    events = _build_all()
    assert all(ev.ticket_status == TicketStatus.UNKNOWN for ev in events)


def test_same_product_multi_session_each_event():
    # 音乐剧《花夜前行·千面》(9949600) 12-25 + 12-26 两场 -> 两个事件
    products = wzdjy.parse_billboard(_billboard_text())
    pid = next(p.product_id for p in products if "花夜前行" in p.title)
    sess = wzdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, f"shows_{pid}.json"),
             encoding="utf-8").read())
    evs = [wzdjy.build_event_for(
        next(p for p in products if p.product_id == pid), s) for s in sess]
    dates = {(e.event_date, e.start_time) for e in evs}
    assert len(dates) == len(evs) == 2      # 每场一个 Event


# ---------------------------------------------------------------------------
# 4) 分类诚实：music_scope 只由冻结 classify 裁决（Adapter 绝不自行标 CLASSICAL）
# ---------------------------------------------------------------------------
def test_vienna_symphony_new_year_needs_check_honest():
    # 维也纳皇家交响乐团2027新年音乐会 (9913700)：标题"新年音乐会/交响乐团"为设计上裸泛词
    # 非古典信号 -> classify 判 None -> 如实 NEEDS_CHECK，不 recommendable。这是**冻结
    # 分类器覆盖局限**（改 classify=Frozen Core 超本轮边界），adapter 如实记录。
    products = {p.product_id: p for p in wzdjy.parse_billboard(_billboard_text())}
    sess = wzdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_9913700.json"),
             encoding="utf-8").read())
    ev = wzdjy.build_event_for(products["9913700"], sess[0])
    assert ev.event_date == "2026-12-28" and ev.start_time == "19:30"
    assert ev.venue                              # 真实场馆可得
    assert ev.music_scope is None                # 不猜
    assert ev.data_status == DataStatus.NEEDS_CHECK
    assert not recommend.is_recommendable(ev)


def test_georgian_new_year_needs_check_honest():
    # 格鲁吉亚国家爱乐乐团新年音乐会 (10135700)：同样裸泛词"新年音乐会" -> None/NEEDS_CHECK
    products = {p.product_id: p for p in wzdjy.parse_billboard(_billboard_text())}
    sess = wzdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_10135700.json"),
             encoding="utf-8").read())
    ev = wzdjy.build_event_for(products["10135700"], sess[0])
    assert ev.event_date == "2027-01-02" and ev.start_time == "19:30"
    assert ev.music_scope is None
    assert ev.data_status == DataStatus.NEEDS_CHECK
    assert not recommend.is_recommendable(ev)


def test_chopin_recital_classical_honest():
    # 【租场代售】《肖邦全集I：溯源》(10177400)：标题含"肖邦"（冻结 CLASSICAL_COMPOSERS）
    # -> classify 判 CLASSICAL+VERIFIED（权威），recommendable=True。
    products = {p.product_id: p for p in wzdjy.parse_billboard(_billboard_text())}
    sess = wzdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_10177400.json"),
             encoding="utf-8").read())
    ev = wzdjy.build_event_for(products["10177400"], sess[0])
    assert ev.event_date == "2027-01-15" and ev.start_time == "19:30"
    assert ev.music_scope == "CLASSICAL"
    assert ev.data_status == DataStatus.VERIFIED
    assert recommend.is_recommendable(ev)


def test_musical_is_non_classical():
    # 音乐剧《花夜前行·千面》(9949600)：MUSICAL_WORDS 硬覆盖 -> NON_CLASSICAL
    products = {p.product_id: p for p in wzdjy.parse_billboard(_billboard_text())}
    sess = wzdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_9949600.json"),
             encoding="utf-8").read())
    ev = wzdjy.build_event_for(products["9949600"], sess[0])
    assert ev.music_scope == "NON_CLASSICAL"


def test_ballet_and_dance_not_auto_classical():
    # 芭蕾/舞剧/电影金曲音乐会（天鹅湖/巴黎圣母院/爱乐之城）非裸古典信号 -> classify 如实判
    # None 或 NON_CLASSICAL，**绝不自动标 CLASSICAL**（adapter 无古典裁决权）。
    products = {p.product_id: p for p in wzdjy.parse_billboard(_billboard_text())}
    for pid in ["10093900", "10031500"]:
        sess = wzdjy.parse_shows_json(
            open(os.path.join(FIXTURE_DIR, f"shows_{pid}.json"),
                 encoding="utf-8").read())
        ev = wzdjy.build_event_for(products[pid], sess[0])
        assert ev.music_scope in (None, "NON_CLASSICAL")
        assert ev.music_scope != "CLASSICAL"


# ---------------------------------------------------------------------------
# 5) Runner 端到端（隔离，不落正式数据）
# ---------------------------------------------------------------------------
def test_runner_isolated(tmp_path):
    audit = tmp_path / "audit"
    out = tmp_path / "wzdjy.sqlite"
    audit.mkdir()
    r = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "run_wzdjy.py"),
         "--audit-dir", str(audit), "--out", str(out), "--today", TODAY],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "REBUILD_STATUS=OK" in r.stdout
    assert "EVENTS_RECORDED: 11" in r.stdout
    assert out.exists()
    conn = sqlite3.connect(str(out))
    n = conn.execute("select count(*) from events").fetchone()[0]
    conn.close()
    assert n == 11
    assert "M4_S3_CURRENT" not in r.stdout      # 未触碰正式指针
