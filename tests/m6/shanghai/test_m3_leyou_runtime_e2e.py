"""M3-S2-S2 — 乐游上海 (Meet in Shanghai) Runtime offline E2E, scenarios 1-10.

All scenarios drive ``scripts/run_leyou_shanghai.py`` (the ONLY Runtime entry
point) with ``leyou.fetch_page`` and (when --detail) ``leyou.fetch_detail``
monkeypatched to deterministic fixture sources.  The REAL ``discover_candidates``
pagination loop is exercised — it is never bypassed.  Fully offline, dedicated
tmp audit dirs, no network, no existing fixture/test modified.

Scope (M3-S2-S1 §8):
 1 normal full pagination        -> COMPLETE, ok_with_output
 2 max_pages cap                 -> PARTIAL, partial_failure
 3 mid-page request failure      -> FAILED, full_failure (State A)
 4 no detail bridge              -> DISCOVERY_ONLY
 5 bridge, no valid supplement   -> UNKNOWN
 6 bridge, all valid             -> FULL
 7 bridge, partial no-supplement -> DEGRADED
 8 Event Construction failure    -> full_failure (R2-1, never partial_failure)
 9 append_event failure          -> State B abort_close, query_eligible=0
10 normal NDJSON + SQLite rebuild determinism

State semantics mirror M3-S1 (M2 §3.3/§6):
  * query_eligible is a log/projection-eligibility flag, NOT run success and
    NOT recommendability.
  * partial_failure is used ONLY for discovery=PARTIAL (cap_reached); Event
    construction failure is full_failure, never partial_failure.
"""
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

# scripts/ is at the repo root, two levels above this test file.
SCRIPTS_DIR = Path(__file__).parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR / 'm6' / 'shanghai'))
import run_leyou_shanghai as runtime  # noqa: E402

from chordins_core.sources import leyou_shanghai as leyou  # noqa: E402
from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402

_PKG_ROOT = Path(__file__).parents[3]
_FIXTURE_DIR = _PKG_ROOT / "chordins_core" / "fixtures" / "leyou_shanghai"
_DETAIL_DIR = _FIXTURE_DIR / "detail"
_TODAY = date(2026, 1, 1)   # far before all fixture dates -> nothing past-filtered

# A real captured detail page: maps dateTimer 2026-11-05~2026-11-05 to 19:30
# and a price -> a legitimate valid supplement (FULL path).
_DETAIL_FIXTURE = _DETAIL_DIR / \
    "participated-in-the-25th-china-shanghai-international-arts-f.html"
_INVALID_DETAIL_HTML = "<html><body><p>not a detail page</p></body></html>"


# ---------------------------------------------------------------------------
# Fixture fabrication (in-test only; no existing fixture modified)
# ---------------------------------------------------------------------------

def _page(records, total, pages, current=1, size=100):
    return {"code": 200,
            "data": {"records": records, "total": total, "pages": pages,
                     "current": current, "size": size}}


def _rec(slug, dateTimer, title="音乐会", venue="上海音乐厅",
         address="上海市某某路", district="闵行区", **kw):
    r = {"title": title, "translatorFile": slug, "dateTimer": dateTimer,
         "venueName": venue, "address": address, "district": district,
         "subjectCode": "concert"}
    r.update(kw)
    return r


def _fake_fetch_page(pages_by_current):
    """pages_by_current: {current: payload}.  Raises LeyouShanghaiError when a
    page is requested but not provided (models a real mid-page failure)."""
    def fake(site_code="cn", site_id=4, current=1, size=100,
             search_key="音乐会", timeout=20):
        if current not in pages_by_current:
            raise leyou.LeyouShanghaiError(f"no fixture page {current}")
        return leyou.parse_discovery(pages_by_current[current],
                                     current=current, size=size)
    return fake


def _read_ndjson(audit_dir):
    files = sorted(Path(audit_dir).glob("meet-in-shanghai-*.ndjson"))
    assert len(files) == 1
    rows = [json.loads(l)
            for l in files[0].read_text(encoding="utf-8").splitlines()]
    return files[0], rows


def _run(main_argv, monkeypatch, pages_by_current=None, fetch_detail=None,
         **extra_argv):
    """Run the Runtime main() with monkeypatched page/detail seams, in a tmp
    audit dir; returns rc + parsed stdout."""
    monkeypatch.setattr(leyou, "fetch_page",
                        _fake_fetch_page(pages_by_current or {1: _page([], 0, 1)}))
    if fetch_detail is not None:
        monkeypatch.setattr(leyou, "fetch_detail", fetch_detail)
    return runtime.main(main_argv + list(extra_argv))


# ---------------------------------------------------------------------------
# 1. 正常完整分页 -> COMPLETE, ok_with_output
# ---------------------------------------------------------------------------

def test_1_normal_full_pagination_complete(tmp_path, monkeypatch, capsys):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    page1 = _page([_rec("a", "2026-11-05~2026-11-05"),
                   _rec("b", "2026-12-01~2026-12-01")], total=2, pages=1)
    rc = _run(["--audit-dir", str(audit), "--out", str(out),
               "--today", _TODAY.isoformat()],
              monkeypatch, pages_by_current={1: page1})
    assert rc == 0

    _, rows = _read_ndjson(audit)
    event_rows = [r for r in rows if r["type"] == "event"]
    assert len(event_rows) == 2
    meta = rows[-1]
    assert meta["type"] == "run_meta"
    assert meta["outcome"] == "ok_with_output"
    assert meta["events_emitted"] == 2

    out_text = capsys.readouterr().out
    assert "DISCOVERY     : COMPLETE" in out_text
    assert "DETAIL        : DISCOVERY_ONLY" in out_text

    conn = sqlite3.connect(str(out))
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 2
    run = conn.execute("SELECT outcome, query_eligible FROM crawl_runs").fetchone()
    conn.close()
    assert run[0] == "ok_with_output"
    assert run[1] == 1


# ---------------------------------------------------------------------------
# 2. max_pages 截断 -> PARTIAL, partial_failure
# ---------------------------------------------------------------------------

def test_2_max_pages_cap_partial(tmp_path, monkeypatch, capsys):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    page1 = _page([_rec("a", "2026-11-05~2026-11-05")], total=90, pages=3)
    page2 = _page([_rec("b", "2026-12-01~2026-12-01")], total=90, pages=3)
    page3 = _page([_rec("c", "2026-12-15~2026-12-15")], total=90, pages=3)
    rc = _run(["--audit-dir", str(audit), "--out", str(out),
               "--today", _TODAY.isoformat(), "--max-pages", "2"],
              monkeypatch, pages_by_current={1: page1, 2: page2, 3: page3})
    assert rc == 0
    assert "DISCOVERY     : PARTIAL" in capsys.readouterr().out

    _, rows = _read_ndjson(audit)
    assert len([r for r in rows if r["type"] == "event"]) == 2  # only pages 1+2
    assert rows[-1]["outcome"] == "partial_failure"

    conn = sqlite3.connect(str(out))
    run = conn.execute("SELECT outcome, query_eligible FROM crawl_runs").fetchone()
    assert run[0] == "partial_failure"
    assert run[1] == 1
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 2
    conn.close()


# ---------------------------------------------------------------------------
# 3. 分页中途请求失败 -> FAILED, full_failure (State A)
# ---------------------------------------------------------------------------

def test_3_mid_page_failure_failed(tmp_path, monkeypatch, capsys):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    page1 = _page([_rec("a", "2026-11-05~2026-11-05")], total=90, pages=3)
    # page 2 is "missing" -> fake raises LeyouShanghaiError -> discover FAILED.
    rc = _run(["--audit-dir", str(audit), "--out", str(out),
               "--today", _TODAY.isoformat()],
              monkeypatch, pages_by_current={1: page1})
    assert rc == 3
    captured = capsys.readouterr()
    assert "DISCOVERY     : FAILED" in captured.err
    assert "state-A full_failure" in captured.err or \
        "state_a_full_failure" in captured.err

    _, rows = _read_ndjson(audit)
    assert not any(r["type"] == "event" for r in rows)
    meta = [r for r in rows if r["type"] == "run_meta"]
    assert len(meta) == 1
    assert meta[0]["outcome"] == "full_failure"
    assert meta[0]["events_emitted"] == 0

    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out))
    run = conn.execute("SELECT outcome, query_eligible FROM crawl_runs").fetchone()
    assert run[0] == "full_failure"
    assert run[1] == 1                      # complete run_meta -> log-eligible
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# 4. 无 detail bridge -> DISCOVERY_ONLY
# ---------------------------------------------------------------------------

def test_4_no_detail_bridge_discovery_only(tmp_path, monkeypatch, capsys):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    page1 = _page([_rec("a", "2026-11-05~2026-11-05")], total=1, pages=1)
    rc = _run(["--audit-dir", str(audit), "--out", str(out),
               "--today", _TODAY.isoformat()],
              monkeypatch, pages_by_current={1: page1})
    assert rc == 0
    assert "DETAIL        : DISCOVERY_ONLY" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# 5. bridge 注入但没有有效补充 -> UNKNOWN
# ---------------------------------------------------------------------------

def test_5_bridge_no_valid_supplement_unknown(tmp_path, monkeypatch, capsys):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    page1 = _page([_rec("a", "2026-11-05~2026-11-05"),
                   _rec("b", "2026-12-01~2026-12-01")], total=2, pages=1)
    # fetch_detail returns None -> no valid supplement, no confirmed failure.
    rc = _run(["--audit-dir", str(audit), "--out", str(out),
               "--today", _TODAY.isoformat(), "--detail"],
              monkeypatch, pages_by_current={1: page1},
              fetch_detail=lambda record, timeout=20: None)
    assert rc == 0
    out_text = capsys.readouterr().out
    assert "DETAIL        : UNKNOWN" in out_text
    assert "success=0 no_supplement=2 failures=0" in re_join(out_text)


def re_join(s):
    return " ".join(s.split())


# ---------------------------------------------------------------------------
# 6. 所有详情调用均有效 -> FULL
# ---------------------------------------------------------------------------

def test_6_all_detail_valid_full(tmp_path, monkeypatch, capsys):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    html = _DETAIL_FIXTURE.read_text(encoding="utf-8")
    # Two records dated 2026-11-05; real detail html maps that date -> a valid
    # time + price supplement for both.
    page1 = _page([_rec("a", "2026-11-05~2026-11-05"),
                   _rec("b", "2026-11-05~2026-11-05")], total=2, pages=1)
    rc = _run(["--audit-dir", str(audit), "--out", str(out),
               "--today", _TODAY.isoformat(), "--detail"],
              monkeypatch, pages_by_current={1: page1},
              fetch_detail=lambda record, timeout=20: html)
    assert rc == 0
    out_text = capsys.readouterr().out
    assert "DETAIL        : FULL" in out_text
    assert "success=2 no_supplement=0 failures=0" in re_join(out_text)

    _, rows = _read_ndjson(audit)
    for r in [x for x in rows if x["type"] == "event"]:
        assert r["event_json"]["start_time"] == "19:30"
        assert r["event_json"]["ticket_price"]


# ---------------------------------------------------------------------------
# 7. 部分详情没有有效补充 -> DEGRADED
# ---------------------------------------------------------------------------

def test_7_partial_no_supplement_degraded(tmp_path, monkeypatch, capsys):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    html = _DETAIL_FIXTURE.read_text(encoding="utf-8")
    page1 = _page([_rec("a", "2026-11-05~2026-11-05"),   # valid supplement
                   _rec("b", "2026-12-01~2026-12-01"),   # detail date mismatch
                   _rec("c", "2026-12-15~2026-12-15")],  # detail date mismatch
                  total=3, pages=1)

    def fetch_detail(record, timeout=20):
        if record.get("translatorFile") == "a":
            return html            # valid time+price for 2026-11-05
        return None                # records b,c: no supplement, no failure

    rc = _run(["--audit-dir", str(audit), "--out", str(out),
               "--today", _TODAY.isoformat(), "--detail"],
              monkeypatch, pages_by_current={1: page1}, fetch_detail=fetch_detail)
    assert rc == 0
    out_text = capsys.readouterr().out
    assert "DETAIL        : DEGRADED" in out_text
    assert "success=1 no_supplement=2" in re_join(out_text)


# ---------------------------------------------------------------------------
# 8. Event Construction 异常 -> full_failure (R2-1, never partial_failure)
# ---------------------------------------------------------------------------

def test_8_event_construction_failure_full_failure(tmp_path, monkeypatch, capsys):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    # A malformed record carrying a non-JSON-serializable value makes
    # records_to_events' _record_to_candidates json.dumps raise -> the whole
    # batch construction fails and raises (M2 R2-1): no partial events returned.
    bad = _rec("bad", "2026-11-05~2026-11-05", translatorFile=123)
    bad["translatorFile"] = {1, 2}          # a set -> not JSON serializable
    page1 = _page([bad], total=1, pages=1)
    rc = _run(["--audit-dir", str(audit), "--out", str(out),
               "--today", _TODAY.isoformat()],
              monkeypatch, pages_by_current={1: page1})
    assert rc == 3
    captured = capsys.readouterr()
    assert "state-A full_failure" in captured.err or \
        "state_a_full_failure" in captured.err

    _, rows = _read_ndjson(audit)
    assert not any(r["type"] == "event" for r in rows)
    meta = [r for r in rows if r["type"] == "run_meta"]
    assert len(meta) == 1
    assert meta[0]["outcome"] == "full_failure"      # NEVER partial_failure
    assert meta[0]["events_emitted"] == 0

    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out))
    run = conn.execute("SELECT outcome, query_eligible FROM crawl_runs").fetchone()
    assert run[0] == "full_failure"
    assert run[1] == 1
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# 9. append_event 失败 -> State B abort_close, query_eligible=0
# ---------------------------------------------------------------------------

def test_9_append_failure_abort_close(tmp_path, monkeypatch):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    page1 = _page([_rec("a", "2026-11-05~2026-11-05"),
                   _rec("b", "2026-12-01~2026-12-01")], total=2, pages=1)
    monkeypatch.setattr(leyou, "fetch_page", _fake_fetch_page({1: page1}))

    orig_write_all = audit_log._write_all
    counter = {"n": 0}

    def boom(fd, payload):
        counter["n"] += 1
        if counter["n"] == 3:            # header(1) ok, 1st append(2) ok, 2nd(3) fails
            raise OSError("simulated append write failure")
        return orig_write_all(fd, payload)

    monkeypatch.setattr(audit_log, "_write_all", boom)
    rc = runtime.main(["--audit-dir", str(audit), "--out", str(out),
                       "--today", _TODAY.isoformat()])
    assert rc == 3

    _, rows = _read_ndjson(audit)
    event_rows = [r for r in rows if r["type"] == "event"]
    assert len(event_rows) == 1                       # only the 1st append landed
    assert not any(r["type"] == "run_meta" for r in rows)   # abort, no meta

    assert audit_log.replay(next(audit.glob("meet-in-shanghai-*.ndjson")))["status"] == "incomplete"

    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out))
    run = conn.execute("SELECT query_eligible, audit_status FROM crawl_runs").fetchone()
    assert run[0] == 0                                # abort -> not eligible
    assert run[1] == "incomplete"
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# 10. 正常 NDJSON 后 SQLite rebuild 确定性
# ---------------------------------------------------------------------------

def test_10_replay_and_rebuild_determinism(tmp_path, monkeypatch):
    audit = tmp_path / "audit"
    out1 = tmp_path / "a.sqlite"
    out2 = tmp_path / "b.sqlite"
    page1 = _page([_rec("a", "2026-11-05~2026-11-05"),
                   _rec("b", "2026-12-01~2026-12-01")], total=2, pages=1)
    rc = _run(["--audit-dir", str(audit), "--out", str(out1),
               "--today", _TODAY.isoformat()],
              monkeypatch, pages_by_current={1: page1})
    assert rc == 0
    sqlite_store.rebuild(audit, out2)      # independent second rebuild

    ndjson = next(audit.glob("meet-in-shanghai-*.ndjson"))
    r1 = audit_log.replay(ndjson)
    r2 = audit_log.replay(ndjson)
    assert r1["run_id"] == r2["run_id"]
    assert r1["status"] == "complete"
    assert r1["corrupted_lines"] == 0
    assert r1["events"] == r2["events"]

    for table in ("crawl_runs", "observations", "events"):
        cols = [x[1] for x in sqlite3.connect(str(out1)).execute(
            f"PRAGMA table_info({table})").fetchall()]
        non_meta = [c for c in cols if c != "rebuilt_at"]
        q = ", ".join(non_meta)
        a = sqlite3.connect(str(out1)).execute(
            f"SELECT {q} FROM {table} ORDER BY 1").fetchall()
        b = sqlite3.connect(str(out2)).execute(
            f"SELECT {q} FROM {table} ORDER BY 1").fetchall()
        assert a == b, f"{table} not identical (excluding rebuilt_at)"
