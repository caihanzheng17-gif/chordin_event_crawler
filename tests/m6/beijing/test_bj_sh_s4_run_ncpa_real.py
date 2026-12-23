"""M6 — offline tests for scripts/run_ncpa_real.py (the NCPA real-mode runner).

These tests drive the REAL ``main()`` of the M6 real-mode runner, but never hit
the network: the month fetch is monkeypatched (``run_ncpa_real.GET_CALENDAR``)
to serve the frozen ``fixtures/ncpa/`` calendar payloads, exactly as the runner
would receive them from the live ``sources.ncpa.fetch_calendar``. The rest of
the chain (venue/window gate, ``calendar_to_events``, audit_log -> NDJSON ->
sqlite_store.rebuild) is identical to a real run.

Expected (matching the offline runner's proven 2026-11 fixture): 8 NCPA actual
sessions in [2026-11-22, 2026-12-21]; 7 CLASSICAL / 7 VERIFIED / 7
recommendable (《魔笛》 x6 + 安德谢夫斯基 x1); 红旗歌舞团 stays unclassified and
not recommendable.
"""
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR / 'm6' / 'beijing'))
import run_ncpa_real as runtime  # noqa: E402

from chordins_core.sources import ncpa  # noqa: E402
from chordins_core.pipeline import audit_log  # noqa: E402

FIXTURES = Path(__file__).parents[3] / "chordins_core" / "fixtures" / "ncpa"
WINDOW_START = runtime.WINDOW_START


def _fixture_sessions(month: str):
    path = FIXTURES / f"calendar_{month.replace('-', '_')}.json"
    if not path.is_file():
        return []
    return ncpa.parse_calendar(path.read_bytes(), month=month)


def _offline_fetch(month: str):
    """Injectable GET_CALENDAR that serves frozen fixtures (never the network)."""
    return _fixture_sessions(month)


# --- month derivation -------------------------------------------------------- #

def test_months_in_window_covers_overlapping_months():
    ms = runtime._months_in_window(
        date(2026, 11, 22), date(2026, 12, 21))
    assert ms == ["2026-11", "2026-12"]


def test_months_in_window_single_month():
    ms = runtime._months_in_window(date(2026, 12, 1), date(2026, 12, 31))
    assert ms == ["2026-12"]


def test_months_in_window_year_boundary():
    ms = runtime._months_in_window(date(2026, 12, 15), date(2027, 2, 1))
    assert ms == ["2026-12", "2027-01", "2027-02"]


# --- collect_sessions (venue + window gate over live-shaped months) ---------- #

def test_collect_sessions_filters_to_ncpa_halls_in_window():
    kept = runtime.collect_sessions(["2026-11"], fetch=_offline_fetch)
    assert len(kept) == 8
    for s in kept:
        assert s.campus == ncpa.DEFAULT_VENUE
        assert s.venue_hall in runtime.NCPA_HALLS
        d = date(*map(int, s.show_date.split("-")))
        assert runtime.WINDOW_START <= d <= runtime.WINDOW_END


def test_collect_sessions_empty_for_missing_month():
    # A transport-failed / missing month yields no sessions, no crash.
    assert runtime.collect_sessions(["2026-99"], fetch=lambda m: []) == []


def test_collect_sessions_rejects_absent_month_fixture():
    # No fixture for 2026-12 -> that month contributes nothing; 2026-11 -> 8.
    kept = runtime.collect_sessions(["2026-11", "2026-12"], fetch=_offline_fetch)
    assert len(kept) == 8


# --- audit_log -> NDJSON -> SQLite chain (offline) --------------------------- #

def _run(argv, tmp_path):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    audit.mkdir()
    code = runtime.main(list(argv) + ["--audit-dir", str(audit), "--out", str(out)])
    return code, audit, out


def test_main_offline_end_to_end(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "GET_CALENDAR", _offline_fetch)
    code, audit, out = _run(["--today", str(WINDOW_START)], tmp_path)
    assert code == 0

    nd = list(audit.glob("*.ndjson"))
    assert len(nd) == 1
    rep = audit_log.replay(nd[0])
    assert rep["status"] == "complete"
    assert rep["corrupted_lines"] == 0
    assert rep["meta"]["source"] == "NCPA"
    assert len(rep["event_rows"]) == 8

    conn = sqlite3.connect(str(out))
    assert conn.execute("SELECT COUNT(*) FROM crawl_runs").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 8
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 8
    conn.close()


def test_sqlite_projects_source_and_recommendable(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "GET_CALENDAR", _offline_fetch)
    code, audit, out = _run(["--today", str(WINDOW_START)], tmp_path)
    assert code == 0
    conn = sqlite3.connect(str(out))
    rows = conn.execute(
        """SELECT e.event_name, e.music_scope, e.data_status, e.is_recommendable,
                  o.source
             FROM events e JOIN observations o ON e.latest_obs_id = o.obs_id""").fetchall()
    conn.close()
    assert len(rows) == 8
    assert all(r[4] == "NCPA" for r in rows)
    assert sum(1 for r in rows if r[2] == "VERIFIED") == 7
    assert sum(1 for r in rows if r[1] == "CLASSICAL") == 7
    assert sum(1 for r in rows if r[3] == 1) == 7
    hongqi = next(r for r in rows if "红旗歌舞团" in r[0])
    assert hongqi[1] is None and hongqi[2] == "NEEDS_CHECK" and hongqi[3] == 0


def test_main_months_override(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "GET_CALENDAR", _offline_fetch)
    # Explicit --months still goes through the window gate; 2026-09/10 carry
    # no in-window NCPA hall, so only 2026-11 contributes its 8 sessions.
    code, audit, out = _run(
        ["--months", "2026-09,2026-10,2026-11", "--today", str(WINDOW_START)],
        tmp_path)
    assert code == 0
    conn = sqlite3.connect(str(out))
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 8
    conn.close()


# --- offline never reaches a real network function --------------------------- #

def test_offline_never_calls_network(monkeypatch, tmp_path):
    import urllib.request
    def _boom(*args, **kwargs):
        raise AssertionError("a real network function was invoked")
    monkeypatch.setattr(urllib.request, "urlopen", _boom)
    monkeypatch.setattr(runtime, "GET_CALENDAR", _offline_fetch)

    code, audit, out = _run(["--today", str(WINDOW_START)], tmp_path)
    assert code == 0
