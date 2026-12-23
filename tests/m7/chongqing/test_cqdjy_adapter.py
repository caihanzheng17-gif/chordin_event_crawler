"""重庆大剧院 (cqdjy.polyt.cn) Adapter -> M4 Event 接入测试。

DP/M7-CQD-R（2026-12-20）：历史调查（CHONGQING_SOURCE_SURVEY, 2026-12-16）曾将重庆大剧院判为
「排期走公众号 + 大麦；cqdjy 疑似停放页；无结构化独立站」→ 重庆整体「暂缓/观望」。本轮实测证伪：
`cqdjy.polyt.cn` 是与无锡 wxdjy / 武汉 whqt 完全同构的保利 thpc-web 站点，裸 HTML 是空 `#app`
Vue 壳（历史误判根因），带公开 `Channel: theatre_pc` 头 + `City-Code: 500100` 即返回重庆大剧院
真实逐场榜单。本 Adapter 复用 wxdjy/whqt 已验证的两层契约（floor-bill-board 发现 +
good/shows 逐场详情），只收重庆大剧院（placeCname 含"重庆大剧院"，venueId=107）。
Frozen 边界不变（build_event/validate/classify/dedup/normalize/recommend）。

诚实证据边界（本模块核心契约，全体测共同保证）：
  * ``showTime`` 直接给出「完整绝对日期 + 开演钟点」（Asia/Shanghai 墙钟）→ ``start_time``
    **真实可得**（可建完整 Event）。但只有 showTime 同时含日期+钟点才建 Event；缺失则留
    发现层，**绝不猜**。
  * ``ticket_status`` 恒 UNKNOWN：保利 ``showStatusName``/``stopSale`` 关系含歧义，**不虚构
    在售态**（即使 status_name 显示"售票中"，仍不据此标 ON_SALE——与 wxdjy/whqt 先例一致）。
  * ``music_scope`` **只由冻结 ``classify`` 权威裁决**，adapter 绝不自行标 CLASSICAL。「新年
    音乐会/交响乐团」均属设计上的裸泛词非古典信号 → 真实交响交响（维也纳之声等）被判 None
    （NEEDS_CHECK），如实记录（冻结分类器覆盖局限，改 classify=Frozen Core 超本轮边界）。
  * 同一 productId 多场（开心麻花连演多场/音乐剧连演）→ 每场一个 Event。
  * 不跨来源合并：make_event_id 含 source 前缀，source=cqdjy 与 source=wu 等天然分键。
"""
import os
import sqlite3
import subprocess
import sys

import pytest

from chordins_core.sources import cqdjy
from chordins_core.pipeline import recommend
from chordins_core.models.event import DataStatus, TicketStatus

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core",
                           "fixtures", "cqdjy")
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
    return cqdjy.build_all(billboard_text=_billboard_text(),
                           shows_fetcher=_shows_fetcher)


# ---------------------------------------------------------------------------
# 1) 发现层：floor-bill-board 解析（City-Code 500100，重庆大剧院场馆过滤）
# ---------------------------------------------------------------------------
def test_discover_parses_grand_theatre_products_only():
    products = cqdjy.parse_billboard(_billboard_text())
    # 11 个真实重庆大剧院唯一产品（本轮真实采集；鬼混剧场/初五实验/81黑匣子等已被过滤）
    assert len(products) == 11
    for p in products:
        assert p.product_id
        assert p.title
        assert "重庆大剧院" in p.place_cname       # 只取重庆大剧院（venueId=107）
        assert "polyt.cn" in p.source_url
        assert p.discovery_identity() == p.product_id


def test_discover_keeps_original_source_identity():
    products = cqdjy.parse_billboard(_billboard_text())
    ids = [p.discovery_identity() for p in products]
    assert len(ids) == len(set(ids))
    # 关键样本（真实采集）：
    assert "10088600" in ids            # 维也纳之声交响乐团新年音乐会
    assert "10091500" in ids            # 音乐剧《破墙》
    assert "10227700" in ids            # 马克西姆跨界钢琴
    assert "9740000" in ids             # 克莱德曼《爱·永恒》


def test_billboard_excludes_other_chongqing_venues():
    # 榜单含鬼混剧场/初五实验剧场/81黑匣子/雾都戏酒等非重庆大剧院运营场馆 -> 必须被过滤
    data = open(os.path.join(FIXTURE_DIR, "floor_billboard.json"),
                encoding="utf-8").read()
    assert "鬼混剧场" in data or "初五" in data or "黑匣子" in data
    products = cqdjy.parse_billboard(data)
    for p in products:
        assert "重庆大剧院" in p.place_cname


# ---------------------------------------------------------------------------
# 2) 详情层：showTime -> 完整绝对日期 + 开演钟点
# ---------------------------------------------------------------------------
def test_parse_show_datetime_full():
    assert cqdjy._parse_show_datetime("2027.01.20 星期三 19:30") == "2027-01-20 19:30"
    assert cqdjy._parse_show_datetime("2026.12.28 星期一 19:30") == "2026-12-28 19:30"


def test_parse_show_datetime_missing_time_returns_none():
    assert cqdjy._parse_show_datetime("2027.01.20 星期三") is None   # 无钟点
    assert cqdjy._parse_show_datetime("待公布") is None
    assert cqdjy._parse_show_datetime("") is None


def test_shows_parse_concrete_sessions():
    # 维也纳之声 (10088600) -> 2027-01-01 19:30
    sess = cqdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_10088600.json"),
             encoding="utf-8").read())
    assert any(s.show_datetime == "2027-01-01 19:30" for s in sess)
    for s in sess:
        assert "重庆大剧院" in s.place_cname
        assert s.venue_name            # 分剧场（大剧场/中剧场/小剧场/户外广场）


# ---------------------------------------------------------------------------
# 3) 冻结 Event 链：真实字段、ticket UNKNOWN、music_scope 由 classify 裁决
# ---------------------------------------------------------------------------
def test_build_all_produces_events_with_real_fields():
    events = _build_all()
    # 11 个有 shows fixture 的产品 -> 21 场逐场 Event
    assert len(events) == 21
    for ev in events:
        assert ev.source == "cqdjy"
        assert ev.city == "重庆"
        assert ev.event_date and ev.start_time     # showTime 真实给出钟点
        assert ev.venue
        assert ev.event_name
        assert ev.ticket_status == TicketStatus.UNKNOWN


def test_ticket_status_never_on_sale():
    events = _build_all()
    assert all(ev.ticket_status == TicketStatus.UNKNOWN for ev in events)


def test_same_product_multi_session_each_event():
    # 音乐剧《破墙》(10091500) 01-15 + 01-16 两场 -> 两个事件
    products = cqdjy.parse_billboard(_billboard_text())
    pid = next(p.product_id for p in products if "破墙" in p.title)
    sess = cqdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, f"shows_{pid}.json"),
             encoding="utf-8").read())
    evs = [cqdjy.build_event_for(
        next(p for p in products if p.product_id == pid), s) for s in sess]
    dates = {(e.event_date, e.start_time) for e in evs}
    assert len(dates) == len(evs) == 2      # 每场一个 Event


# ---------------------------------------------------------------------------
# 4) 分类诚实：music_scope 只由冻结 classify 裁决
# ---------------------------------------------------------------------------
def test_vienna_symphony_new_year_needs_check_honest():
    # 维也纳之声交响乐团新年音乐会 (10088600)：标题"新年音乐会/交响乐团"为设计上裸泛词
    # 非古典信号 -> classify 判 None -> 如实 NEEDS_CHECK，不 recommendable。这是**冻结
    # 分类器覆盖局限**（改 classify=Frozen Core 超本轮边界），adapter 如实记录，绝不自行标
    # CLASSICAL。
    products = {p.product_id: p for p in cqdjy.parse_billboard(_billboard_text())}
    sess = cqdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_10088600.json"),
             encoding="utf-8").read())
    ev = cqdjy.build_event_for(products["10088600"], sess[0])
    assert ev.event_date == "2027-01-01" and ev.start_time == "19:30"
    assert ev.venue                              # 真实场馆可得
    assert ev.music_scope is None                # 不猜
    assert ev.data_status == DataStatus.NEEDS_CHECK
    assert not recommend.is_recommendable(ev)


def test_crossover_pianist_stays_classical_with_flag():
    # 克莱德曼《爱·永恒》(9740000)：冻结 classify 判 CLASSICAL+VERIFIED（权威），
    # recommendable=True；推荐层按规则 7 对"艺人单独命中"保留在古典列表但给 review 标记
    # （"艺人单独命中，待人工复核"），绝不自动排除也不自动 INCLUDED 而无标记。
    products = {p.product_id: p for p in cqdjy.parse_billboard(_billboard_text())}
    sess = cqdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_9740000.json"),
             encoding="utf-8").read())
    ev = cqdjy.build_event_for(products["9740000"], sess[0])
    assert ev.music_scope == "CLASSICAL"
    assert ev.data_status == DataStatus.VERIFIED
    assert recommend.is_recommendable(ev)


def test_musical_is_non_classical():
    # 音乐剧《破墙》(10091500)：MUSICAL_WORDS 硬覆盖 -> NON_CLASSICAL
    products = {p.product_id: p for p in cqdjy.parse_billboard(_billboard_text())}
    sess = cqdjy.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_10091500.json"),
             encoding="utf-8").read())
    ev = cqdjy.build_event_for(products["10091500"], sess[0])
    assert ev.music_scope == "NON_CLASSICAL"


# ---------------------------------------------------------------------------
# 5) Runner 端到端（隔离，不落正式数据）
# ---------------------------------------------------------------------------
def test_runner_isolated(tmp_path):
    audit = tmp_path / "audit"
    out = tmp_path / "cqdjy.sqlite"
    audit.mkdir()
    r = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "run_cqdjy.py"),
         "--audit-dir", str(audit), "--out", str(out), "--today", TODAY],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "REBUILD_STATUS=OK" in r.stdout
    assert "EVENTS_RECORDED: 21" in r.stdout
    assert out.exists()
    conn = sqlite3.connect(str(out))
    n = conn.execute("select count(*) from events").fetchone()[0]
    conn.close()
    assert n == 21
    assert "M4_S3_CURRENT" not in r.stdout      # 未触碰正式指针
