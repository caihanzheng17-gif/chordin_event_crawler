"""BJ-SH-S5-2 — 北京音乐厅 single-source end-to-end runtime chain, offline E2E.

Drives ``scripts/run_beijing_music_hall.py`` through the real ``main()`` against
the unchanged frozen ``sources.beijing_music_hall`` / ``pipeline.audit_log`` /
``pipeline.sqlite_store``.  Fully offline: the only network seam
``beijing_music_hall.fetch_list`` is monkeypatched to return the 3 real fixture
payloads.  No real network, dedicated tmp audit dirs + tmp SQLite, no existing
fixture or test is modified.

Covers:
  1. 正常运行完整链路 (full run through main())
  2. VERIFIED + CLASSICAL + recommendable
  3. ticket_price 票价保留
  4. audit log 记录完整
  5. 跨月窗口正确请求月份，包括跨年边界
  6. 采集失败 -> State A full_failure
  7. append_event 失败 -> State B abort_close, 不投影部分事件
"""
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest

# scripts/ is at the repo root, two levels above this test file.
SCRIPTS_DIR = Path(__file__).parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR / 'm6' / 'beijing'))
import run_beijing_music_hall as runner  # noqa: E402
from run_beijing_music_hall import _months_in_window  # noqa: E402

from chordins_core.sources import beijing_music_hall as bmh  # noqa: E402
from chordins_core.models.event import Event  # noqa: E402
from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import recommend  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402

_PKG_ROOT = Path(__file__).parents[3]   # chordin_event_crawler/chordin_event_crawler
_FIXTURES = _PKG_ROOT / "chordins_core" / "fixtures" / "beijing_music_hall"
_EMPTY = {"code": 200, "data": []}

_TODAY = date(2026, 11, 1)   # keeps the single 2026-11 fixture event; window Jan->Dec


def _load(name: str) -> dict:
    with open(_FIXTURES / name, encoding="utf-8") as f:
        return json.load(f)


def _monkey_fetch_list(monkeypatch, mapping):
    """Return a fetcher stub; records requested months. ``mapping: {yyyyMM: payload}``."""
    calls = []

    def fake_fetch_list(yyyy_mm):
        calls.append(yyyy_mm)
        return mapping.get(yyyy_mm, _EMPTY)

    monkeypatch.setattr(bmh, "fetch_list", fake_fetch_list)
    return calls


def _run(tmp_path, monkeypatch, today=_TODAY, mapping=None):
    """Run main() offline; returns (rc, audit_dir, out_db, calls)."""
    if mapping is None:
        mapping = {"2026-11": _load("list_2026_11.json")}
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    calls = _monkey_fetch_list(monkeypatch, mapping)
    rc = runner.main(["--audit-dir", str(audit), "--out", str(out),
                      "--today", today.isoformat()])
    return rc, audit, out, calls


def _replay_ok(ndjson):
    return audit_log.replay(ndjson)


# ---------------------------------------------------------------------------
# 1. 正常运行完整链路
# ---------------------------------------------------------------------------

def test_full_run_cli(tmp_path, monkeypatch):
    rc, audit, out, calls = _run(tmp_path, monkeypatch)
    assert rc == 0

    ndjsons = sorted(audit.glob("*.ndjson"))
    assert len(ndjsons) == 1
    rows = [json.loads(l) for l in ndjsons[0].read_text(encoding="utf-8").splitlines()]
    event_rows = [r for r in rows if r["type"] == "event"]
    # one recommendable Nov event survived build_events past-date gate
    assert len(event_rows) == 1
    assert event_rows[0]["run_id"] == rows[0]["run_id"]

    conn = sqlite3.connect(str(out))
    runs = conn.execute("SELECT COUNT(*) FROM crawl_runs").fetchone()[0]
    obs = conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
    evs = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    conn.close()
    assert (runs, obs, evs) == (1, 1, 1)


# ---------------------------------------------------------------------------
# 2. VERIFIED + CLASSICAL + recommendable
# ---------------------------------------------------------------------------

def test_verified_classical_recommendable(tmp_path, monkeypatch):
    _, audit, out, _ = _run(tmp_path, monkeypatch)
    conn = sqlite3.connect(str(out))
    conn.row_factory = sqlite3.Row
    obs = conn.execute("SELECT event_json, music_scope, data_status, is_recommendable "
                       "FROM observations").fetchall()
    assert len(obs) == 1
    o = dict(obs[0])
    assert o["music_scope"] == "CLASSICAL"
    assert o["data_status"] == "VERIFIED"
    assert o["is_recommendable"] == 1
    # cross-check with the frozen recommend.is_recommendable
    ev = json.loads(o["event_json"])
    assert recommend.is_recommendable(Event(**ev)) is True
    # events projection carries the same recommendable flag
    evs = conn.execute("SELECT is_recommendable, music_scope, data_status "
                       "FROM events").fetchall()
    assert dict(evs[0])["is_recommendable"] == 1
    conn.close()


# ---------------------------------------------------------------------------
# 3. ticket_price 票价保留
# ---------------------------------------------------------------------------

def test_ticket_price_retained(tmp_path, monkeypatch):
    _, audit, out, _ = _run(tmp_path, monkeypatch)
    conn = sqlite3.connect(str(out))
    conn.row_factory = sqlite3.Row
    ev_json = conn.execute("SELECT event_json FROM events").fetchone()["event_json"]
    ev = json.loads(ev_json)
    assert ev["ticket_price"] == "¥99–399"      # from the 2026-11 fixture priceList
    assert ev["ticket_status"] == "ON_SALE"     # eventSaleState 2 pinned
    assert ev["city"] == "北京"
    assert ev["venue"] == "北京音乐厅"
    conn.close()


# ---------------------------------------------------------------------------
# 4. audit log 记录完整
# ---------------------------------------------------------------------------

def test_audit_log_complete(tmp_path, monkeypatch):
    rc, audit, out, _ = _run(tmp_path, monkeypatch)
    assert rc == 0
    ndjson = next(audit.glob("*.ndjson"))
    rows = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()]

    header = rows[0]
    assert header["type"] == "run_header"
    assert header["status"] == "STARTED"
    assert header["source"] == bmh.SOURCE_NAME

    event_rows = [r for r in rows if r["type"] == "event"]
    for i, r in enumerate(event_rows):
        assert r["obs_id"] == f"{header['run_id']}:{i}"
        assert r["snapshot_hash"] == audit_log._snapshot_hash(r["event_json"])

    meta = rows[-1]
    assert meta["type"] == "run_meta"
    assert meta["outcome"] in audit_log.OUTCOMES
    assert meta["outcome"] == "ok_with_output"
    assert meta["events_emitted"] == len(event_rows) == 1

    r = _replay_ok(ndjson)
    assert r["status"] == "complete"


# ---------------------------------------------------------------------------
# 5. 跨月窗口正确请求月份，包括跨年边界
# ---------------------------------------------------------------------------

def test_months_in_window_same_month():
    # today=2026-01-01, +30 -> 2026-01-31 (stays inside January) -> one month
    assert _months_in_window(date(2026, 1, 1)) == ["2026-01"]

def test_months_in_window_cross_month():
    # today=2026-11-25, +30 -> 2026-12-25 -> both Nov and Dec intersect the window
    assert _months_in_window(date(2026, 11, 25)) == ["2026-11", "2026-12"]

def test_months_in_window_cross_year():
    # today=2026-12-15, +30 -> 2027-01-14 -> window-end month is included
    assert _months_in_window(date(2026, 12, 15)) == ["2026-12", "2027-01"]

def test_cross_year_run_fetches_each_month_once(tmp_path, monkeypatch):
    # today near year end: window spans 2026-12 -> 2027-01.
    # Fetch each month exactly once, in order, both window-end months covered.
    today = date(2026, 12, 15)
    # empty payloads -> ok_zero, but every covered month is still requested once
    mapping = {}
    _, audit, out, calls = _run(tmp_path, monkeypatch, today=today, mapping=mapping)
    assert calls == ["2026-12", "2027-01"]
    conn = sqlite3.connect(str(out))
    conn.row_factory = sqlite3.Row
    run = dict(conn.execute("SELECT * FROM crawl_runs").fetchone())
    conn.close()
    assert run["outcome"] == "ok_zero"   # empty months -> zero events, State C


# ---------------------------------------------------------------------------
# 6.7  formal path programme evidence (Task D): detail 失败回退 title-only
# ===========================================================================

def test_formal_path_detail_failure_falls_back_title_only(tmp_path, monkeypatch):
    """The FORMAL runner enables program_fetch; if every detail fetch fails the
    source run must still COMPLETE (State C ok_with_output), never State A/B,
    falling back to title-only classification — best-effort by design.

    ``runner.main`` always hands ``bmh.fetch_project_detail`` as program_fetch;
    monkeypatching it to raise simulates "官方 detail 页全部不可达" without touching
    the adapter or Frozen Core.
    """
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"

    mapping = {"2026-11": _load("list_2026_11.json")}
    _monkey_fetch_list(monkeypatch, mapping)

    def boom_detail(project_id):
        raise RuntimeError(f"simulated detail fetch failure for {project_id}")

    monkeypatch.setattr(bmh, "fetch_project_detail", boom_detail)

    rc = runner.main(["--audit-dir", str(audit), "--out", str(out),
                      "--today", _TODAY.isoformat()])
    assert rc == 0                       # NOT a State A full_failure

    conn = sqlite3.connect(str(out))
    conn.row_factory = sqlite3.Row
    run = dict(conn.execute("SELECT * FROM crawl_runs").fetchone())
    assert run["outcome"] == "ok_with_output"   # State C normal completion
    obs = conn.execute("SELECT event_json, music_scope, data_status "
                       "FROM observations").fetchall()
    assert len(obs) == 1                 # event still ingested
    o = dict(obs[0])
    # title-only fallback: 钢琴独奏音乐会 title carries its own CLASSICAL signal,
    # but crucially the event is NEVER dropped/fabricated by the failed detail.
    assert o["data_status"] == "VERIFIED"
    assert o["music_scope"] == "CLASSICAL"
    conn.close()


# ---------------------------------------------------------------------------
# 6.8  formal path programme evidence (Task D): detail 成功恢复 CLASSICAL
# ===========================================================================

def test_formal_path_program_evidence_restores_classical(tmp_path, monkeypatch):
    """Through the FORMAL runner, a generic-title event whose official detail
    曲目 section supplies real composers is promoted to CLASSICAL — proving the
    formal entry actually consumes program_fetch (not just the standalone run)."""
    # A generic "新年音乐会" title whose own detail carries a real classical
    # programme (施特劳斯/柴可夫斯基 etc. names on the official page).
    payload = {
        "code": 200,
        "data": [{
            "projectId": "241567017",
            "projectName": "中国交响乐团2027新年音乐会",
            "projectRound": json.dumps({
                "data": [{
                    "eventId": "292556",
                    "eventStartTime": "2026-12-26 19:30",
                    "eventSaleState": 2,
                    "priceList": [5000, 8000],
                }]
            }),
        }],
    }
    _monkey_fetch_list(monkeypatch, {"2026-12": payload})

    # programme evidence from the official detail page (real 亨德尔/瓦格纳 names)
    def fake_fetch_detail(project_id):
        assert project_id == "241567017"
        return ("<p>【重要提示】请提前到场</p>"
                "<p>本场演出一米二以下儿童谢绝入场</p>"
                "<p>曲目</p>"
                "<p>亨德尔《皇家焰火音乐》序曲</p>"
                "<p>瓦格纳《唐豪瑟》序曲（巴黎版）</p>"
                "<p>*演出曲目及顺序以现场为准</p>"
                "<p>【阵容介绍】乐团曲目视野宽广</p>")

    monkeypatch.setattr(bmh, "fetch_project_detail", fake_fetch_detail)

    audit = tmp_path / "audit2"
    out = tmp_path / "out2.sqlite"
    rc = runner.main(["--audit-dir", str(audit), "--out", str(out),
                      "--today", "2026-12-14"])
    assert rc == 0

    conn = sqlite3.connect(str(out))
    conn.row_factory = sqlite3.Row
    ev = dict(conn.execute("SELECT event_json, music_scope, data_status, "
                           "is_recommendable FROM events").fetchone())
    assert ev["music_scope"] == "CLASSICAL"
    assert ev["data_status"] == "VERIFIED"
    # restored event is recommendable in its window (2026-12-14, 12-26 within +30)
    assert ev["is_recommendable"] == 1
    conn.close()


# ---------------------------------------------------------------------------
# 6. 采集失败 -> State A full_failure
# ---------------------------------------------------------------------------

def test_state_a_fetch_failure(tmp_path, monkeypatch):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"

    def boom(yyyy_mm):
        raise RuntimeError("simulated list fetch failure")

    monkeypatch.setattr(bmh, "fetch_list", boom)
    rc = runner.main(["--audit-dir", str(audit), "--out", str(out),
                      "--today", _TODAY.isoformat()])
    assert rc != 0

    # CLI finishes full_failure and exits non-zero WITHOUT rebuilding (State A
    # semantics mirror run_szyyt.py); rebuild the NDJSON here to prove it.
    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out))
    conn.row_factory = sqlite3.Row
    run = dict(conn.execute("SELECT * FROM crawl_runs").fetchone())
    assert run["outcome"] == "full_failure"
    assert run["query_eligible"] == 1
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# 7. append_event 失败 -> State B abort_close, 不投影部分事件
# ---------------------------------------------------------------------------

def test_state_b_append_mid_failure(tmp_path, monkeypatch):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"

    # offline events: 1 recommendable Nov event (same as the full run)
    mapping = {"2026-11": _load("list_2026_11.json")}
    calls = _monkey_fetch_list(monkeypatch, mapping)

    run_id, handle = audit_log.start(
        source=bmh.SOURCE_NAME,
        started_at=audit_log.now_local_iso(),
        app_version="test@bj-sh-s5-2",
        directory=audit,
    )
    ndjson = next(audit.glob("*.ndjson"))

    # Simulate a mid-append write failure on the FIRST event row.  start() has
    # already written the header with the real _write_all; the next (count==1)
    # _write_all is the single event's append -> raise -> append_event throws.
    orig_write_all = audit_log._write_all
    counter = {"n": 0}

    def boom(fd, payload):
        counter["n"] += 1
        if counter["n"] == 1:
            raise OSError("simulated append write failure")
        return orig_write_all(fd, payload)

    monkeypatch.setattr(audit_log, "_write_all", boom)

    # build the single offline event and append it -> the first event append raises
    events = bmh.build_events(mapping["2026-11"], today=_TODAY)
    assert len(events) == 1
    with pytest.raises(OSError):
        for e in events:
            handle.append_event(e, audit_log.now_local_iso())

    # State B: abort_close() only, never finish().
    handle.abort_close()

    rows = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["type"] == "run_header"
    event_rows = [r for r in rows if r["type"] == "event"]
    assert len(event_rows) == 0
    assert not any(r["type"] == "run_meta" for r in rows)

    r = audit_log.replay(ndjson)
    assert r["status"] == "incomplete"

    # rebuild: no completed run -> no projection; observations must be zero
    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out))
    conn.row_factory = sqlite3.Row
    run = dict(conn.execute("SELECT * FROM crawl_runs").fetchone())
    assert run["query_eligible"] == 0
    assert run["audit_status"] == "incomplete"
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()
