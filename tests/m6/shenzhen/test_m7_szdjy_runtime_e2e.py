"""M7-SZDJY — 深圳大剧院 Runtime offline E2E scenarios.

All scenarios drive ``scripts/run_szdjy.py`` main() with ``--offline
--fixtures-dir`` and a fixed ``--today`` inside the real fixture window, using
dedicated pytest-tmp dirs (the real fixtures/szdjy is never written).  Fully
offline, no network, no existing file modified.  Uses the real frozen
``sources.szdjy / pipeline.audit_log / pipeline.sqlite_store``.

SZDJY's crawl chain is list -> per-detail (no separate price/session seam), so
the State machine differs from SZBO only in that a detail failure aborts the
whole crawl (State A), never degrades a single show.

Scenarios:
  E1  normal offline run, full fixture set   -> ok_with_output, discovery=UNKNOWN,
                                                detail=FULL, q=1, 3 events
  E2  zero output (today after every fixture date) -> ok_zero, q=1, 0 events
  E3  discovery completeness UNKNOWN, never COMPLETE/PARTIAL
  E4  State A  crawl() raises (missing detail fixture) -> full_failure, 0 events
  E5  State B  append mid-run failure        -> abort_close, incomplete, q=0
  E6  State B  FIRST append failure          -> State B (not A), obs 0, q=0
  E7  rebuild failure                         -> finish complete, rebuild alone errors
  E8  replay / rebuild determinism
"""
import json
import shutil
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR / 'm6' / 'shenzhen'))
import run_szdjy  # noqa: E402

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402

_PKG_ROOT = Path(__file__).parents[3]
_REAL_FIX = _PKG_ROOT / "chordins_core" / "fixtures" / "szdjy"
# Inside the fixture window: ids 622/607/608 are future on 2026-10-13.
_TODAY = date(2026, 10, 13)
_DETAIL_IDS = {"622", "607", "608"}


# ---------------------------------------------------------------------------
# Fixture staging (copy the real repo fixtures into a tmp dir, optional mutation)
# ---------------------------------------------------------------------------

def _stage_fixtures(tmp_path: Path, *, drop_detail=None, drop_list=False) -> Path:
    fix = tmp_path / "fixtures"
    fix.mkdir(exist_ok=True)
    if not drop_list:
        for f in _REAL_FIX.glob("*catid236*.html"):
            shutil.copy(f, fix / f.name)
    for f in _REAL_FIX.glob("show_*.html"):
        sid = f.name[len("show_"):].split("_", 1)[0]   # "show_608_x.html" -> "608"
        if drop_detail and sid in drop_detail:
            continue
        shutil.copy(f, fix / f.name)
    return fix


def _read_ndjson(audit_dir):
    files = sorted(Path(audit_dir).glob("szdjy-*.ndjson"))
    assert len(files) == 1
    rows = [json.loads(l) for l in files[0].read_text(encoding="utf-8").splitlines()]
    return files[0], rows


# ---------------------------------------------------------------------------
# E1 正常有输出
# ---------------------------------------------------------------------------

def test_E1_normal_run_produces_events(tmp_path):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    fix = _stage_fixtures(tmp_path)
    rc = run_szdjy.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 0

    _, rows = _read_ndjson(audit)
    event_rows = [r for r in rows if r["type"] == "event"]
    assert len(event_rows) == 3
    meta = rows[-1]
    assert meta["type"] == "run_meta"
    assert meta["outcome"] == "ok_with_output"
    assert meta["events_emitted"] == 3

    conn = sqlite3.connect(str(out))
    run = dict(zip(("outcome", "query_eligible"),
                   conn.execute("SELECT outcome,query_eligible FROM crawl_runs").fetchone()))
    obs = conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
    evs = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    conn.close()
    assert run["outcome"] == "ok_with_output"
    assert run["query_eligible"] == 1
    assert obs == 3 and evs == 3


def test_E1_events_authentic_fields(tmp_path):
    """Events carry the canonical venue/hall/date/time/price + honest UNKNOWN."""
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    fix = _stage_fixtures(tmp_path)
    assert run_szdjy.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                           "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0
    _, rows = _read_ndjson(audit)
    evs = [json.loads(json.dumps(r["event_json"])) for r in rows if r["type"] == "event"]
    dates = {e["event_date"] for e in evs}
    assert dates == {"2026-10-30", "2026-11-13", "2026-12-11"}
    for e in evs:
        assert e["city"] == "深圳"
        assert e["venue"] == "深圳大剧院"
        assert e["source"] == "szdjy"
        assert e["ticket_status"] == "UNKNOWN"      # no status token ever -> honest
        assert e["source_url"].startswith("https://www.szdjy.net/")
    by_date = {e["event_date"]: e for e in evs}
    assert by_date["2026-10-30"]["venue_hall"] == "大剧场"
    assert by_date["2026-11-13"]["venue_hall"] == "音乐厅"


# ---------------------------------------------------------------------------
# E2 正常零输出
# ---------------------------------------------------------------------------

def test_E2_normal_run_zero_events(tmp_path, capsys):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    fix = _stage_fixtures(tmp_path)
    # 2027-06-01 is beyond every fixture date -> discover filters all as past.
    rc = run_szdjy.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                         "--fixtures-dir", str(fix), "--today", "2027-06-01"])
    assert rc == 0
    _, rows = _read_ndjson(audit)
    assert not any(r["type"] == "event" for r in rows)
    meta = rows[-1]
    assert meta["outcome"] == "ok_zero"
    assert meta["events_emitted"] == 0

    conn = sqlite3.connect(str(out))
    run = dict(zip(("outcome", "query_eligible"),
                   conn.execute("SELECT outcome,query_eligible FROM crawl_runs").fetchone()))
    conn.close()
    assert run["outcome"] == "ok_zero"
    assert run["query_eligible"] == 1


# ---------------------------------------------------------------------------
# E3 Discovery UNKNOWN，绝不 COMPLETE / PARTIAL
# ---------------------------------------------------------------------------

def test_E3_discovery_unknown_never_complete(tmp_path, capsys):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    fix = _stage_fixtures(tmp_path)
    assert run_szdjy.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                           "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0
    captured = capsys.readouterr().out
    assert "DISCOVERY     : UNKNOWN" in captured
    assert "DISCOVERY     : COMPLETE" not in captured
    assert "DISCOVERY     : PARTIAL" not in captured


# ---------------------------------------------------------------------------
# E4 State A：crawl() 抛异常（缺失 detail fixture -> detail_fetch 抛 SzdjyError）
# ---------------------------------------------------------------------------

def test_E4_state_a_crawl_full_failure(tmp_path, capsys):
    fix = _stage_fixtures(tmp_path, drop_detail={"608"})
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    rc = run_szdjy.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 3
    captured = capsys.readouterr()
    assert "state-A full_failure -> complete(0 events)" in captured.err
    assert "state-B abort_close" not in captured.err
    assert "EVENT_BUILD    : FAILED" in captured.err

    _, rows = _read_ndjson(audit)
    assert not any(r["type"] == "event" for r in rows)
    metas = [r for r in rows if r["type"] == "run_meta"]
    assert len(metas) == 1
    assert metas[0]["outcome"] == "full_failure"
    assert metas[0]["events_emitted"] == 0

    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out)); conn.row_factory = sqlite3.Row
    run = conn.execute("SELECT * FROM crawl_runs").fetchone()
    assert run["outcome"] == "full_failure"
    assert run["query_eligible"] == 1
    assert run["audit_status"] == "complete"
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# E5 State B：中途 append 失败
# ---------------------------------------------------------------------------

def test_E5_state_b_append_mid_failure(tmp_path, monkeypatch):
    fix = _stage_fixtures(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    orig = audit_log._write_all
    counter = {"n": 0}

    def boom(fd, payload):
        counter["n"] += 1
        if counter["n"] == 3:                 # header(#1), 1st append(#2), 2nd fails
            raise OSError("simulated append write failure")
        return orig(fd, payload)

    monkeypatch.setattr(audit_log, "_write_all", boom)
    rc = run_szdjy.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 3
    ndjson, rows = _read_ndjson(audit)
    assert len([r for r in rows if r["type"] == "event"]) == 1
    assert not any(r["type"] == "run_meta" for r in rows)
    assert audit_log.replay(ndjson)["status"] == "incomplete"

    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out)); conn.row_factory = sqlite3.Row
    run = conn.execute("SELECT * FROM crawl_runs").fetchone()
    assert run["query_eligible"] == 0
    assert run["audit_status"] == "incomplete"
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# E6 State B：FIRST append 失败
# ---------------------------------------------------------------------------

def test_E6_state_b_first_append_failure(tmp_path, monkeypatch, capsys):
    fix = _stage_fixtures(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    orig = audit_log._write_all
    counter = {"n": 0}

    def boom(fd, payload):
        counter["n"] += 1
        if counter["n"] == 2:                 # header(#1) ok, first append fails
            raise OSError("simulated first append write failure")
        return orig(fd, payload)

    monkeypatch.setattr(audit_log, "_write_all", boom)
    rc = run_szdjy.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 3
    captured = capsys.readouterr()
    assert "state-B abort_close -> incomplete" in captured.err
    assert "state-A full_failure" not in captured.err

    ndjson, rows = _read_ndjson(audit)
    assert not any(r["type"] == "event" for r in rows)
    assert audit_log.replay(ndjson)["status"] == "incomplete"

    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out)); conn.row_factory = sqlite3.Row
    run = conn.execute("SELECT * FROM crawl_runs").fetchone()
    assert run["query_eligible"] == 0
    assert run["audit_status"] == "incomplete"
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# E7 rebuild 失败
# ---------------------------------------------------------------------------

def test_E7_rebuild_failure_keeps_finished_audit(tmp_path):
    fix = _stage_fixtures(tmp_path)
    audit = tmp_path / "audit"
    bad_out = str(tmp_path / "does_not_exist" / "x.sqlite")
    rc = run_szdjy.main(["--offline", "--audit-dir", str(audit), "--out", bad_out,
                         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 2
    ndjson, rows = _read_ndjson(audit)
    r = audit_log.replay(ndjson)
    assert r["status"] == "complete"
    assert r["meta"]["outcome"] == "ok_with_output"
    assert r["corrupted_lines"] == 0
    with pytest.raises(Exception):
        sqlite_store.rebuild(audit, bad_out)
    assert not Path(bad_out).exists()


# ---------------------------------------------------------------------------
# E8 replay / rebuild 确定性
# ---------------------------------------------------------------------------

def test_E8_replay_and_rebuild_determinism(tmp_path):
    fix = _stage_fixtures(tmp_path)
    audit = tmp_path / "audit"
    out1 = tmp_path / "a.sqlite"
    out2 = tmp_path / "b.sqlite"
    assert run_szdjy.main(["--offline", "--audit-dir", str(audit), "--out", str(out1),
                           "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0
    sqlite_store.rebuild(audit, out2)
    ndjson, _ = _read_ndjson(audit)
    r1 = audit_log.replay(ndjson)
    r2 = audit_log.replay(ndjson)
    assert r1["run_id"] == r2["run_id"]
    assert r1["status"] == "complete"
    assert r1["corrupted_lines"] == 0
    assert r1["events"] == r2["events"]

    for table in ("crawl_runs", "observations", "events"):
        cols = [c[1] for c in sqlite3.connect(str(out1)).execute(
            f"PRAGMA table_info({table})").fetchall()]
        non_meta = [c for c in cols if c != "rebuilt_at"]
        q = ", ".join(non_meta)
        a = sqlite3.connect(str(out1)).execute(f"SELECT {q} FROM {table} ORDER BY 1").fetchall()
        b = sqlite3.connect(str(out2)).execute(f"SELECT {q} FROM {table} ORDER BY 1").fetchall()
        assert a == b, f"{table} not identical (excluding rebuilt_at)"


# ---------------------------------------------------------------------------
# E9 源页结构失效必须显式失败（M7 收尾批次 E）——而非静默 ok_zero 吞真实事件
# ---------------------------------------------------------------------------

def test_E9_list_structure_break_is_explicit_failure(tmp_path, capsys):
    """live 2026-12-20 源页只剩静态导航（无 hd3/a=show&catid=10&id/日期锚点）时，
    crawl 抛 SzdjyError -> State A full_failure（显式告警），绝不静默记 ok_zero。"""
    fix = tmp_path / "fixtures"
    fix.mkdir(exist_ok=True)
    static = (_REAL_FIX / "list_live_20261220_static.html").read_text(encoding="utf-8")
    # 记为 catid236 列表 fixture，让 offline 读它作 list
    (fix / "list_catid236_static.html").write_text(static, encoding="utf-8")

    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    rc = run_szdjy.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 3                             # 显式失败，不是 0
    captured = capsys.readouterr()
    assert "full_failure" in captured.err or "abort" in captured.err
    assert "EVENT_BUILD    : FAILED" in captured.err or "RUN_ERROR" in captured.err
    assert "ok_zero" not in captured.out        # 绝不当成正常零输出

    _, rows = _read_ndjson(audit)
    assert not any(r["type"] == "event" for r in rows)
    metas = [r for r in rows if r["type"] == "run_meta"]
    assert len(metas) == 1
    assert metas[0]["outcome"] in ("full_failure", "aborted")
    assert metas[0]["events_emitted"] == 0
