"""BJ-SH-S2 — offline E2E + unit tests for run_sso_offline.py.

Drives the REAL ``scripts/run_sso_offline.py`` ``main()`` in its offline-only mode
(no network — the harness calls NO ``sso.fetch_*`` / ``sso._post``; every payload
comes from the frozen ``fixtures/sso/`` via injected fetchers). The chain:

    fixture discovery.json -> sso.discover        -> DiscoveryProgram list
      -> fixture detail/price/schedule -> sso.build_events  -> List[Event]
      -> audit_log -> NDJSON -> sqlite_store.rebuild -> SQLite
      -> run_m4_s3_recommendations.run() (the production recommendation entry)

Each scenario uses the repo's frozen ``fixtures/sso/`` (discovery, detail_21756,
detail_missing_html, price_21756, schedule_21756, ...). No fixture is fabricated
here and no future date is invented for the fixtures' behalf.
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
import run_sso_offline as runtime  # noqa: E402

from chordins_core.sources import sso  # noqa: E402
from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
import run_m4_s3_recommendations as rec_entry  # noqa: E402

FIXTURES = Path(__file__).parents[3] / "chordins_core" / "fixtures" / "sso"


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


# --------------------------------------------------------------------------- #
# 1) Offline fixtures are read correctly
# --------------------------------------------------------------------------- #

def test_offline_fixtures_loaded_by_program_id():
    seams = runtime._OfflineFixtures(FIXTURES)
    assert seams.discovery_payload is not None
    # detail keyed by embedded programId: 21756 + 21830 (detail_missing_html).
    assert set(seams._detail.keys()) == {"21756", "21830"}
    # price/schedule keyed by file-name id.
    assert set(seams._price.keys()) == {"21756"}
    assert "21756" in seams._schedule
    # fetch seam serves the right payloads.
    assert seams.fetch_detail("21756") is seams._detail["21756"]
    assert seams.fetch_detail("21830") is not None   # via detail_missing_html
    assert seams.fetch_price("21830") is None        # no price fixture for it


def test_offline_discovery_filters_past_programs():
    seams = runtime._OfflineFixtures(FIXTURES)
    programs = sso.discover(seams.discovery_payload, today=date(2026, 8, 1))
    # 10001 is dated 2025-01-01 -> filtered as past; only 21756 and 21830 remain.
    assert sorted(p.program_id for p in programs) == ["21756", "21830"]
    assert programs[0].venue == "捷豹上海交响音乐厅"


# --------------------------------------------------------------------------- #
# 2) Adapter generates expected Events (now via the harness driver)
# --------------------------------------------------------------------------- #

def test_collect_events_generates_expected_events():
    seams = runtime._OfflineFixtures(FIXTURES)
    events = runtime._collect_events(seams, date(2026, 8, 1))
    assert len(events) == 2
    by_name = {e.event_name: e for e in events}
    assert "交响音乐会：贝多芬与柴可夫斯基" in by_name  # program 21756
    assert "无元数据节目" in by_name                        # program 21830


# --------------------------------------------------------------------------- #
# 3) Field / music_scope / data_status / ticket_status semantics preserved
# --------------------------------------------------------------------------- #

def test_event_field_semantics_preserved():
    seams = runtime._OfflineFixtures(FIXTURES)
    events = runtime._collect_events(seams, date(2026, 8, 1))
    v21756 = next(e for e in events if e.event_name.startswith("交响音乐会"))
    v21830 = next(e for e in events if e.event_name == "无元数据节目")

    # 21756: full detail + price + schedule -> VERIFIED + CLASSICAL + SOLD_OUT.
    assert v21756.city == "上海"
    assert v21756.venue == "捷豹上海交响音乐厅"
    assert v21756.venue_hall == "主厅"
    assert v21756.music_scope == "CLASSICAL"
    assert v21756.data_status == "VERIFIED"
    assert v21756.ticket_status == "SOLD_OUT"
    assert v21756.event_date == "2026-09-18"
    assert v21756.start_time == "19:30"
    assert v21756.ticket_price == "¥80–580"

    # 21830: no price/schedule -> adapter keeps NEEDS_CHECK + UNKNOWN ticket,
    # scope None (no classical evidence). NOT relaxed to force a recommendation.
    assert v21830.city == "上海"
    assert v21830.data_status == "NEEDS_CHECK"
    assert v21830.ticket_status == "UNKNOWN"
    assert v21830.music_scope is None


# --------------------------------------------------------------------------- #
# 4) audit_log -> NDJSON -> SQLite chain is complete
# --------------------------------------------------------------------------- #

def test_main_offline_end_to_end(tmp_path):
    code, audit, out = _run(["--today", "2026-08-01"], tmp_path)
    assert code == 0

    nd = _ndjson(audit)
    rep = audit_log.replay(nd)
    assert rep["status"] == "complete"
    assert rep["corrupted_lines"] == 0
    assert rep["meta"]["source"] == "sso"
    assert len(rep["event_rows"]) == 2

    # SQLite rebuilt by the shared rebuild().
    conn = _sqlite(out)
    assert conn.execute("SELECT COUNT(*) FROM crawl_runs").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 2
    conn.close()


def test_sqlite_projects_source_and_recommendable(tmp_path):
    code, audit, out = _run(["--today", "2026-08-01"], tmp_path)
    assert code == 0
    conn = _sqlite(out)
    rows = conn.execute(
        """SELECT e.event_name, e.event_date, e.music_scope, e.data_status,
                  e.ticket_status, e.is_recommendable, o.source
             FROM events e JOIN observations o ON e.latest_obs_id = o.obs_id
            ORDER BY e.event_date""").fetchall()
    conn.close()
    assert len(rows) == 2
    # 21756 -> recommendable; 21830 (NEEDS_CHECK, no scope) -> not recommendable.
    by_date = {r[1]: r for r in rows}
    rec = by_date["2026-09-18"]
    assert rec[4] == "SOLD_OUT"
    assert rec[3] == "VERIFIED"
    assert rec[2] == "CLASSICAL"
    assert rec[5] == 1
    assert rec[6] == "sso"
    nonrec = by_date["2026-10-02"]
    assert nonrec[5] == 0
    assert nonrec[6] == "sso"


# --------------------------------------------------------------------------- #
# 5) The production recommendation entry consumes the SSO data
# --------------------------------------------------------------------------- #

def test_recommendation_entry_consumes_sso(tmp_path):
    code, audit, out = _run(["--today", "2026-08-01"], tmp_path)
    assert code == 0
    nd = _ndjson(audit)

    output_dir = tmp_path / "rec_out"
    today = date(2026, 9, 10)  # reference "today" so the real 09-18 event is in-window
    manifest = rec_entry.run([(nd, "sso", "OFFLINE_FIXTURE")], output_dir, today)

    assert manifest["rebuild"] == "PASS"
    assert manifest["counts"]["events_projected"] == 2
    assert manifest["counts"]["recommendable_rows"] == 1
    assert manifest["status_counts"].get("INCLUDED", 0) == 1

    # The included recommendation must be the SSO 21756 event, with source=sso.
    csv_rows = _read_rec_csv(output_dir / "m4_s3_recommendations.csv")
    assert len(csv_rows) == 1
    assert csv_rows[0]["source"] == "sso"
    assert csv_rows[0]["event_date"] == "2026-09-18"
    assert csv_rows[0]["data_status"] == "VERIFIED"
    assert csv_rows[0]["recommendation_status"] == "INCLUDED"


def test_non_recommendable_event_excluded_from_recommendation(tmp_path):
    # The NEEDS_CHECK / scope-None 21830 event must NOT appear in the
    # recommendation entry (honest filtering; not relaxed to gain a row).
    code, audit, out = _run(["--today", "2026-08-01"], tmp_path)
    assert code == 0
    # The SQLite projection itself marks only 1 of 2 events recommendable.
    conn = _sqlite(out)
    n = conn.execute(
        "SELECT COUNT(*) FROM events WHERE is_recommendable = 1").fetchone()[0]
    conn.close()
    assert n == 1

    output_dir = tmp_path / "rec_out"
    today = date(2026, 9, 10)
    manifest = rec_entry.run([(_ndjson(audit), "sso", "OFFLINE_FIXTURE")],
                             output_dir, today)
    assert manifest["counts"]["recommendable_rows"] == 1  # only 21756 remains


# --------------------------------------------------------------------------- #
# 6) Offline never calls a real network function
# --------------------------------------------------------------------------- #

def test_offline_never_calls_network(monkeypatch, tmp_path):
    called = {"network": False}

    def _boom(*args, **kwargs):
        called["network"] = True
        raise AssertionError("real network function was invoked")

    # Any reach to the real SSO transport must raise immediately.
    monkeypatch.setattr(sso, "_post", _boom)
    monkeypatch.setattr(sso, "fetch_discovery", _boom)
    monkeypatch.setattr(sso, "fetch_detail", _boom)
    monkeypatch.setattr(sso, "fetch_price", _boom)
    monkeypatch.setattr(sso, "fetch_schedule", _boom)

    code, audit, out = _run(["--today", "2026-08-01"], tmp_path)
    assert code == 0
    assert called["network"] is False, "a real network function was reached"


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _read_rec_csv(path: Path) -> list:
    import csv
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
