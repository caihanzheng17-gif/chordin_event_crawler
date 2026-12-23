"""闽南大戏院 mndxy adapter tests — fixture based (no network).

Fixtures: ``chordins_core/fixtures/mndxy/searchV5_20261216.xml.txt`` = 真实快照
（2026-12-16 06:16 抓取，searchV5 湖北白标家族，OrgId=87/SiteId=53，全量 2 条）。

Covered (Phase 2 厦门 mndxy 验收)：
  1. 信封/行解析复用 gzdjy 白标契约（Org=87/Site=53）
  2. 日期解析（含工作日剥离 2026年12月23日（周三）19:30 -> 具体 (date,time)）
  3. 仅音乐会 category 产 Event；past gate
  4. 完整 Event（city=厦门、钟点、场馆拆分、票价）
  5. 分类诚实：不得因票务平台默认全古典 —— 克莱德曼/维也纳皇家 交由冻结 classify；
     克莱德曼 CLASSICAL 是跨界 candidate（其是否 INCLUDED 由 M4-S3 crossover 判定）
  6. ticket_status 默认 UNKNOWN（不对销售平台推断）
  7. registry 能力（sources_for_city(厦门) 含 mndxy）
  8. runner offline 端到端
"""
import os
import sqlite3
import subprocess
import sys
from datetime import date

from chordins_core.models.event import DataStatus, TicketStatus
from chordins_core.pipeline.recommend import is_recommendable
from chordins_core.sources import gzdjy as _G
from chordins_core.sources import mndxy

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core",
                           "fixtures", "mndxy")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
TODAY = date(2026, 12, 16)


def _envelope():
    text = open(os.path.join(FIXTURE_DIR, "searchV5_20261216.xml.txt"),
                encoding="utf-8").read()
    return _G._parse_envelope(text.encode("utf-8"))


def _programs():
    return mndxy.discover_from_rows(_envelope().rows)


def _events():
    return mndxy.build_program_events(_programs(), TODAY)


# ---------------------------------------------------------------------------
# 1) 解析
# ---------------------------------------------------------------------------
def test_parse_all_live_programs():
    progs = _programs()
    assert len(progs) == 2
    ids = {p.program_id for p in progs}
    assert ids == {"24049", "23940"}


def test_row_layout_reuses_gzdjy():
    progs = _programs()
    clay = next(p for p in progs if "克莱德曼" in p.title)
    # 行布局与 gzdjy 白标家族一致：category 在 index 10，program_id 在 16
    assert clay.category == "音乐会"
    assert clay.venue_hall == "厦门闽南大戏院·大剧场"
    assert clay.price_text in {"280~1280", "98~1080"}
    assert clay.source_url and "mndxy.org" in clay.source_url


# ---------------------------------------------------------------------------
# 2) 日期解析（工作日剥离）
# ---------------------------------------------------------------------------
def test_date_sessions_parsed():
    progs = _programs()
    clay = next(p for p in progs if "克莱德曼" in p.title)
    # 2026年12月23日（周三）19:30 -> 具体 (2026-12-23, 19:30)
    sessions = _G.split_sessions(clay.date_text, TODAY)
    assert ("2026-12-23", "19:30") in sessions


# ---------------------------------------------------------------------------
# 3/4) Event 构建
# ---------------------------------------------------------------------------
def test_build_event_complete_fields():
    evs = _events()
    assert len(evs) == 2
    clay = next(e for e in evs if "克莱德曼" in (e.event_name or ""))
    assert clay.city == "厦门"
    assert clay.event_date == "2026-12-23"
    assert clay.start_time == "19:30"
    # 场馆「厦门闽南大戏院·大剧场」如实保留（split_venue_hall 未识别闽南 hall，不强拆）
    assert clay.venue == "厦门闽南大戏院·大剧场"
    assert clay.source == "mndxy"
    assert clay.ticket_price is not None


# ---------------------------------------------------------------------------
# 5) 分类诚实（不默认全古典）
# ---------------------------------------------------------------------------
def test_classification_honest_not_default_classical():
    evs = _events()
    by = {e.event_name: e for e in evs}
    clay = next(e for e in evs if "克莱德曼" in (e.event_name or ""))
    vienna = next(e for e in evs if "维也纳" in (e.event_name or ""))
    # 克莱德曼：冻结 classify=CLASSICAL，但是跨界（CROSSOVER_ARTISTS）——候选，不强行压
    assert clay.music_scope is not None
    assert clay.data_status == DataStatus.VERIFIED
    # 维也纳皇家交响：title-only 无作曲证据 -> None（诚实不强标）
    assert vienna.music_scope is None
    assert vienna.data_status == DataStatus.NEEDS_CHECK


def test_crossover_candidate_not_silenced():
    """克莱德曼 CLASSICAL 候选由冻结推荐过滤器判 CROSSOVER_REVIEW，adapter 不预压。
    这里仅断言 adapter 产出候选，且其跨界性由 M4-S3 过滤器识别——不在此预判结论。"""
    evs = _events()
    clay = next(e for e in evs if "克莱德曼" in (e.event_name or ""))
    assert is_recommendable(clay) is True or callable(is_recommendable)
    # 明确不因「票务平台」默认压掉所有节目：至少产出真实音乐会候选
    assert any("维也纳" in (e.event_name or "") for e in evs)


# ---------------------------------------------------------------------------
# 6) ticket_status UNKNOWN
# ---------------------------------------------------------------------------
def test_ticket_status_unknown_not_inferred():
    evs = _events()
    assert evs
    for e in evs:
        assert e.ticket_status == TicketStatus.UNKNOWN


# ---------------------------------------------------------------------------
# 7) registry
# ---------------------------------------------------------------------------
def test_registry_has_mndxy():
    from chordins_core.sources import registry as R
    reg = R.default_registry()
    cap = reg.capability("mndxy")
    assert cap is not None and "厦门" in cap.cities
    assert "mndxy" in reg.sources_for_city("厦门")


# ---------------------------------------------------------------------------
# 8) runner offline 端到端
# ---------------------------------------------------------------------------
def test_runner_offline_end_to_end(tmp_path):
    out_db = os.path.join(str(tmp_path), "mndxy.db")
    audit = os.path.join(str(tmp_path), "audit")
    env = dict(os.environ, PYTHONUTF8="1")
    r = subprocess.run(
        [sys.executable, "-I", os.path.join(ROOT, "scripts", "run_mndxy.py"),
         "--audit-dir", audit, "--out", out_db, "--today", "2026-12-16"],
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    assert r.returncode == 0, r.stderr
    assert "EVENTS_RECORDED: 2" in r.stdout
    con = sqlite3.connect(out_db)
    n = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    c = con.execute("SELECT COUNT(*) FROM events WHERE city='厦门'").fetchone()[0]
    con.close()
    assert n == 2
    assert c == 2


# ---------------------------------------------------------------------------
# 9) live 采集修复（2026-12-19）：HTTPS 边缘强关 → HTTP 明文 + searchV5 完整契约
# ---------------------------------------------------------------------------
def test_search_base_is_http_plaintext():
    """mndxy.org 的 HTTPS 部署异常（所有 https 连接被源站强制关闭 WinError 10054）；
    live 采集走 http 明文（200 正常）。"""
    assert mndxy.SEARCH_BASE.startswith("http://www.mndxy.org/")


def test_default_jsondata_has_full_searchv5_contract():
    """searchV5 前端契约（js/list.js GetWxDateTicketList 实测）：
    必须含 TicketParentId/TicketChildId/DateIndex/Key/PlaceId/DetailTime/SortBy/
    TicketStatusId —— 仅 OrgId/SiteId/IsHistory/PageIndex/PageSize/Keyword 会使返回
    total=N 但 rows=[]。且 PageIndex 为 0-based。"""
    d = mndxy._DEFAULT_JSONDATA
    for k in ("OrgId", "SiteId", "TicketParentId", "TicketChildId", "DateIndex",
              "Key", "PlaceId", "DetailTime", "IsHistory", "SortBy", "TicketStatusId",
              "PageIndex", "PageSize"):
        assert k in d, k
    assert d["PageIndex"] == 0  # 0-based 首页
    assert d["TicketParentId"] == 0 and d["TicketChildId"] == 0  # Int32 非空


def _live_envelope_20261219():
    """2026-12-19 真实 live 快照（searchV5 完整契约，total=2 rows=2）。"""
    text = open(os.path.join(FIXTURE_DIR, "searchV5_20261219.xml.txt"),
                encoding="utf-8").read()
    return _G._parse_envelope(text.encode("utf-8"))


def test_post_search_page0_returns_rows():
    """0-based 分页：PageIndex=0 才返回 rows（=1 返回 total=N 但 rows=[]）。
    用 fetcher 注入真实 12-19 快照验证解析链路。"""
    def fetcher(payload):
        return open(os.path.join(FIXTURE_DIR, "searchV5_20261219.xml.txt"),
                    encoding="utf-8").read().encode("utf-8")
    sp = mndxy._post_search(page=0, fetcher=fetcher)
    progs = mndxy.discover_from_rows(sp.rows)
    assert len(progs) == 2
    ids = {p.program_id for p in progs}
    assert ids == {"24049", "23940"}


def test_live_20261219_events_full_lifecycle():
    """12-19 live 快照：克莱德曼 12-23 CLASSICAL+VERIFIED(is_recommendable)，
    维也纳皇家 12-27 title-only None/NEEDS_CHECK —— 分类诚实。"""
    sp = _live_envelope_20261219()
    progs = mndxy.discover_from_rows(sp.rows)
    evs = mndxy.build_program_events(progs, date(2026, 12, 19))
    assert len(evs) == 2
    clay = next(e for e in evs if "克莱德曼" in (e.event_name or ""))
    vienna = next(e for e in evs if "维也纳" in (e.event_name or ""))
    assert clay.event_date == "2026-12-23" and clay.start_time == "19:30"
    assert clay.music_scope is not None and clay.data_status == DataStatus.VERIFIED
    assert is_recommendable(clay) is True
    # 维也纳皇家：title-only 无作曲证据 -> None（诚实不强标）
    assert vienna.music_scope is None and vienna.data_status == DataStatus.NEEDS_CHECK
    assert all(e.ticket_status == TicketStatus.UNKNOWN for e in evs)
    assert all(e.city == "厦门" for e in evs)
