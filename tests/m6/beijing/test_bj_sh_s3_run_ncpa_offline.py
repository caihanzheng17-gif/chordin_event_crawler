"""BJ-SH-S3 — offline E2E + unit tests for run_ncpa_offline.py.

Drives the REAL ``scripts/run_ncpa_offline.py`` ``main()`` in its offline-only
mode (no network — every NCPA calendar payload comes from the frozen
``fixtures/ncpa/`` files on disk, parsed by the frozen ``ncpa.parse_calendar``).
The chain:

    fixtures/ncpa/calendar_2026_09/10/11.json
      -> ncpa.parse_calendar        -> DiscoveredSession list
      -> venue + window filter      -> NCPA actual halls only (BJ-SH-S3 §三.4)
      -> ncpa.calendar_to_events    -> List[Event]
      -> audit_log -> NDJSON -> sqlite_store.rebuild -> SQLite
      -> run_m4_s3_recommendations.run() (the production recommendation entry)

Target window 2026-11-22 .. 2026-12-21 (inclusive). Expected: 8 NCPA actual
sessions, 7 CLASSICAL, 7 VERIFIED, 7 recommendable, recommendation INCLUDED 7
(《魔笛》x6 + 安德谢夫斯基x1; 红旗歌舞团 stays unclassified / not
recommendable). 北京艺术中心 (incl. 《海盗》x2) and 台湖 must be filtered out
BEFORE ``calendar_to_events``.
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
import run_ncpa_offline as runtime  # noqa: E402

from chordins_core.sources import ncpa  # noqa: E402
from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
import run_m4_s3_recommendations as rec_entry  # noqa: E402

FIXTURES = Path(__file__).parents[3] / "chordins_core" / "fixtures" / "ncpa"

WINDOW_START = runtime.WINDOW_START
WINDOW_END = runtime.WINDOW_END


def _run(main_argv, tmp_path):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    audit.mkdir()
    code = runtime.main(list(main_argv) + [
        "--fixtures-dir", str(FIXTURES),
        "--audit-dir", str(audit), "--out", str(out),
    ])
    return code, audit, out


def _ndjson(audit: Path) -> Path:
    files = list(audit.glob("*.ndjson"))
    assert len(files) == 1, f"expected one NDJSON, got {files}"
    return files[0]


def _sqlite(path: Path):
    return sqlite3.connect(str(path))


def _event_rows(audit: Path) -> list:
    nd = _ndjson(audit)
    return [json.loads(line) for line in nd.read_text(encoding="utf-8").splitlines()
            if line.strip()]


# --------------------------------------------------------------------------- #
# 1) Venue filter (VNAME-derived campus/hall) excludes non-NCPA venues
# --------------------------------------------------------------------------- #

def test_venue_filter_excludes_bpac_and_taihu():
    all_s = []
    for month in ("2026-09", "2026-10", "2026-11"):
        all_s += ncpa.parse_calendar((FIXTURES / f"calendar_{month.replace('-', '_')}.json").read_bytes())
    # Sanity: the fixtures DO contain 北京艺术中心 and 台湖 sessions at all.
    campuses = {s.campus for s in all_s}
    assert "北京艺术中心" in campuses
    assert any("台湖" in (s.campus or "") for s in all_s)

    kept = runtime.filter_ncpa_sessions(all_s, WINDOW_START, WINDOW_END)
    # Every kept session is an NCPA actual hall inside the window.
    for s in kept:
        assert s.campus == ncpa.DEFAULT_VENUE
        assert s.venue_hall in runtime.NCPA_HALLS
        d = date(*map(int, s.show_date.split("-")))
        assert WINDOW_START <= d <= WINDOW_END
    # 北京艺术中心 / 台湖 never leak in; 海盗 (BPAC) is gone.
    assert not any(s.campus == "北京艺术中心" for s in kept)
    assert not any("台湖" in (s.campus or "") for s in kept)
    assert not any("海盗" in s.title for s in kept)


def test_venue_filter_filters_on_campus_hall_not_event_string():
    """Filter must be keyed on VNAME-derived campus/hall, not Event.venue string
    (北京艺术中心-露天剧场 would otherwise survive a venue-string gate)."""
    all_s = []
    for month in ("2026-09", "2026-10", "2026-11"):
        all_s += ncpa.parse_calendar((FIXTURES / f"calendar_{month.replace('-', '_')}.json").read_bytes())
    kept = runtime.filter_ncpa_sessions(all_s, WINDOW_START, WINDOW_END)
    # Regression: a synthetic BPAC open-air session must NOT pass.
    fake = ncpa.DiscoveredSession(
        title="t", campus="北京艺术中心", venue_hall="露天剧场",
        show_date="2026-11-25", play_time="19:30", product_id="x", source_url="")
    assert fake not in kept
    assert runtime.filter_ncpa_sessions([fake], WINDOW_START, WINDOW_END) == []
    # And a bare NCPA hall session passes.
    good = ncpa.DiscoveredSession(
        title="t", campus="国家大剧院", venue_hall="音乐厅",
        show_date="2026-11-25", play_time="19:30", product_id="x", source_url="")
    assert runtime.filter_ncpa_sessions([good], WINDOW_START, WINDOW_END) == [good]


# --------------------------------------------------------------------------- #
# 2) NCPA actual-venue 8 sessions built correctly
# --------------------------------------------------------------------------- #

def test_filtered_sessions_count_is_8():
    all_s = []
    for month in ("2026-09", "2026-10", "2026-11"):
        all_s += ncpa.parse_calendar((FIXTURES / f"calendar_{month.replace('-', '_')}.json").read_bytes())
    kept = runtime.filter_ncpa_sessions(all_s, WINDOW_START, WINDOW_END)
    assert len(kept) == 8

    def _title_dates():
        return sorted({(s.show_date, s.title) for s in kept})
    rows = _title_dates()
    # 魔笛 x6 (11-24..29) + 安德谢夫斯基 (11-29) + 红旗歌舞团 (11-22).
    assert sum(1 for _, t in rows if "魔笛" in t) == 6
    assert sum(1 for _, t in rows if "安德谢夫斯基" in t) == 1
    assert sum(1 for _, t in rows if "红旗歌舞团" in t) == 1
    assert len(rows) == 8


def test_events_built_with_expected_fields():
    all_s = []
    for month in ("2026-09", "2026-10", "2026-11"):
        all_s += ncpa.parse_calendar((FIXTURES / f"calendar_{month.replace('-', '_')}.json").read_bytes())
    kept = runtime.filter_ncpa_sessions(all_s, WINDOW_START, WINDOW_END)
    events = ncpa.calendar_to_events(kept, today=WINDOW_START)
    assert len(events) == 8
    for e in events:
        assert e.city == "北京"
        assert e.venue == ncpa.DEFAULT_VENUE
        assert e.venue_hall in runtime.NCPA_HALLS


# --------------------------------------------------------------------------- #
# 3) audit_log -> NDJSON -> SQLite chain is complete
# --------------------------------------------------------------------------- #

def test_main_offline_end_to_end(tmp_path):
    code, audit, out = _run(["--today", str(WINDOW_START)], tmp_path)
    assert code == 0

    nd = _ndjson(audit)
    rep = audit_log.replay(nd)
    assert rep["status"] == "complete"
    assert rep["corrupted_lines"] == 0
    assert rep["meta"]["source"] == "NCPA"
    assert len(rep["event_rows"]) == 8

    conn = _sqlite(out)
    assert conn.execute("SELECT COUNT(*) FROM crawl_runs").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 8
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 8
    conn.close()


def test_sqlite_projects_source_and_recommendable(tmp_path):
    code, audit, out = _run(["--today", str(WINDOW_START)], tmp_path)
    assert code == 0
    conn = _sqlite(out)
    rows = conn.execute(
        """SELECT e.event_name, e.event_date, e.music_scope, e.data_status,
                  e.is_recommendable, o.source
             FROM events e JOIN observations o ON e.latest_obs_id = o.obs_id
            ORDER BY e.event_date, e.start_time""").fetchall()
    conn.close()
    assert len(rows) == 8
    assert all(r[5] == "NCPA" for r in rows)

    by_name = {r[0]: r for r in rows}
    assert sum(1 for r in rows if r[3] == "VERIFIED") == 7
    assert sum(1 for r in rows if r[2] == "CLASSICAL") == 7
    assert sum(1 for r in rows if r[4] == 1) == 7
    # 红旗歌舞团 stays unclassified + not recommendable.
    hongqi = next(r for r in rows if "红旗歌舞团" in r[0])
    assert hongqi[2] is None
    assert hongqi[3] == "NEEDS_CHECK"
    assert hongqi[4] == 0
    # 魔笛 x6 and 安德谢夫斯基 are recommendable CLASSICAL.
    assert sum(1 for r in rows if "魔笛" in r[0] and r[4] == 1) == 6
    assert sum(1 for r in rows if "安德谢夫斯基" in r[0] and r[4] == 1) == 1


# --------------------------------------------------------------------------- #
# 4) The production recommendation entry consumes the NCPA data
# --------------------------------------------------------------------------- #

def test_recommendation_entry_consumes_ncpa(tmp_path):
    code, audit, out = _run(["--today", str(WINDOW_START)], tmp_path)
    assert code == 0
    nd = _ndjson(audit)

    output_dir = tmp_path / "rec_out"
    manifest = rec_entry.run([(nd, "NCPA", "OFFLINE_FIXTURE")], output_dir, WINDOW_START)

    assert manifest["rebuild"] == "PASS"
    assert manifest["counts"]["events_projected"] == 8
    assert manifest["counts"]["recommendable_rows"] == 7
    assert manifest["status_counts"].get("INCLUDED", 0) == 7

    csv_rows = _read_rec_csv(output_dir / "m4_s3_recommendations.csv")
    assert len(csv_rows) == 7
    assert all(r["source"] == "NCPA" for r in csv_rows)
    assert all(r["recommendation_status"] == "INCLUDED" for r in csv_rows)
    assert sum(1 for r in csv_rows if "魔笛" in r["event_name"]) == 6
    assert sum(1 for r in csv_rows if "安德谢夫斯基" in r["event_name"]) == 1
    # 红旗歌舞团 (unclassified / not recommendable) must NOT be recommended.
    assert not any("红旗歌舞团" in r["event_name"] for r in csv_rows)


def test_red_flag_concert_not_in_recommendation(tmp_path):
    code, audit, out = _run(["--today", str(WINDOW_START)], tmp_path)
    assert code == 0
    conn = _sqlite(out)
    n = conn.execute("SELECT COUNT(*) FROM events WHERE is_recommendable = 1").fetchone()[0]
    conn.close()
    assert n == 7  # only 魔笛 x6 + 安德谢夫斯基


# --------------------------------------------------------------------------- #
# 5) Offline never calls a real network function
# --------------------------------------------------------------------------- #

def test_offline_never_calls_network(monkeypatch, tmp_path):
    # ncpa exposes no network fetch used by the offline path; guard the URL open
    # that a live calendar/session fetch would rely on (must never be reached).
    import urllib.request
    def _boom(*args, **kwargs):
        raise AssertionError("a real network function was invoked")
    monkeypatch.setattr(urllib.request, "urlopen", _boom)

    code, audit, out = _run(["--today", str(WINDOW_START)], tmp_path)
    assert code == 0
    assert len(_event_rows(audit)) == 10  # run_header + 8 events + run_meta


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _read_rec_csv(path: Path) -> list:
    import csv
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
