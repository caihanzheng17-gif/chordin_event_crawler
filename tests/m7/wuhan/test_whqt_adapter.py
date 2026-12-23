"""武汉琴台大剧院/音乐厅 (whqtdjy.polyt.cn / qtconcerthall.polyt.cn) Adapter -> M4 Event 接入测试。

DP/M7-WH-R（2026-12-20）：历史 R1-C 将武汉来源判为「code 1038 需渠道鉴权逆向、发现层阻塞 →
DEFER」。本轮实测证伪：**1038 仅因缺少公开 HTTP header ``Channel`` 触发**（官方公开 JS 明文常量
``Channel:"theatre_pc"``，非签名非逆向）；带正确头即返回 200。武汉琴台与无锡保利 wxdjy 为同一
``/platform-backend`` 体系，本 Adapter 复用 wxdjy 已验证的两层契约（floor-bill-board 发现 +
good/shows 逐场详情）。Frozen 边界不变（build_event/validate/classify/dedup/normalize/recommend）。

诚实证据边界（本模块核心契约，全体测共同保证）：
  * ``showTime`` 直接给出「完整绝对日期 + 开演钟点」（Asia/Shanghai 墙钟）→ ``start_time``
    **真实可得**（可建完整 Event）。但只有 showTime 同时含日期+钟点才建 Event；缺失则留
    发现层，**绝不猜**。
  * ``ticket_status`` 恒 UNKNOWN：保利 ``showStatusName``/``stopSale`` 关系含歧义，**不虚构
    在售态**（即使 status_name 显示"售票中"，
    仍不据此标 ON_SALE——与 wxdjy 先例一致）。
  * ``music_scope`` **只由冻结 ``classify`` 权威裁决**，adapter 绝不自行标 CLASSICAL。冻结词表
    仅收 21 位作曲家。「新年音乐会/交响乐团/爱乐」均属设计上的裸泛词非古典信号 → 多数真实
    交响标题被判 None（NEEDS_CHECK），如实验证记录为已识别的**冻结分类器覆盖局限**（非本轮
    可修，改 classify=Frozen Core），如实 NEEDS_CHECK。
  * 同一 productId 多场（音乐剧连演多日）→ 每场一个 Event。
  * 不跨来源合并：make_event_id 含 source 前缀，source=whqt 与 source=wu 等天然分键。
"""
import os
import sqlite3
import subprocess
import sys

import pytest

from chordins_core.sources import whqt
from chordins_core.pipeline import recommend
from chordins_core.models.event import DataStatus, TicketStatus

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core",
                           "fixtures", "whqt")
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
    return whqt.build_all(billboard_text=_billboard_text(),
                          shows_fetcher=_shows_fetcher)


# ---------------------------------------------------------------------------
# 1) 发现层：floor-bill-board 解析（City-Code 420100，琴台场馆过滤）
# ---------------------------------------------------------------------------
def test_discover_parses_qintai_products_only():
    products = whqt.parse_billboard(_billboard_text())
    # 13 个真实琴台产品（本轮真实采集；City-Code 420100 下非琴台场馆已被过滤）
    assert len(products) == 13
    for p in products:
        assert p.product_id
        assert p.title
        assert "琴台" in p.place_cname              # 只取琴台音乐厅/大剧院
        assert "polyt.cn" in p.source_url
        assert p.discovery_identity() == p.product_id


def test_discover_keeps_original_source_identity():
    products = whqt.parse_billboard(_billboard_text())
    ids = [p.discovery_identity() for p in products]
    assert len(ids) == len(set(ids))
    # 关键古典样本（真实采集）：
    assert "10030600" in ids            # 莫斯科柴可夫斯基
    assert "10138200" in ids            # BBC威尔士
    assert "10105300" in ids            # 汉堡新爱乐
    assert "10123300" in ids            # 格鲁吉亚爱乐
    assert "10044100" in ids            # 2027湖北新年音乐会
    assert "10142500" in ids            # 香港儿童合唱团
    assert "10123000" in ids            # 福星高照
    assert "9409100" in ids             # 维也纳春之声


# ---------------------------------------------------------------------------
# 2) 详情层：showTime -> 完整绝对日期 + 开演钟点
# ---------------------------------------------------------------------------
def test_parse_show_datetime_full():
    assert whqt._parse_show_datetime("2027.01.16 星期六 19:30") == "2027-01-16 19:30"
    assert whqt._parse_show_datetime("2026.12.26 星期六 19:30") == "2026-12-26 19:30"


def test_parse_show_datetime_missing_time_returns_none():
    assert whqt._parse_show_datetime("2027.01.16 星期六") is None   # 无钟点
    assert whqt._parse_show_datetime("待公布") is None
    assert whqt._parse_show_datetime("") is None


def test_shows_parse_concrete_sessions():
    # 莫斯科柴可夫斯基 (10030600) -> 2026-12-26 19:30
    sess = whqt.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_10030600.json"),
             encoding="utf-8").read())
    assert any(s.show_datetime == "2026-12-26 19:30" for s in sess)
    for s in sess:
        assert s.place_cname
        assert s.place_cname  # 武汉琴台音乐厅


# ---------------------------------------------------------------------------
# 3) 冻结 Event 链：真实字段、ticket UNKNOWN、music_scope 由 classify 裁决
# ---------------------------------------------------------------------------
def test_build_all_produces_events_with_real_fields():
    events = _build_all()
    # 8 个有 shows fixture 的产品（音乐剧 9727600 两场）-> 9 事件
    assert len(events) == 9
    for ev in events:
        assert ev.source == "whqt"
        assert ev.city == "武汉"
        assert ev.event_date and ev.start_time     # showTime 真实给出钟点
        assert ev.venue
        assert ev.event_name
        assert ev.ticket_status == TicketStatus.UNKNOWN


def test_ticket_status_never_on_sale():
    events = _build_all()
    assert all(ev.ticket_status == TicketStatus.UNKNOWN for ev in events)


def test_same_product_multi_session_each_event():
    # 音乐剧《#0528》(9727600) 12-25 + 12-26 两场 -> 两个事件
    products = whqt.parse_billboard(_billboard_text())
    pid = next(p.product_id for p in products if "#0528" in p.title)
    sess = whqt.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, f"shows_{pid}.json"),
             encoding="utf-8").read())
    evs = [whqt.build_event_for(
        next(p for p in products if p.product_id == pid), s) for s in sess]
    dates = {(e.event_date, e.start_time) for e in evs}
    assert len(dates) == len(evs) == 2      # 每场一个 Event


# ---------------------------------------------------------------------------
# 4) 分类诚实：music_scope 只由冻结 classify 裁决
# ---------------------------------------------------------------------------
def test_chorus_new_year_concerts_are_classical_verified():
    # 香港儿童合唱团 (10142500) / 福星高照 (10123000)：含"合唱"具体形式词 -> CLASSICAL+VERIFIED
    products = {p.product_id: p for p in whqt.parse_billboard(_billboard_text())}
    for pid in ("10142500", "10123000"):
        sess = whqt.parse_shows_json(
            open(os.path.join(FIXTURE_DIR, f"shows_{pid}.json"),
                 encoding="utf-8").read())
        ev = whqt.build_event_for(products[pid], sess[0])
        assert ev.music_scope == "CLASSICAL"
        assert ev.data_status == DataStatus.VERIFIED
        assert recommend.is_recommendable(ev)


def test_frozen_composer_wordlist_gap_is_honest_need_check():
    # 莫斯科柴可夫斯基 (10030600)：冻结 CLASSICAL_COMPOSERS 仅 21 位、不收录"柴可夫斯基"；
    # 标题含"交响乐团/音乐会"（设计上非古典信号）-> classify 判 None -> 如实 NEEDS_CHECK，
    # 不 recommendable。这是**冻结分类器覆盖局限**（改 classify=Frozen Core 超出本任务边界），
    # adapter 如实记录，绝不自行标 CLASSICAL。
    products = {p.product_id: p for p in whqt.parse_billboard(_billboard_text())}
    sess = whqt.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_10030600.json"),
             encoding="utf-8").read())
    ev = whqt.build_event_for(products["10030600"], sess[0])
    assert ev.event_date == "2026-12-26" and ev.start_time == "19:30"
    assert ev.venue                              # 真实场馆可得
    assert ev.music_scope is None                # 不猜
    assert ev.data_status == DataStatus.NEEDS_CHECK
    assert not recommend.is_recommendable(ev)


def test_musical_is_non_classical():
    # 音乐剧《#0528》(9727600)：MUSICAL_WORDS 硬覆盖 -> NON_CLASSICAL（即使含古典元素）
    products = {p.product_id: p for p in whqt.parse_billboard(_billboard_text())}
    sess = whqt.parse_shows_json(
        open(os.path.join(FIXTURE_DIR, "shows_9727600.json"),
             encoding="utf-8").read())
    ev = whqt.build_event_for(products["9727600"], sess[0])
    assert ev.music_scope == "NON_CLASSICAL"


# ---------------------------------------------------------------------------
# 5) Runner 端到端（隔离，不落正式数据）
# ---------------------------------------------------------------------------
def test_runner_isolated(tmp_path):
    audit = tmp_path / "audit"
    out = tmp_path / "whqt.sqlite"
    audit.mkdir()
    r = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "run_whqt.py"),
         "--audit-dir", str(audit), "--out", str(out), "--today", TODAY],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "REBUILD_STATUS=OK" in r.stdout
    assert "EVENTS_RECORDED: 9" in r.stdout
    assert out.exists()
    conn = sqlite3.connect(str(out))
    n = conn.execute("select count(*) from events").fetchone()[0]
    conn.close()
    assert n == 9
    assert "M4_S3_CURRENT" not in r.stdout      # 未触碰正式指针
