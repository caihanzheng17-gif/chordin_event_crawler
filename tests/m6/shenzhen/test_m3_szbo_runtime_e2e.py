"""M3-S3-S1 — SZBO 3rd-source Runtime offline E2E, scenarios E1-E9.

All scenarios drive ``scripts/run_szbo.py`` main() (the ONLY SZBO Runtime entry)
with ``--offline --fixtures-dir`` and a fixed ``--today`` inside the real
fixture window.  Fully offline, dedicated tmp audit dirs, no network, no
existing fixture/test modified.  State machines use the real frozen
``sources.szbo / pipeline.audit_log / pipeline.sqlite_store``.

Scope (M3-S3-S0 §6.2 + M3-S3-S1 §10 corrections):
  E1  normal run, full fixture set            -> ok_with_output, discovery=UNKNOWN,
                                                 detail=FULL, q=1, 8 events
  E2  normal run, zero output (today outside window) -> ok_zero, q=1, 0 rows
  E3  Discovery completeness UNKNOWN          -> never COMPLETE
  E4  State A  crawl() raised (malformed calendar)  -> full_failure, 0 events
  E5  State B  append mid-run failure         -> abort_close, incomplete, q=0
  E6  State B  FIRST append failure           -> State B (not A), obs 0, q=0
  E7  rebuild failure                          -> finish complete, rebuild alone errors
  E8  replay / rebuild determinism
  E9  detail: FULL / DEGRADED / UNKNOWN (Route-X)

State-A injection NOTE (M3-S3-S0 §10-2): a malformed calendar body makes
szbo.parse_calendar -> _decode_d raise SzboError OUTSIDE discover's per-month
try (which only wraps the fetch), so crawl() propagates it to the Runtime.
sessions_fetch/prices_fetch raising SzboError are swallowed by the adapter and
cannot produce State A — E4 therefore uses the calendar path Themes valid
exception-boundary injection for the Runtime.
"""
import json
import shutil
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest

# scripts/ is two levels above this test file; add it so `import run_szbo` works.
SCRIPTS_DIR = Path(__file__).parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR / 'm6' / 'shenzhen'))
import run_szbo  # noqa: E402

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402

_PKG_ROOT = Path(__file__).parents[3]
_REAL_FIX = _PKG_ROOT / "chordins_core" / "fixtures" / "szbo"
_TODAY = date(2026, 10, 14)          # inside the cal_2026-10..2027-01 fixture window

# The 8 音乐会 productions on the calendar fixtures and their session ids.
_CONCERT_TICKETS = {"24255", "24344", "24357", "24090", "24238", "24216", "24316", "24379"}
_CONCERT_SESSION_IDS = {"955245", "955523", "955556", "954692",
                        "955166", "955127", "955447", "955583"}

_EMPTY_PRICES = ('{"d":"{\\"errcode\\":\\"0\\",\\"errmsg\\":\\"ok\\",'
                 '\\"prices\\":[]}"}')


# ---------------------------------------------------------------------------
# Fixture staging (copies the real repo fixtures into a tmp dir, with an
# optional mutation).  Tests use ONLY copies in pytest tmp dirs — the real
# fixtures/szbo directory is never written.
# ---------------------------------------------------------------------------

def _copy_calendars(dst: Path):
    for f in _REAL_FIX.glob("cal_*.json"):
        shutil.copy(f, dst / f.name)


def _copy_sessions(dst: Path):
    for f in _REAL_FIX.glob("sessions_*.json"):
        shutil.copy(f, dst / f.name)


def _copy_prices(dst: Path, drop: set = None):
    for f in _REAL_FIX.glob("prices_*.json"):
        sid = f.stem[len("prices_"):]
        if drop and sid in drop:
            continue
        shutil.copy(f, dst / f.name)


def _stage_concert_fixtures(tmp_path: Path, *, drop_prices=None, empty_prices=False) -> Path:
    """Build a tmp fixtures dir with the calendar + sessions + prices fixtures.

    ``drop_prices``: session ids whose price fixture is omitted (-> offline
    price fetch raises -> that session degrades to UNKNOWN).  ``empty_prices``:
    write empty-prices bodies for the 8 concert sessions (no valid supplement,
    no failure)."""
    fix = tmp_path / "fixtures"
    fix.mkdir(exist_ok=True)
    _copy_calendars(fix)
    _copy_sessions(fix)
    _copy_prices(fix, drop=drop_prices)
    if empty_prices:
        for sid in _CONCERT_SESSION_IDS:
            (fix / f"prices_{sid}.json").write_text(_EMPTY_PRICES, encoding="utf-8")
    return fix


# ---------------------------------------------------------------------------
# E1 正常有输出 -> ok_with_output, discovery=UNKNOWN, detail=FULL
# ---------------------------------------------------------------------------

def test_E1_normal_run_produces_events(tmp_path):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    fix = _stage_concert_fixtures(tmp_path)
    rc = run_szbo.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                        "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 0

    _, rows = _read_ndjson(audit)
    event_rows = [r for r in rows if r["type"] == "event"]
    assert len(event_rows) == 8
    meta = rows[-1]
    assert meta["type"] == "run_meta"
    assert meta["outcome"] == "ok_with_output"
    assert meta["events_emitted"] == 8

    conn = sqlite3.connect(str(out))
    run = dict(zip(("outcome", "query_eligible"),
                   conn.execute("SELECT outcome,query_eligible FROM crawl_runs").fetchone()))
    obs = conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
    evs = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    conn.close()
    assert run["outcome"] == "ok_with_output"
    assert run["query_eligible"] == 1
    assert obs == 8 and evs == 8


# ---------------------------------------------------------------------------
# E2 正常零输出 -> ok_zero (today outside the fixture window -> all past)
# ---------------------------------------------------------------------------

def test_E2_normal_run_zero_events(tmp_path, capsys):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    fix = _stage_concert_fixtures(tmp_path)
    # 2027-06-01 is beyond every fixture date -> _is_past filters everything.
    rc = run_szbo.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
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
    obs = conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
    conn.close()
    assert run["outcome"] == "ok_zero"
    assert run["query_eligible"] == 1     # valid empty output row
    assert obs == 0


# ---------------------------------------------------------------------------
# E3 Discovery COMPLETENESS UNKNOWN 且绝不 COMPLETE
# ---------------------------------------------------------------------------

def test_E3_discovery_unknown_never_complete(tmp_path, capsys):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    fix = _stage_concert_fixtures(tmp_path)
    assert run_szbo.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                          "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0
    captured = capsys.readouterr().out
    assert "DISCOVERY     : UNKNOWN" in captured
    assert "DISCOVERY     : COMPLETE" not in captured
    assert "DISCOVERY     : PARTIAL" not in captured


# ---------------------------------------------------------------------------
# E4 State A：crawl() 抛异常（畸形 calendar body -> 未捕获的解析失败）
# ---------------------------------------------------------------------------

def test_E4_state_a_crawl_full_failure(tmp_path, capsys):
    # A tmp fixtures dir whose first-month calendar is MALFORMED JSON.  discover
    # (2026-10) -> parse_calendar -> _decode_d raises SzboError outside the
    # per-month try (which wraps only the fetch) -> crawl() raises -> State A.
    fix = tmp_path / "fixtures"
    fix.mkdir(exist_ok=True)
    (fix / "cal_2026-10.json").write_text("this is not valid json {{", encoding="utf-8")
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"

    rc = run_szbo.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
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
# E5 State B：中途 append 失败 -> abort_close, incomplete, query_eligible=0
# ---------------------------------------------------------------------------

def test_E5_state_b_append_mid_failure(tmp_path, monkeypatch):
    fix = _stage_concert_fixtures(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"

    # write sequence: start() writes header (#1), each append one line.
    # Fail on write #3 -> the SECOND append fails (first landed) -> State B.
    orig = audit_log._write_all
    counter = {"n": 0}

    def boom(fd, payload):
        counter["n"] += 1
        if counter["n"] == 3:
            raise OSError("simulated append write failure")
        return orig(fd, payload)

    monkeypatch.setattr(audit_log, "_write_all", boom)
    rc = run_szbo.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                        "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 3

    ndjson, rows = _read_ndjson(audit)
    assert len([r for r in rows if r["type"] == "event"]) == 1      # only 1st landed
    assert not any(r["type"] == "run_meta" for r in rows)           # abort, no meta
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
# E6 State B：FIRST append 失败 -> 也必须是 State B，不得 State A
# ---------------------------------------------------------------------------

def test_E6_state_b_first_append_failure(tmp_path, monkeypatch, capsys):
    fix = _stage_concert_fixtures(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"

    orig = audit_log._write_all
    counter = {"n": 0}

    def boom(fd, payload):
        counter["n"] += 1
        if counter["n"] == 2:                  # header (#1) ok, first append fails
            raise OSError("simulated first append write failure")
        return orig(fd, payload)

    monkeypatch.setattr(audit_log, "_write_all", boom)
    rc = run_szbo.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                        "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 3

    captured = capsys.readouterr()
    assert "state-B abort_close -> incomplete" in captured.err
    assert "state-A full_failure" not in captured.err

    ndjson, rows = _read_ndjson(audit)
    assert not any(r["type"] == "event" for r in rows)
    assert not any(r["type"] == "run_meta" for r in rows)
    assert audit_log.replay(ndjson)["status"] == "incomplete"

    sqlite_store.rebuild(audit, out)
    conn = sqlite3.connect(str(out)); conn.row_factory = sqlite3.Row
    run = conn.execute("SELECT * FROM crawl_runs").fetchone()
    assert run["query_eligible"] == 0
    assert run["audit_status"] == "incomplete"
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    conn.close()


# ---------------------------------------------------------------------------
# E7 rebuild 失败：收尾已完成，rebuild 单独报错，目标不动，NDJSON 完整
# ---------------------------------------------------------------------------

def test_E7_rebuild_failure_keeps_finished_audit(tmp_path, monkeypatch):
    fix = _stage_concert_fixtures(tmp_path)
    audit = tmp_path / "audit"
    bad_out = str(tmp_path / "does_not_exist" / "x.sqlite")   # dir not created

    rc = run_szbo.main(["--offline", "--audit-dir", str(audit), "--out", bad_out,
                        "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 2                                    # rebuild failure exit code

    ndjson, rows = _read_ndjson(audit)
    r = audit_log.replay(ndjson)
    assert r["status"] == "complete"                  # finish ran before rebuild
    assert r["meta"]["outcome"] == "ok_with_output"
    assert r["corrupted_lines"] == 0

    with pytest.raises(Exception):
        sqlite_store.rebuild(audit, bad_out)
    assert not Path(bad_out).exists()


# ---------------------------------------------------------------------------
# E8 replay / rebuild 确定性
# ---------------------------------------------------------------------------

def test_E8_replay_and_rebuild_determinism(tmp_path):
    fix = _stage_concert_fixtures(tmp_path)
    audit = tmp_path / "audit"
    out1 = tmp_path / "a.sqlite"
    out2 = tmp_path / "b.sqlite"
    assert run_szbo.main(["--offline", "--audit-dir", str(audit), "--out", str(out1),
                          "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()]) == 0
    sqlite_store.rebuild(audit, out2)                 # independent second rebuild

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
# E9 detail 三态（Route-X）
# ---------------------------------------------------------------------------

def test_E9a_detail_full(tmp_path, capsys):
    fix = _stage_concert_fixtures(tmp_path)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    rc = run_szbo.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                        "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 0
    captured = " ".join(capsys.readouterr().out.split())
    assert "DETAIL : FULL" in captured
    assert "valid=8" in captured and "failures=0" in captured


def test_E9b_detail_degraded(tmp_path, capsys):
    # 24255 -> session 955245 price fixture omitted -> that event degrades to
    # UNKNOWN, the other 7 stay ON_SALE -> one confirmed failure -> DEGRADED.
    fix = _stage_concert_fixtures(tmp_path, drop_prices={"955245"})
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    rc = run_szbo.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                        "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 0
    captured = capsys.readouterr().out
    assert "DETAIL        : DEGRADED" in captured
    assert "failures=1" in " ".join(captured.split())


def test_E9c_detail_unknown(tmp_path, capsys):
    # All 8 concert price fixtures return empty-prices bodies -> every price
    # call succeeds but produces no valid supplement -> UNKNOWN (no failure).
    fix = _stage_concert_fixtures(tmp_path, empty_prices=True)
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    rc = run_szbo.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                        "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 0
    captured = " ".join(capsys.readouterr().out.split())
    assert "DETAIL : UNKNOWN" in captured
    assert "valid=0" in captured and "failures=0" in captured


def test_E9d_detail_degraded_from_malformed_price_body(tmp_path, capsys):
    # One concert's price body (24255 -> session 955245) is MALFORMED JSON.
    # szbo.parse_prices raises -> the Route-X wrapper counts a confirmed
    # enrichment failure (failures=1) and re-raises so the adapter still
    # degrades that session -> detail=DEGRADED (NOT silently UNKNOWN).
    fix = _stage_concert_fixtures(tmp_path)
    (fix / "prices_955245.json").write_text("this is not valid json {{", encoding="utf-8")
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"

    rc = run_szbo.main(["--offline", "--audit-dir", str(audit), "--out", str(out),
                        "--fixtures-dir", str(fix), "--today", _TODAY.isoformat()])
    assert rc == 0                                # degradation is survived, not a failure
    captured = " ".join(capsys.readouterr().out.split())
    assert "DETAIL : DEGRADED" in captured
    assert "valid=7" in captured and "failures=1" in captured

    # 8 events still built and projected; the degraded session is UNKNOWN, the
    # others ON_SALE — the malformed body did NOT abort the run.
    conn = sqlite3.connect(str(out))
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 8
    statuses = [r[0] for r in conn.execute("SELECT ticket_status FROM events")]
    conn.close()
    assert statuses.count("ON_SALE") == 7
    assert statuses.count("UNKNOWN") == 1


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _read_ndjson(audit_dir):
    files = sorted(Path(audit_dir).glob("szbo-*.ndjson"))
    assert len(files) == 1
    rows = [json.loads(l) for l in files[0].read_text(encoding="utf-8").splitlines()]
    return files[0], rows
