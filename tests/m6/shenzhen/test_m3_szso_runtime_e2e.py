"""M3-S1 — SZSO first multi-source Runtime offline E2E, T1-T10 (M3-S1 §6).

Implements the offline Runtime chain tests around the new ``scripts/run_szso.py``
entry point, reusing the unchanged frozen ``sources.szso / pipeline.audit_log /
pipeline.sqlite_store``.  Fully offline (fixture-injected list/detail fetchers,
no network), dedicated tmp audit dirs, no existing fixture/test modified.

Scope (M3-S1 §6):
  T1  normal run produces events          -> ok_with_output, discovery=UNKNOWN,
                                             query_eligible=1, projection >= 1
  T2  normal run, zero events             -> ok_zero, query_eligible=1, 0 rows
  T3  Discovery completeness UNKNOWN      -> never COMPLETE, never auto-PARTIAL
  T4  other non-COMPLETE discovery        -> empty natural end stays UNKNOWN
                                             (R2-2: no COMPLETE from an empty
                                             page; no partial_failure from
                                             discovery=PARTIAL)
  T5  normal run + NDJSON log integrity   -> header/event/meta, snapshot hash,
                                             run_id consistency, corruption=0
  T8  append_event mid-run failure        -> State B abort_close, replay
                                             incomplete, query_eligible=0; the
                                             successfully-written observations are
                                             kept, but the incomplete run does not
                                             project them as canonical events
  T9  SQLite rebuild failure semantics    -> finish already done; rebuild errors
                                             alone; target untouched
  T10 replay / rebuild integrity          -> run_id reproducible, no corruption,
                                             deterministic projection

Route A (M3-S1 §4): the CLI always reports discovery=UNKNOWN because the existing
``szso.crawl/discover`` swallows all three discovery termination reasons and the
specific one is not observable.  We assert UNKNOWN (never COMPLETE / never
auto-PARTIAL) and that discovery=UNKNOWN / empty-end never selects
``partial_failure`` (M2 R2-2, M3-S0-R1 §4.2).
"""
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest

# scripts/ is at the repo root, two levels above this test file; add it to
# sys.path so `import run_szso` works regardless of the CWD.
SCRIPTS_DIR = Path(__file__).parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR / 'm6' / 'shenzhen'))
import run_szso  # noqa: E402

from chordins_core.models.event import Event  # noqa: E402
from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import recommend  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402


_PKG_ROOT = Path(__file__).parents[3]   # package root: chordin_event_crawler/chordin_event_crawler
_REAL_FIXTURES = _PKG_ROOT / "chordins_core" / "fixtures" / "szso"
_TODAY = date(2026, 9, 22)              # matches the adapter test REFERENCE_DATE
_ROUTE_A_DISCOVERY = "UNKNOWN"


# ---------------------------------------------------------------------------
# Fixture fabrication: a synthetic pid=305 list page that references exactly the
# real detail fixtures we want crawled, so crawl() is deterministic and offline.
# ---------------------------------------------------------------------------

def _make_fixtures_dir(tmp_path: Path, slugs, extra_lists=None) -> Path:
    """Write list305.html (referencing ``slugs``) + detail fixtures into a fresh
    tmp fixtures dir.

    ``extra_lists`` optionally maps e.g. {2: "<html with no infodetail rows>"} to
    serve an explicit page N (used to model an empty natural end)."""
    fix = tmp_path / "fixtures"
    fix.mkdir(exist_ok=True)

    rows = "\n".join(
        f'<a href="/infodetail.action?id={slug}&pid=305">{slug}标题</a>'
        for slug in slugs
    )
    (fix / "list305.html").write_text(
        f"<html><body>{rows}</body></html>", encoding="utf-8")

    for n, body in (extra_lists or {}).items():
        (fix / f"list_p{n}.html").write_text(body, encoding="utf-8")

    for slug in slugs:
        src = _REAL_FIXTURES / f"detail_{slug}.html"
        if src.exists():
            (fix / f"detail_{slug}.html").write_bytes(src.read_bytes())
    return fix


def _offline_crawl_events(fix: Path, today=_TODAY):
    """Return the List[Event] that the offline crawl produces (Route A)."""
    list_pages, detail_pages = run_szso._load_offline(fix)

    def fetch_list(url):
        try:
            return list_pages[url]
        except KeyError:
            from chordins_core.sources import szso
            raise szso.SZSOError(f"offline list page not provided: {url}") from None

    def fetch_detail(url):
        return detail_pages[url]

    from chordins_core.sources import szso
    return szso.crawl(fetch_list=fetch_list, fetch_detail=fetch_detail, today=today)


# ---------------------------------------------------------------------------
# T1 正常产生事件 -> ok_with_output, discovery=UNKNOWN, query_eligible=1
# ---------------------------------------------------------------------------

def test_T1_normal_run_produces_events(tmp_path):
    fix = _make_fixtures_dir(tmp_path, ["rakhlin"])   # Rakhlin: 3 sessions, 2027-01-09
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    rc = run_szso.main([
        "--offline", "--audit-dir", str(audit), "--out", str(out),
        "--fixtures-dir", str(fix), "--today", _TODAY.isoformat(),
    ])
    assert rc == 0

    ndjsons = sorted(audit.glob("szso-*.ndjson"))
    assert len(ndjsons) == 1
    ndjson = ndjsons[0]

    events = _offline_crawl_events(fix)
    assert len(events) == 3                    # Rakhlin splits into 3 sessions
    rows = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()]
    event_rows = [r for r in rows if r["type"] == "event"]
    assert len(event_rows) == len(events) == 3

    conn = sqlite3.connect(str(out))
    runs = conn.execute("SELECT COUNT(*) FROM crawl_runs").fetchone()[0]
    obs = conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
    evs = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    conn.close()
    assert runs == 1
    assert obs == 3
    assert evs == 3


# ---------------------------------------------------------------------------
# T2 正常零事件 -> ok_zero, query_eligible=1, 0 rows
# ---------------------------------------------------------------------------

def test_T2_normal_run_zero_events(tmp_path):
    # bruckner date 2026-09-04 < today 2026-09-22 -> all filtered as past.
    fix = _make_fixtures_dir(tmp_path, ["bruckner"])
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    assert run_szso.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0

    events = _offline_crawl_events(fix)
    assert events == []                        # 0 events built (all past)

    ndjson = next(audit.glob("szso-*.ndjson"))
    r = audit_log.replay(ndjson)
    assert r["status"] == "complete"
    assert r["meta"]["outcome"] == "ok_zero"
    assert r["meta"]["events_emitted"] == 0

    conn = sqlite3.connect(str(out)); conn.row_factory = sqlite3.Row
    run = dict(conn.execute("SELECT * FROM crawl_runs").fetchone())
    assert run["outcome"] == "ok_zero"
    assert run["query_eligible"] == 1          # valid empty output row
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# T3 Discovery completeness 状态 UNKNOWN
# ---------------------------------------------------------------------------

def test_T3_discovery_status_unknown_never_complete_or_auto_partial(tmp_path, capsys):
    fix = _make_fixtures_dir(tmp_path, ["rakhlin"])
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    assert run_szso.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0

    captured = capsys.readouterr().out
    # Route A: the CLI reports discovery=UNKNOWN, and only that.
    assert "DISCOVERY     : UNKNOWN" in captured
    # We do NOT auto-claim COMPLETE nor auto-map PARTIAL.
    assert "DISCOVERY     : COMPLETE" not in captured
    assert "DISCOVERY     : PARTIAL" not in captured

    # The reported source-level discovery constant is UNKNOWN on every run.
    assert run_szso._DISCOVERY_STATUS_ROUTE_A == "UNKNOWN"

    # Outcome is the event-driven ok_with_output — discovery UNKNOWN never
    # becomes partial_failure.
    ndjson = next(audit.glob("szso-*.ndjson"))
    assert audit_log.replay(ndjson)["meta"]["outcome"] == "ok_with_output"


# ---------------------------------------------------------------------------
# T4 其他非 COMPLETE Discovery：空页自然停，仍 UNKNOWN，绝不 partial_failure
# ---------------------------------------------------------------------------

def test_T4_empty_page_natural_end_stays_unknown(tmp_path, capsys):
    # Page 2 is served but contains ZERO infodetail rows -> discovery stops by
    # ``if not rows: break`` (szso.py:822-823).  This is an "empty page end".
    # Without an authority pagination contract we must NOT claim COMPLETE from an
    # empty page (M2 R2-2); Route A reports UNKNOWN.
    fix = _make_fixtures_dir(
        tmp_path, ["rakhlin"],
        extra_lists={2: "<html><body>（无更多演出）</body></html>"})
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    assert run_szso.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0

    captured = capsys.readouterr().out
    assert "DISCOVERY     : UNKNOWN" in captured
    assert "DISCOVERY     : COMPLETE" not in captured

    # Even though discovery "ended at an empty page", outcome stays the
    # event-driven ok_with_output — never partial_failure.
    ndjson = next(audit.glob("szso-*.ndjson"))
    meta = audit_log.replay(ndjson)["meta"]
    assert meta["outcome"] == "ok_with_output"
    assert meta["page_errors"] == 0


# ---------------------------------------------------------------------------
# T5 正常运行 + NDJSON 日志完整性
# ---------------------------------------------------------------------------

def test_T5_ndjson_log_integrity(tmp_path):
    fix = _make_fixtures_dir(tmp_path, ["rakhlin"])
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    assert run_szso.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0

    ndjson = next(audit.glob("szso-*.ndjson"))
    rows = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()]

    header = rows[0]
    assert header["type"] == "run_header"
    assert header["status"] == "STARTED"
    assert header["source"] == "szso"
    run_id = header["run_id"]

    event_rows = [r for r in rows if r["type"] == "event"]
    assert len(event_rows) == 3
    for i, r in enumerate(event_rows):
        assert r["run_id"] == run_id
        assert r["obs_id"] == f"{run_id}:{i}"            # audit_log.py:141
        assert r["source"] == "szso"
        recomputed = audit_log._snapshot_hash(r["event_json"])
        assert r["snapshot_hash"] == recomputed           # audit_log.py:101-104

    meta = rows[-1]
    assert meta["type"] == "run_meta"
    assert meta["outcome"] in audit_log.OUTCOMES
    assert meta["outcome"] == "ok_with_output"
    assert meta["events_emitted"] == len(event_rows) == 3
    assert meta["page_errors"] == 0

    # replay agrees: no corruption, run_id reproducible.
    r = audit_log.replay(ndjson)
    assert r["status"] == "complete"
    assert r["run_id"] == run_id
    assert r["corrupted_lines"] == 0


# ---------------------------------------------------------------------------
# T7/support: sqlite snapshot consistency (is_recommendable derived) + SQLite
# ---------------------------------------------------------------------------

def test_T5b_sqlite_is_recommendable_consistent(tmp_path):
    fix = _make_fixtures_dir(tmp_path, ["rakhlin"])
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    assert run_szso.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0

    conn = sqlite3.connect(str(out)); conn.row_factory = sqlite3.Row
    for r in conn.execute("SELECT event_json, is_recommendable FROM observations"):
        ev = json.loads(r["event_json"])
        expected = 1 if recommend.is_recommendable(Event(**ev)) else 0
        assert r["is_recommendable"] == expected
    conn.close()


# ---------------------------------------------------------------------------
# T8 状态 B：append_event 中途失败 -> abort_close -> incomplete -> query_eligible=0
# ---------------------------------------------------------------------------

def test_T8_state_b_append_mid_failure(tmp_path, monkeypatch):
    fix = _make_fixtures_dir(tmp_path, ["rakhlin"])   # crawl returns 3 events
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"

    # write sequence through main(): start() writes the header (write #1), then
    # each append writes one event line.  Fail on write #3 -> second event append
    # fails -> State B (events_recorded==1) -> abort_close, never finish.
    orig_write_all = audit_log._write_all
    counter = {"n": 0}

    def boom(fd, payload):
        counter["n"] += 1
        if counter["n"] == 3:
            raise OSError("simulated append write failure")
        return orig_write_all(fd, payload)           # 1st & 2nd succeed

    monkeypatch.setattr(audit_log, "_write_all", boom)
    rc = run_szso.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 3                                    # CLI non-zero on State B

    ndjson = next(audit.glob("szso-*.ndjson"))
    rows = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["type"] == "run_header"
    event_rows = [r for r in rows if r["type"] == "event"]
    assert len(event_rows) == 1                       # only the 1st append landed
    assert not any(r["type"] == "run_meta" for r in rows)   # abort, no meta

    r = audit_log.replay(ndjson)
    assert r["status"] == "incomplete"

    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out)); conn.row_factory = sqlite3.Row
    run = dict(conn.execute("SELECT * FROM crawl_runs").fetchone())
    assert run["query_eligible"] == 0
    assert run["audit_status"] == "incomplete"
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# T8b 状态 B：第一次 append_event 即失败（R2）
#   crawl 正常返回 Event，但第一次 append 抛异常 -> State B abort_close，
#   replay incomplete，无 run_meta，query_eligible=0，
#   且不得误报 State A / full_failure。
# ---------------------------------------------------------------------------

def test_T8b_state_b_first_append_failure(tmp_path, monkeypatch, capsys):
    fix = _make_fixtures_dir(tmp_path, ["rakhlin"])   # crawl returns 3 events
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"

    # write sequence through main(): start() writes the header (write #1), then
    # each append writes one event line.  Fail on write #2 -> the FIRST append
    # raises (events_recorded==0), which must still be State B (abort), never
    # State A / full_failure.
    orig_write_all = audit_log._write_all
    counter = {"n": 0}

    def boom(fd, payload):
        counter["n"] += 1
        if counter["n"] == 2:
            raise OSError("simulated first append write failure")
        return orig_write_all(fd, payload)            # header write succeeds

    monkeypatch.setattr(audit_log, "_write_all", boom)
    rc = run_szso.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 3                                    # CLI non-zero on State B

    # The termination log must say State B, NOT State A / full_failure.
    captured = capsys.readouterr().err
    assert "state-B abort_close -> incomplete" in captured
    assert "state-A full_failure" not in captured

    ndjson = next(audit.glob("szso-*.ndjson"))
    rows = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["type"] == "run_header"
    event_rows = [r for r in rows if r["type"] == "event"]
    assert len(event_rows) == 0                       # no append ever landed
    assert not any(r["type"] == "run_meta" for r in rows)   # abort, no meta

    r = audit_log.replay(ndjson)
    assert r["status"] == "incomplete"

    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out)); conn.row_factory = sqlite3.Row
    run = dict(conn.execute("SELECT * FROM crawl_runs").fetchone())
    assert run["query_eligible"] == 0
    assert run["audit_status"] == "incomplete"
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# T9b 状态 A：szso.crawl() 在返回 Event 前抛异常（R3）
#   不应追加任何 Event；正常时生成 full_failure run_meta；replay 完整；
#   query_eligible 按既有 M2 语义；不得错误进入 State B。
# ---------------------------------------------------------------------------

def test_T9b_state_a_crawl_full_failure(tmp_path, monkeypatch, capsys):
    # Reference a detail slug that has NO fixture -> fetch_detail raises
    # KeyError inside crawl() after discovery, before any Event is built.
    fix = _make_fixtures_dir(tmp_path, ["missing_detail"])
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"

    rc = run_szso.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 3                                    # CLI non-zero on State A

    # The termination log must say State A / full_failure, NOT State B.
    captured = capsys.readouterr().err
    assert "state-A full_failure -> complete(0 events)" in captured
    assert "state-B abort_close" not in captured

    ndjson = next(audit.glob("szso-*.ndjson"))
    rows = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["type"] == "run_header"
    assert not any(r["type"] == "event" for r in rows)      # no events appended
    meta = [r for r in rows if r["type"] == "run_meta"]
    assert len(meta) == 1                                  # full run_meta written
    assert meta[0]["outcome"] == "full_failure"
    assert meta[0]["events_emitted"] == 0

    r = audit_log.replay(ndjson)
    assert r["status"] == "complete"                       # finish -> complete

    # M2 semantic: full_failure with a full finish may still be query-eligible,
    # but 0 observations -> 0 events projected.  Rebuild in the test to prove it
    # (the CLI's failure path exits without rebuilding, mirroring run_szyyt).
    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out)); conn.row_factory = sqlite3.Row
    run = dict(conn.execute("SELECT * FROM crawl_runs").fetchone())
    assert run["outcome"] == "full_failure"
    assert run["query_eligible"] == 1                       # log structure qualifies
    assert run["audit_status"] == "complete"
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# T9 SQLite rebuild 失败语义：收尾已完成，rebuild 单独报错，目标不动
# ---------------------------------------------------------------------------

def test_T9_rebuild_failure_keeps_finished_audit(tmp_path, monkeypatch):
    fix = _make_fixtures_dir(tmp_path, ["rakhlin"])
    audit = tmp_path / "audit"

    # Point --out into a non-existent directory that is NOT auto-created, so
    # sqlite_store.rebuild cannot create its temp DB and raises.  The NDJSON
    # finish() must already have completed before rebuild is attempted.
    bad_out = str(tmp_path / "does_not_exist" / "x.sqlite")
    rc = run_szso.main(
        ["--offline", "--audit-dir", str(audit), "--out", bad_out,
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 2                                    # rebuild failure exit code

    # The audit NDJSON was still fully finished (finish ran before rebuild).
    ndjson = next(audit.glob("szso-*.ndjson"))
    r = audit_log.replay(ndjson)
    assert r["status"] == "complete"
    assert r["meta"]["outcome"] == "ok_with_output"
    assert r["corrupted_lines"] == 0

    # Rebuild itself raises (bad output path) and leaves no target file.
    with pytest.raises(Exception):
        sqlite_store.rebuild(audit, bad_out)
    assert not Path(bad_out).exists()


# ---------------------------------------------------------------------------
# T10 replay / rebuild 完整性：run_id 可复现、无 corrupt、投影确定性
# ---------------------------------------------------------------------------

def test_T10_replay_and_rebuild_determinism(tmp_path):
    fix = _make_fixtures_dir(tmp_path, ["rakhlin"])
    audit = tmp_path / "audit"
    out1 = tmp_path / "a.sqlite"
    out2 = tmp_path / "b.sqlite"
    assert run_szso.main(
        ["--offline", "--audit-dir", str(audit), "--out", str(out1),
         "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0
    sqlite_store.rebuild(audit, out2)   # second, independent rebuild

    ndjson = next(audit.glob("szso-*.ndjson"))
    r1 = audit_log.replay(ndjson)
    r2 = audit_log.replay(ndjson)
    # replay is reproducible: same run_id, same events, no corruption.
    assert r1["run_id"] == r2["run_id"]
    assert r1["status"] == "complete"
    assert r1["corrupted_lines"] == 0
    assert r1["events"] == r2["events"]

    # Projection is deterministic across two independent rebuilds (excluding the
    # volatile rebuilt_at column).
    for table in ("crawl_runs", "observations", "events"):
        cols = [x[1] for x in sqlite3.connect(str(out1)).execute(
            f"PRAGMA table_info({table})").fetchall()]
        non_meta = [c for c in cols if c != "rebuilt_at"]
        q = ", ".join(non_meta)
        a = sqlite3.connect(str(out1)).execute(f"SELECT {q} FROM {table} ORDER BY 1").fetchall()
        b = sqlite3.connect(str(out2)).execute(f"SELECT {q} FROM {table} ORDER BY 1").fetchall()
        assert a == b, f"{table} not identical (excluding rebuilt_at)"
