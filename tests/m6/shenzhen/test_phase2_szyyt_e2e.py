"""Phase 2 S2 — 深圳音乐厅 single-source end-to-end runtime chain, offline T1-T10.

Implements the test matrix from PHASE2_S1_SINGLE_SOURCE_E2E_DESIGN.md §6 using
the frozen, unchanged ``sources.szyyt / pipeline.audit_log / pipeline.sqlite_store``.
Fully offline (fixture-injected fetcher, no network), dedicated tmp audit dirs,
no existing fixture or test is modified.  T10 exercises State B (append_event
mid-run failure) purely via a monkeypatch seam on ``audit_log._write_all`` —
the origin of ``audit_log`` / ``sqlite_store`` is never edited.

The run entry point under test is ``scripts/run_szyyt.py``; several cases drive
it through ``run_szyyt.main()`` in-process, and T6/T10 inject faults around the
same chain to prove the three-state termination semantics.
"""
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest

# scripts/ is at the repo root, two levels above this test file; add it to
# sys.path so `import run_szyyt` works regardless of the CWD.
SCRIPTS_DIR = Path(__file__).parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR / 'm6' / 'shenzhen'))
import run_szyyt  # noqa: E402

from chordins_core.models.event import Event  # noqa: E402
from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import recommend  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402


# ---------------------------------------------------------------------------
# Fixture fabrication: a synthetic homepage that references exactly the 3 real
# detail fixtures (the same injection the adapter test's crawl test uses), so
# crawl() is deterministic and fully offline.
# ---------------------------------------------------------------------------

_DETAIL_SET = [
    ("show_100001012253485.html", "星辰与诗篇——基里尔•格斯坦演绎李斯特", "2026.09.26（星期六） 20:00"),
    ("show_100001034626716.html", "法佐•塞依钢琴独奏音乐会", "2026.10.28（星期三） 19:30"),
    ("show_100001043029457.html", "卡蒂雅•布尼亚季什维莉钢琴独奏音乐会", "2026.11.13（星期五） 20:00"),
]

_PKG_ROOT = Path(__file__).parents[3]   # package root: chordin_event_crawler/chordin_event_crawler
_REAL_FIXTURES = _PKG_ROOT / "chordins_core" / "fixtures" / "szyyt"
_TODAY = date(2026, 9, 21)              # discover() cutoff that keeps all 3 shows


def _make_fixtures_dir(tmp_path: Path) -> Path:
    """Write homepage.html + the 3 detail fixtures into a fresh tmp fixtures dir."""
    fix = tmp_path / "fixtures"
    fix.mkdir(exist_ok=True)
    # synthetic homepage with exactly the 3 detail cards
    home_parts = []
    for name, title, when in _DETAIL_SET:
        home_parts.append(
            f'<a href="/performance/{name}"><div class="name">{title}</div>'
            f'<div class="time">演出时间：{when}</div></a>'
        )
    (fix / "homepage.html").write_text("".join(home_parts), encoding="utf-8")
    for name, _, _ in _DETAIL_SET:
        src = _REAL_FIXTURES / name
        if src.exists():
            (fix / name).write_bytes(src.read_bytes())
    return fix


def _offline_crawl_events(fix: Path):
    """Return the List[Event] that the offline crawl produces (3 events)."""
    home = (fix / "homepage.html").read_text(encoding="utf-8")
    pages = {}
    for name in (d[0] for d in _DETAIL_SET):
        url = f"https://www.szyyt.com/performance/{name}"
        pages[url] = (fix / name).read_text(encoding="utf-8")

    def fetcher(url: str) -> str:
        return pages[url]

    from chordins_core.sources import szyyt
    return szyyt.crawl(home_html=home, fetcher=fetcher, today=_TODAY)


# ---------------------------------------------------------------------------
# T1 完整跑通 (through the real CLI entry point)
# ---------------------------------------------------------------------------

def test_T1_full_run_cli(tmp_path):
    fix = _make_fixtures_dir(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    rc = run_szyyt.main([
        "--offline", "--audit-dir", str(audit), "--out", str(out),
        "--fixtures-dir", str(fix), "--today", _TODAY.isoformat(),
    ])
    assert rc == 0

    ndjsons = sorted(audit.glob("szyyt-*.ndjson"))
    assert len(ndjsons) == 1
    ndjson = ndjsons[0]

    events = _offline_crawl_events(fix)
    assert len(events) == 3
    # NDJSON event rows == crawl return count
    rows = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()]
    event_rows = [r for r in rows if r["type"] == "event"]
    assert len(event_rows) == len(events) == 3

    # three-table counts consistent
    conn = sqlite3.connect(str(out))
    runs = conn.execute("SELECT COUNT(*) FROM crawl_runs").fetchone()[0]
    obs = conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
    evs = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    conn.close()
    assert runs == 1
    assert obs == 3
    assert evs == 3


# ---------------------------------------------------------------------------
# T2 NDJSON 结构
# ---------------------------------------------------------------------------

def test_T2_ndjson_structure(tmp_path):
    fix = _make_fixtures_dir(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    rc = run_szyyt.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 0

    ndjson = next(audit.glob("szyyt-*.ndjson"))
    rows = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()]

    header = rows[0]
    assert header["type"] == "run_header"
    assert header["status"] == "STARTED"
    assert header["source"] == "szyyt"
    run_id = header["run_id"]

    event_rows = [r for r in rows if r["type"] == "event"]
    for i, r in enumerate(event_rows):
        assert r["run_id"] == run_id
        assert r["obs_id"] == f"{run_id}:{i}"            # audit_log.py:141
        recomputed = audit_log._snapshot_hash(r["event_json"])
        assert r["snapshot_hash"] == recomputed           # audit_log.py:101-104

    meta = rows[-1]
    assert meta["type"] == "run_meta"
    assert meta["outcome"] in audit_log.OUTCOMES
    assert meta["events_emitted"] == len(event_rows) == 3


# ---------------------------------------------------------------------------
# T3 SQLite 三表
# ---------------------------------------------------------------------------

def test_T3_sqlite_three_tables(tmp_path):
    fix = _make_fixtures_dir(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    assert run_szyyt.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0

    conn = sqlite3.connect(str(out))
    conn.row_factory = sqlite3.Row
    run = conn.execute("SELECT * FROM crawl_runs").fetchone()
    assert dict(run)["query_eligible"] == 1
    assert dict(run)["audit_status"] == "complete"

    events = _offline_crawl_events(fix)
    emap = {e.event_id: e for e in events}
    obs = conn.execute("SELECT * FROM observations").fetchall()
    assert len(obs) == len(events)
    for r in obs:
        d = dict(r)
        ev = emap[d["event_id"]]
        assert d["event_id"] == ev.event_id
        assert d["city"] == ev.city
        assert d["venue"] == ev.venue
        assert d["event_date"] == ev.event_date

    # events table = eligible + non-NULL event_id, one row per unique id
    evs = conn.execute("SELECT * FROM events").fetchall()
    assert len(evs) == len(emap)
    for r in evs:
        assert dict(r)["event_id"] in emap
    conn.close()


# ---------------------------------------------------------------------------
# T4 is_recommendable 一致
# ---------------------------------------------------------------------------

def test_T4_is_recommendable_consistent(tmp_path):
    fix = _make_fixtures_dir(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    assert run_szyyt.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0

    conn = sqlite3.connect(str(out))
    conn.row_factory = sqlite3.Row
    for r in conn.execute("SELECT event_json, is_recommendable FROM observations"):
        ev = json.loads(r["event_json"])
        expected = 1 if recommend.is_recommendable(Event(**ev)) else 0
        assert r["is_recommendable"] == expected
    conn.close()


# ---------------------------------------------------------------------------
# T5 空结果
# ---------------------------------------------------------------------------

def test_T5_empty_result_today_in_future(tmp_path):
    fix = _make_fixtures_dir(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    future = date(2030, 1, 1)  # all 2026 cards filtered by discover(cutoff)
    assert run_szyyt.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", future.isoformat()]) == 0

    conn = sqlite3.connect(str(out))
    conn.row_factory = sqlite3.Row
    run = dict(conn.execute("SELECT * FROM crawl_runs").fetchone())
    assert run["query_eligible"] == 1
    assert run["outcome"] == "ok_zero"
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# T6 状态 A：crawl 整轮失败 -> full_failure, query_eligible=1, zero events
# ---------------------------------------------------------------------------

def test_T6_state_a_crawl_full_failure(tmp_path, monkeypatch):
    fix = _make_fixtures_dir(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"

    # Inject a fetcher that raises on the first detail URL -> crawl() throws
    # before any Event is appended (State A).  Keep the real offline loader but
    # swap its fetcher via a synthetic _load_offline returning a raising fetcher.
    def raising_load(fixtures_dir):
        home = (Path(fixtures_dir) / "homepage.html").read_text(encoding="utf-8")
        def bad_fetcher(url):
            raise RuntimeError("simulated detail fetch failure")
        return home, bad_fetcher

    monkeypatch.setattr(run_szyyt, "_load_offline", raising_load)
    rc = run_szyyt.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc != 0   # CLI returns non-zero on State A

    # The CLI's failure path finishes full_failure and exits non-zero WITHOUT
    # rebuilding (design §3.2). Rebuild the resulting NDJSON in the test to
    # prove the semantic: full_failure -> query_eligible=1 but ZERO events.
    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out))
    conn.row_factory = sqlite3.Row
    run = dict(conn.execute("SELECT * FROM crawl_runs").fetchone())
    assert run["outcome"] == "full_failure"
    assert run["query_eligible"] == 1         # log structure is qualifying
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# T7 rebuild 确定性（除 rebuilt_at）
# ---------------------------------------------------------------------------

def test_T7_rebuild_determinism(tmp_path):
    fix = _make_fixtures_dir(tmp_path)
    audit = tmp_path / "audit"
    out1 = tmp_path / "a.sqlite"
    out2 = tmp_path / "b.sqlite"
    assert run_szyyt.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out1),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0
    sqlite_store.rebuild(audit, out2)

    for table in ("crawl_runs", "observations", "events"):
        cols = [r[1] for r in sqlite3.connect(str(out1)).execute(
            f"PRAGMA table_info({table})").fetchall()]
        non_meta = [c for c in cols if c != "rebuilt_at"]
        q = ", ".join(non_meta)
        a = sqlite3.connect(str(out1)).execute(f"SELECT {q} FROM {table} ORDER BY 1").fetchall()
        b = sqlite3.connect(str(out2)).execute(f"SELECT {q} FROM {table} ORDER BY 1").fetchall()
        assert a == b, f"{table} not identical (excluding rebuilt_at)"


# ---------------------------------------------------------------------------
# T8 专用目录不混源
# ---------------------------------------------------------------------------

def test_T8_dedicated_dir_single_source(tmp_path):
    fix = _make_fixtures_dir(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    assert run_szyyt.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0

    conn = sqlite3.connect(str(out))
    runs = conn.execute("SELECT run_id, source FROM crawl_runs").fetchall()
    assert len(runs) == 1
    assert runs[0][1] == "szyyt"
    conn.close()

    # Manually drop a szdjy-*.ndjson run into the SAME dir -> that source gets
    # its own crawl_runs row; the szyyt run stays intact.
    szdjy_rid = "z" * 32
    szdjy_file = audit / f"szdjy-{szdjy_rid}.ndjson"
    home = (fix / "homepage.html").read_text(encoding="utf-8")
    ev = _offline_crawl_events(fix)[0].to_dict()
    line_ser = audit_log._json_line
    szdjy_file.write_text("".join([
        line_ser({"type": "run_header", "schema_version": 1, "run_id": szdjy_rid,
                  "source": "szdjy", "run_started_at": "2026-10-15T09:00:00+08:00",
                  "app_version": "t@1", "status": "STARTED"}).decode("utf-8"),
        line_ser({"type": "event", "schema_version": 1, "run_id": szdjy_rid, "seq": 0,
                  "obs_id": f"{szdjy_rid}:0", "source": "szdjy",
                  "source_url": ev.get("source_url"),
                  "observed_at": "2026-10-15T10:00:00+08:00", "event_json": ev,
                  "snapshot_hash": audit_log._snapshot_hash(ev)}).decode("utf-8"),
        line_ser({"type": "run_meta", "schema_version": 1, "run_id": szdjy_rid,
                  "source": "szdjy", "run_finished_at": "2026-10-15T09:01:00+08:00",
                  "outcome": "ok_with_output", "events_emitted": 1,
                  "page_errors": 0}).decode("utf-8"),
    ]), encoding="utf-8")

    out2 = tmp_path / "out2.sqlite"
    sqlite_store.rebuild(audit, out2)
    conn = sqlite3.connect(str(out2))
    rows = conn.execute("SELECT run_id, source FROM crawl_runs ORDER BY run_id").fetchall()
    assert len(rows) == 2
    srcs = sorted({r[1] for r in rows})
    assert srcs == ["szdjy", "szyyt"]
    conn.close()


# ---------------------------------------------------------------------------
# T9 run_id / 文件名 & _safe_prefix
# ---------------------------------------------------------------------------

def test_T9_run_id_and_filename(tmp_path):
    fix = _make_fixtures_dir(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    assert run_szyyt.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0

    assert audit_log._safe_prefix("szyyt") == "szyyt"   # audit_log.py:64-67
    ndjsons = list(audit.glob("*.ndjson"))
    assert len(ndjsons) == 1
    fname = ndjsons[0].name
    assert fname.startswith("szyyt-") and fname.endswith(".ndjson")
    uuid_part = fname[len("szyyt-"):-len(".ndjson")]
    assert len(uuid_part) == 32

    # run_id comes from start()/header, not the filename
    header = json.loads(ndjsons[0].read_text(encoding="utf-8").splitlines()[0])
    assert header["run_id"] == uuid_part
    replay = audit_log.replay(ndjsons[0])
    assert replay["run_id"] == header["run_id"]


# ---------------------------------------------------------------------------
# T10 状态 B：append_event 中途失败 -> abort_close -> incomplete -> query_eligible=0
# ---------------------------------------------------------------------------

def test_T10_state_b_append_mid_failure(tmp_path, monkeypatch):
    fix = _make_fixtures_dir(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"

    run_id, handle = audit_log.start(
        source="szyyt",
        started_at=audit_log.now_local_iso(),
        app_version="test@phase2-s1",
        directory=audit,
    )
    ndjson = audit / f"szyyt-{run_id}.ndjson"

    # 1) start() already ran (header written with the REAL _write_all, not
    #    counted). 2) Install the fault-injection patch AFTER start() returns.
    orig_write_all = audit_log._write_all          # save original reference
    counter = {"n": 0}

    def boom(fd, payload):
        counter["n"] += 1
        if counter["n"] == 3:
            raise OSError("simulated append write failure")
        return orig_write_all(fd, payload)          # 1st & 2nd succeed

    monkeypatch.setattr(audit_log, "_write_all", boom)

    # 3) crawl returns 3 events; append each.  The 3rd append raises OSError.
    events = _offline_crawl_events(fix)
    assert len(events) >= 3
    appended = 0
    with pytest.raises(OSError):
        for e in events:
            handle.append_event(e, audit_log.now_local_iso())
            appended += 1
    # 4) State B: abort_close() only, never finish().
    handle.abort_close()

    # NDJSON: 1 header + 2 successfully written event rows + NO run_meta
    rows = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["type"] == "run_header"
    event_rows = [r for r in rows if r["type"] == "event"]
    assert len(event_rows) == 2
    assert not any(r["type"] == "run_meta" for r in rows)

    # replay() -> incomplete
    r = audit_log.replay(ndjson)
    assert r["status"] == "incomplete"

    # rebuild: successfully written observations kept; run NOT query-eligible;
    # no events projected.
    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out))
    conn.row_factory = sqlite3.Row
    run = dict(conn.execute("SELECT * FROM crawl_runs").fetchone())
    assert run["query_eligible"] == 0
    assert run["audit_status"] == "incomplete"
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()

    # cleanup: undo the monkeypatch (pytest does this automatically at teardown)
