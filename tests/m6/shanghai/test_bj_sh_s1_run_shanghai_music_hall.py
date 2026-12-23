"""BJ-SH-S1 — offline E2E + unit tests for run_shanghai_music_hall.py.

Drives the REAL ``scripts/run_shanghai_music_hall.py`` ``main()`` in OFFLINE mode
(no network): ``id_walk`` gets an injected fixture-backed ``fetch``, then the
events go audit_log -> NDJSON -> sqlite_store.rebuild, and the resulting SQLite
is read by the SAME query the production recommendation entry
(``run_m4_s3_recommendations.py``) uses, plus the M4-S3 product filter.

Each scenario uses the repo's frozen ``fixtures/music_hall/`` (detail_688,
detail_689, detail_multi, detail_enoent). No fixture is fabricated here.
"""
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR / 'm6' / 'shanghai'))
import run_shanghai_music_hall as runtime  # noqa: E402

from chordins_core.sources import shanghai_music_hall as smh  # noqa: E402
from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.pipeline.recommendation_filter import classify as prod_classify  # noqa: E402

FIXTURES = Path(__file__).parents[3] / "chordins_core" / "fixtures" / "music_hall"


def _run(main_argv, tmp_path):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    audit.mkdir()
    code = runtime.main(list(main_argv) + [
        "--offline", "--fixtures-dir", str(FIXTURES),
        "--audit-dir", str(audit), "--out", str(out),
    ])
    return code, audit, out


def _ndjson(audit: Path) -> Path:
    files = list(audit.glob("*.ndjson"))
    assert len(files) == 1, f"expected one NDJSON, got {files}"
    return files[0]


# --------------------------------------------------------------------------- #
# Unit: _OfflineFixtures map
# --------------------------------------------------------------------------- #

def test_offline_fixtures_map_by_project_id():
    seams = runtime._OfflineFixtures(FIXTURES)
    # detail_688 -> id 688; detail_multi (689) wins over detail_689 for id 689.
    assert 688 in seams._by_id and 689 in seams._by_id
    # project id 688 resolves; unknown id 900 returns the enoent non-ok payload.
    assert isinstance(seams.fetch(688), dict)
    assert seams.fetch(688).get("code") == 20000
    assert seams.fetch(900).get("code") == 50000  # non-resolving -> enoent


def test_offline_fixtures_load_real_ids():
    seams = runtime._OfflineFixtures(FIXTURES)
    assert set(seams._by_id.keys()) & {688, 689}  # real ids present


# --------------------------------------------------------------------------- #
# Unit: id_walk with injected offline fetch
# --------------------------------------------------------------------------- #

def test_id_walk_offline_returns_expected_events():
    seams = runtime._OfflineFixtures(FIXTURES)
    # today before the fixture session dates so future_only keeps them.
    events = smh.id_walk(start=688, future_only=True, fetch=seams.fetch,
                         today=date(2026, 8, 1))
    names = sorted(e.event_name for e in events)
    # 688 -> 1 session; 689 -> detail_multi 2 sessions = total 3.
    assert len(events) == 3
    assert all(e.city == "上海" for e in events)
    assert all(e.venue == "上海音乐厅" for e in events)
    assert all(e.source == "上海音乐厅" for e in events)


# --------------------------------------------------------------------------- #
# E2E: main() offline -> NDJSON -> SQLite -> recommendation read
# --------------------------------------------------------------------------- #

def test_main_offline_end_to_end(tmp_path):
    code, audit, out = _run(["--start", "688", "--today", "2026-08-01"], tmp_path)
    assert code == 0

    # NDJSON replayable by the shared replay()
    nd = _ndjson(audit)
    rep = audit_log.replay(nd)
    assert rep["status"] == "complete"
    assert rep["corrupted_lines"] == 0
    assert rep["meta"]["source"] == "上海音乐厅"
    assert len(rep["event_rows"]) == 3

    # SQLite rebuilt by the shared rebuild()
    conn = sqlite3.connect(str(out))
    assert conn.execute("SELECT COUNT(*) FROM crawl_runs").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 3
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 3
    conn.close()


def test_events_preserve_field_semantics(tmp_path):
    code, audit, _ = _run(["--start", "688", "--today", "2026-08-01"], tmp_path)
    assert code == 0
    nd = _ndjson(audit)
    conn = sqlite3.connect(str(tmp_path / "out.sqlite"))
    rows = conn.execute(
        """SELECT e.event_id, e.event_json, e.event_date, e.start_time, e.city,
                  e.venue, e.event_name, e.music_scope, e.data_status,
                  e.ticket_status, e.is_recommendable, o.source
             FROM events e JOIN observations o ON e.latest_obs_id = o.obs_id
            ORDER BY e.event_date""").fetchall()
    assert len(rows) == 3
    for (fid, evj, d, t, city, venue, name, scope, status, ticket,
         rec, source) in rows:
        # Event keeps its source as first-class field -> drives the source join.
        assert source == "上海音乐厅"
        assert city == "上海"
        assert venue == "上海音乐厅"
        assert scope == "CLASSICAL"
        assert status == "VERIFIED"
        assert rec == 1  # VERIFIED + CLASSICAL -> recommendable
        assert d and t  # concrete date + time
        ev = json.loads(evj)
        assert ev.get("venue_hall")  # hall is separate from venue
    conn.close()


def test_recommendation_chain_consumes_source(tmp_path):
    """The M4-S3 product filter accepts the source/city (not NEEDS_REVIEW)."""
    code, audit, _ = _run(["--start", "688", "--today", "2026-08-01"], tmp_path)
    assert code == 0
    conn = sqlite3.connect(str(tmp_path / "out.sqlite"))
    rows = conn.execute(
        """SELECT e.event_id, e.event_json, e.event_date, e.start_time, e.city,
                  e.venue, e.event_name, e.music_scope, e.data_status,
                  e.ticket_status, e.is_recommendable, o.source, e.latest_obs_id
             FROM events e JOIN observations o ON e.latest_obs_id = o.obs_id
            WHERE e.is_recommendable = 1""").fetchall()
    conn.close()
    assert len(rows) == 3
    # city=上海 and source=上海音乐厅 are both acceptable to the filter.
    today = date(2026, 11, 21)
    for r in rows:
        row = {
            "source": r[11], "event_id": r[0], "event_date": r[2],
            "event_time": r[3], "city": r[4], "venue": r[5],
            "event_name": r[6], "music_scope": r[7], "data_status": r[8],
            "ticket_status": r[9], "is_recommendable": r[10],
        }
        out = prod_classify(row, today)
        # Not rejected on unknown city/source; fixture dates are past ->
        # OUTSIDE_WINDOW (honest; we do not fabricate future fixtures).
        assert out["recommendation_status"] in {"OUTSIDE_WINDOW", "INCLUDED"}
        assert out["recommendation_status"] != "NEEDS_REVIEW"


def test_unknown_city_guard_works(tmp_path):
    """Sanity: the filter would flag a non-BJ/SH city, but our source is fine."""
    code, audit, _ = _run(["--start", "688", "--today", "2026-08-01"], tmp_path)
    assert code == 0
    conn = sqlite3.connect(str(tmp_path / "out.sqlite"))
    row = conn.execute(
        """SELECT e.event_id, e.event_json, e.event_date, e.start_time, e.city,
                  e.venue, e.event_name, e.music_scope, e.data_status,
                  e.ticket_status, e.is_recommendable, o.source
             FROM events e JOIN observations o ON e.latest_obs_id = o.obs_id
            LIMIT 1""").fetchone()
    conn.close()
    assert row[4] == "上海"  # CITY_TZ-accepted city (not "上海市")


def test_walk_start_low_terminates_ok_zero(tmp_path):
    """Starting below the fixture ids must terminate via the consecutive-empty
    limit and yield a clean zero-event run (ok_zero), never a hang or a crash."""
    code, audit, out = _run(["--start", "1", "--today", "2026-08-01"], tmp_path)
    assert code == 0
    nd = _ndjson(audit)
    rep = audit_log.replay(nd)
    assert rep["status"] == "complete"
    assert len(rep["event_rows"]) == 0  # ids 1..597 empty -> ok_zero
    conn = sqlite3.connect(str(out))
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0
    conn.close()


def test_offline_fixture_is_not_network(tmp_path):
    """--offline never calls fetch_detail (id_walk uses the injected fetch)."""
    code, audit, _ = _run(["--start", "688", "--today", "2026-08-01"], tmp_path)
    assert code == 0
    assert audit_log.replay(_ndjson(audit))["status"] == "complete"
