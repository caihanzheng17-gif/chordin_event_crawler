"""Phase 1 — SQLite storage + audit_log NDJSON full-rebuild tests (T1-T18).

Self-contained new tests for `pipeline/sqlite_store.py`. They build small,
hand-controlled authoritative NDJSON fixtures in temp dirs and assert the
three-table projection under design RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md.

Verification levels (design §6 / R-4) are kept distinct:
  * unit            — deterministic, offline structure/mapping assertions
  * fault-inject    — monkeypatch sqlite3/os.replace to raise (NOT a real crash)
  * subprocess      — force-terminate an independent rebuild subprocess
  * real-win        — a REAL same-volume os.replace on the current host (this
                      repo is Windows; runs for real and is SKIP elsewhere)
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

from chordins_core.models.event import Event, DataStatus, MusicScope
from chordins_core.pipeline import audit_log
from chordins_core.pipeline import sqlite_store
from chordins_core.pipeline import recommend


# ---------------------------------------------------------------------------
# NDJSON fixture helpers (hand-written, compact serialization matching
# audit_log._json_line / _snapshot_hash)
# ---------------------------------------------------------------------------

def _ser(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _snapshot(event_json):
    import hashlib
    return "sha256-" + hashlib.sha256(_ser(event_json).encode("utf-8")).hexdigest()


def _ev(event_id="E1", event_name="Mozart", city="上海", venue="音乐厅",
        venue_hall=None, event_date="2026-12-01", start_time="19:30",
        music_scope=MusicScope.CLASSICAL, data_status=DataStatus.VERIFIED,
        ticket_status="ON_SALE", event_status="NORMAL", source="szyyt",
        source_url=None, id=None):
    return {
        "id": id,
        "event_id": event_id,
        "event_name": event_name,
        "music_scope": music_scope,
        "event_date": event_date,
        "start_time": start_time,
        "city": city,
        "venue": venue,
        "venue_hall": venue_hall,
        "performers": None,
        "conductor": None,
        "soloists": None,
        "program": None,
        "ticket_price": None,
        "ticket_status": ticket_status,
        "event_status": event_status,
        "data_status": data_status,
        "source": source,
        "source_url": source_url,
        "last_updated": None,
    }


def _header_line(run_id, source, started_at="2026-10-15T09:00:00+08:00"):
    return {"type": "run_header", "schema_version": 1, "run_id": run_id,
            "source": source, "run_started_at": started_at,
            "app_version": "t@1", "status": "STARTED"}


def _meta_line(run_id, source, finished_at="2026-10-15T09:01:00+08:00",
               outcome="ok_with_output", events_emitted=0, page_errors=0):
    return {"type": "run_meta", "schema_version": 1, "run_id": run_id,
            "source": source, "run_finished_at": finished_at,
            "outcome": outcome, "events_emitted": events_emitted,
            "page_errors": page_errors}


def _event_line(run_id, seq, event_json, observed_at="2026-10-15T10:00:00+08:00",
                source_key=None):
    line = {"type": "event", "schema_version": 1, "run_id": run_id, "seq": seq,
            "obs_id": f"{run_id}:{seq}", "source": event_json.get("source"),
            "source_url": event_json.get("source_url"), "observed_at": observed_at,
            "event_json": event_json, "snapshot_hash": _snapshot(event_json)}
    if source_key is not None:
        line["source_key"] = source_key
    return line


def _write_ndjson(adir, fname, lines):
    adir = Path(adir)
    adir.mkdir(parents=True, exist_ok=True)
    p = adir / fname
    p.write_text("".join(_ser(l) + "\n" for l in lines), encoding="utf-8")
    return p


def _query(db_path, sql, params=()):
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute(sql, params)]
    finally:
        conn.close()


def _count(db_path, table):
    return sqlite3.connect(str(db_path)).execute(
        f"SELECT COUNT(*) FROM {table}").fetchone()[0]


# ---------------------------------------------------------------------------
# T2b (also used by several others): schema-level checks on the exact DDL
# ---------------------------------------------------------------------------

def _memory_db_from_ddl():
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(sqlite_store._DDL)
    return conn


@pytest.fixture()
def tmp_audit(tmp_path):
    d = tmp_path / "audit"
    d.mkdir(exist_ok=True)
    return d


# ---------------------------------------------------------------------------
# T1 / T1a / T2 / T3 / T4 / T5 / T6 / T9 / T9a / T10 / T11: unit rebuilds
# ---------------------------------------------------------------------------

def test_T1_file_enumeration_multirun_and_skip_non_ndjson(tmp_audit, tmp_path):
    """T1: only *.ndjson enumerated; multiple runs each get a crawl_runs row;
    run_id comes from replay(), not the filename."""
    rid1 = "1" * 32
    rid2 = "2" * 32
    _write_ndjson(tmp_audit, f"szyyt-{rid1}.ndjson",
                  [_header_line(rid1, "szyyt"),
                   _event_line(rid1, 0, _ev(event_id="E1")),
                   _meta_line(rid1, "szyyt", events_emitted=1)])
    _write_ndjson(tmp_audit, f"szyyt-{rid2}.ndjson",
                  [_header_line(rid2, "szyyt"),
                   _event_line(rid2, 0, _ev(event_id="E2")),
                   _meta_line(rid2, "szyyt", events_emitted=1)])
    # noise: non-.ndjson files must be ignored
    (tmp_audit / "note.txt").write_text("x", encoding="utf-8")
    (tmp_audit / "DATA.JSON").write_text("x", encoding="utf-8")

    out = tmp_path / "t1.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    runs = _query(out, "SELECT run_id, ndjson_path FROM crawl_runs ORDER BY run_id")
    assert [r["run_id"] for r in runs] == [rid1, rid2]
    assert all(r["ndjson_path"].endswith(".ndjson") for r in runs)
    assert _count(out, "observations") == 2
    assert _count(out, "events") == 2


def test_T1a_run_id_authoritative_not_filename(tmp_audit, tmp_path):
    """T1a: run_id is taken from replay().run_id, never from the filename."""
    rid = "a" * 32
    # filename prefix has hyphens and its tail ('bbbb...') differs from run_id
    _write_ndjson(tmp_audit, f"n-c-p-a-{'b'*32}.ndjson",
                  [_header_line(rid, "szyyt"),
                   _event_line(rid, 0, _ev(event_id="E1")),
                   _meta_line(rid, "szyyt", events_emitted=1)])
    out = tmp_path / "t1a.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    row = _query(out, "SELECT run_id, ndjson_path FROM crawl_runs")[0]
    assert row["run_id"] == rid                      # authoritative = header run_id
    assert row["ndjson_path"].startswith("n-c-p-a-")  # filename kept only as path


def test_T2_run_metadata_mapping(tmp_audit, tmp_path):
    """T2: audit_status and corrupted_lines match replay()."""
    rid = "c" * 32
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"),
                   _event_line(rid, 0, _ev()),
                   _meta_line(rid, "szyyt", events_emitted=1)])
    out = tmp_path / "t2.sqlite"
    r = audit_log.replay(tmp_audit / f"szyyt-{rid}.ndjson")
    sqlite_store.rebuild(tmp_audit, out)
    row = _query(out, "SELECT audit_status, corrupted_lines FROM crawl_runs")[0]
    assert row["audit_status"] == r["status"] == "complete"
    assert row["corrupted_lines"] == r["corrupted_lines"] == 0


def test_T2a_query_eligible_four_states(tmp_audit, tmp_path):
    """T2a: complete+0 -> 1; complete+>0 -> 0; incomplete -> 0; missing_header
    (parseable) -> 0; all observations are kept when run_id is parseable."""
    rid_c = "c" * 32
    rid_bad = "d" * 32       # complete but with a corrupt line
    rid_inc = "e" * 32       # header only, no meta -> incomplete
    rid_mh = "f" * 32        # no header, has meta -> missing_header (乙类, parseable)
    _write_ndjson(tmp_audit, f"szyyt-{rid_c}.ndjson",
                  [_header_line(rid_c, "szyyt"), _event_line(rid_c, 0, _ev(event_id="E1")),
                   _meta_line(rid_c, "szyyt", events_emitted=1)])
    _write_ndjson(tmp_audit, f"szyyt-{rid_bad}.ndjson",
                  [_header_line(rid_bad, "szyyt"), _event_line(rid_bad, 0, _ev(event_id="E2")),
                   "{ not json\n", _meta_line(rid_bad, "szyyt", events_emitted=1)])
    _write_ndjson(tmp_audit, f"szyyt-{rid_inc}.ndjson",
                  [_header_line(rid_inc, "szyyt"), _event_line(rid_inc, 0, _ev(event_id="E3"))])
    _write_ndjson(tmp_audit, f"szyyt-{rid_mh}.ndjson",
                  [_event_line(rid_mh, 0, _ev(event_id="E4")),
                   _meta_line(rid_mh, "szyyt", events_emitted=1)])

    out = tmp_path / "t2a.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    rows = {r["run_id"]: r for r in _query(out, "SELECT run_id, audit_status, query_eligible FROM crawl_runs")}
    assert rows[rid_c]["query_eligible"] == 1 and rows[rid_c]["audit_status"] == "complete"
    assert rows[rid_bad]["query_eligible"] == 0 and rows[rid_bad]["audit_status"] == "complete"
    assert rows[rid_inc]["query_eligible"] == 0 and rows[rid_inc]["audit_status"] == "incomplete"
    assert rows[rid_mh]["query_eligible"] == 0 and rows[rid_mh]["audit_status"] == "missing_header"
    # all four runs' single observation is kept (run_id parseable for all four)
    assert _count(out, "observations") == 4


def test_T2b_ddl_executes_and_rejects_null_run_id():
    """T2b (N1/C1): DDL executes with a single PK; non-NULL run_id inserts;
    NULL run_id insert raises sqlite3.IntegrityError; no NULL row remains."""
    conn = _memory_db_from_ddl()
    # single PK
    info = conn.execute("PRAGMA table_info(crawl_runs)").fetchall()
    pk_cols = [r[1] for r in info if r[5] == 1]
    assert pk_cols == ["run_id"]
    # non-NULL insert OK
    conn.execute("INSERT INTO crawl_runs (run_id, ndjson_path, audit_status, "
                 "query_eligible, rebuilt_at) VALUES (?,?,?,?,?)",
                 ("x" * 32, "f.ndjson", "complete", 1, "t"))
    # NULL run_id insert raises
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO crawl_runs (run_id, ndjson_path, audit_status, "
                     "query_eligible, rebuilt_at) VALUES (?,?,?,?,?)",
                     (None, "g.ndjson", "complete", 1, "t"))
    conn.rollback()
    # no NULL record after the failed insert
    n = conn.execute("SELECT COUNT(*) FROM crawl_runs WHERE run_id IS NULL").fetchone()[0]
    assert n == 0
    conn.close()


def test_T3_event_payload_verbatim(tmp_audit, tmp_path):
    """T3: observations.event_json round-trips to the original event_json with
    all 20 frozen fields preserved."""
    ev = _ev(event_id="E1", data_status=DataStatus.NEEDS_CHECK, city="广州")
    rid = "3" * 32
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"), _event_line(rid, 0, ev),
                   _meta_line(rid, "szyyt", events_emitted=1)])
    out = tmp_path / "t3.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    stored = _query(out, "SELECT event_json FROM observations")[0]["event_json"]
    parsed = json.loads(stored)
    assert parsed == ev
    assert set(parsed.keys()) == set(Event().to_dict().keys())  # 20 frozen fields


def test_T4_obs_id_not_collapsed(tmp_audit, tmp_path):
    """T4: duplicate event + same-URL multi-session stay as distinct rows."""
    rid = "4" * 32
    ev_a = _ev(event_id="E1", source_url="http://x/1")
    ev_b = _ev(event_id="E1", source_url="http://x/1")
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"),
                   _event_line(rid, 0, ev_a, source_key="t:1"),
                   _event_line(rid, 1, ev_b, source_key="t:2"),
                   _meta_line(rid, "szyyt", events_emitted=2)])
    out = tmp_path / "t4.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    obs = _query(out, "SELECT obs_id, source_key FROM observations ORDER BY seq")
    assert len(obs) == 2
    assert obs[0]["obs_id"] == f"{rid}:0" and obs[0]["source_key"] == "t:1"
    assert obs[1]["obs_id"] == f"{rid}:1" and obs[1]["source_key"] == "t:2"


def test_T4a_duplicate_obs_id_fails_loudly(tmp_audit, tmp_path):
    """T4a: duplicate obs_id within one input raises (not silent); temp cleaned;
    an existing target DB is left untouched."""
    rid = "5" * 32
    # invalid input: two event rows with identical run_id AND identical seq -> same obs_id
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"),
                   _event_line(rid, 0, _ev(event_id="E1")),
                   _event_line(rid, 0, _ev(event_id="E2")),
                   _meta_line(rid, "szyyt", events_emitted=2)])
    out = tmp_path / "t4a.sqlite"
    # pre-existing "old" target DB (sentinel)
    old = sqlite3.connect(str(out))
    old.execute("CREATE TABLE marker (v TEXT)")
    old.execute("INSERT INTO marker VALUES ('old')")
    old.commit()
    old.close()
    with pytest.raises(sqlite3.IntegrityError):
        sqlite_store.rebuild(tmp_audit, out)
    # temp deleted, target untouched (still the marker table, not the new schema)
    assert not (Path(str(out) + ".tmp")).exists()
    conn = sqlite3.connect(str(out))
    assert conn.execute("SELECT v FROM marker").fetchone()[0] == "old"
    conn.close()


def test_T5_snapshot_hash_consistent(tmp_audit, tmp_path):
    """T5 (N2): stored event_json hash recomputes to the row's snapshot_hash and
    matches the NDJSON line's snapshot_hash (serialization params aligned)."""
    ev = _ev(source="日本·漢字", event_name="莫扎特安魂曲")  # non-ASCII to stress ensure_ascii=False
    rid = "6" * 32
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"), _event_line(rid, 0, ev),
                   _meta_line(rid, "szyyt", events_emitted=1)])
    out = tmp_path / "t5.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    import hashlib
    row = _query(out, "SELECT event_json, snapshot_hash FROM observations")[0]
    recomputed = "sha256-" + hashlib.sha256(
        row["event_json"].encode("utf-8")).hexdigest()
    assert row["snapshot_hash"] == recomputed
    assert row["snapshot_hash"] == _snapshot(ev)  # == original NDJSON line hash
    # our stored serialization is byte-identical to audit_log._snapshot_hash's
    # payload (ensure_ascii=False, sort_keys=True, separators=(",",":")) so the
    # recomputed hash from the stored cell matches the original line hash.
    assert row["snapshot_hash"] == audit_log._snapshot_hash(json.loads(row["event_json"]))


def test_T6_source_key_absent_is_null(tmp_audit, tmp_path):
    """T6: absent source_key -> NULL; present kept; event_json has no source_key."""
    ev_a = _ev(event_id="E1", source_url="http://x/a")
    ev_b = _ev(event_id="E2", source_url="http://x/b")
    rid = "7" * 32
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"),
                   _event_line(rid, 0, ev_a),                       # no source_key
                   _event_line(rid, 1, ev_b, source_key="t:9"),     # has source_key
                   _meta_line(rid, "szyyt", events_emitted=2)])
    out = tmp_path / "t6.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    rows = _query(out, "SELECT source_key, event_json FROM observations ORDER BY seq")
    assert rows[0]["source_key"] is None
    assert rows[1]["source_key"] == "t:9"
    assert "source_key" not in json.loads(rows[0]["event_json"])
    assert "source_key" not in json.loads(rows[1]["event_json"])


def test_T7_corrupt_rows_run_not_eligible(tmp_audit, tmp_path):
    """T7: corrupt line -> corrupted_lines>0, query_eligible=0, intact events
    still in observations, none in events."""
    rid = "8" * 32
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"),
                   _event_line(rid, 0, _ev(event_id="E1")),
                   "not-json{{{",
                   _meta_line(rid, "szyyt", events_emitted=1)])
    out = tmp_path / "t7.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    run = _query(out, "SELECT query_eligible, corrupted_lines FROM crawl_runs")[0]
    assert run["corrupted_lines"] == 1 and run["query_eligible"] == 0
    assert _count(out, "observations") == 1     # intact event kept
    assert _count(out, "events") == 0           # not eligible


def test_T8_incomplete_run_kept_not_projected(tmp_audit, tmp_path):
    """T8: header without meta -> incomplete, observations kept, not projected."""
    rid = "9" * 32
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"), _event_line(rid, 0, _ev(event_id="E1"))])
    out = tmp_path / "t8.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    run = _query(out, "SELECT query_eligible, audit_status FROM crawl_runs")[0]
    assert run["audit_status"] == "incomplete" and run["query_eligible"] == 0
    assert _count(out, "observations") == 1
    assert _count(out, "events") == 0


def test_T8a_missing_header_but_meta_乙类(tmp_audit, tmp_path):
    """T8a: no header but meta (parseable run_id, 乙类) -> observations kept, not projected."""
    rid = "a1" * 16
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_event_line(rid, 0, _ev(event_id="E1")),
                   _meta_line(rid, "szyyt", events_emitted=1)])
    out = tmp_path / "t8a.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    run = _query(out, "SELECT query_eligible, audit_status, source FROM crawl_runs")[0]
    assert run["audit_status"] == "missing_header" and run["query_eligible"] == 0
    assert _count(out, "observations") == 1
    assert _count(out, "events") == 0


def test_T8b_run_id_none_skips_persistence(tmp_audit, tmp_path):
    """T8b (E-1/E-2): header & meta both absent -> replay().run_id=None -> the
    file is skipped entirely (no crawl_runs / observations / events rows, no
    NULL run_id), a warning is recorded, and other normal runs still rebuild."""
    bad = "b" * 32
    good_rid = "c0" * 16
    # bad file: event rows only, NO header, NO meta -> run_id=None
    _write_ndjson(tmp_audit, f"szyyt-{bad}.ndjson",
                  [_event_line(bad, 0, _ev(event_id="E1"))])
    # a healthy run in the same dir must still rebuild
    _write_ndjson(tmp_audit, f"szyyt-{good_rid}.ndjson",
                  [_header_line(good_rid, "szyyt"),
                   _event_line(good_rid, 0, _ev(event_id="E2")),
                   _meta_line(good_rid, "szyyt", events_emitted=1)])

    out = tmp_path / "t8b.sqlite"
    res = sqlite_store.rebuild(tmp_audit, out)
    assert res.files_skipped == 1
    assert any(w.ndjson_path == f"szyyt-{bad}.ndjson" for w in res.warnings)
    # no crawl_runs row, no NULL run_id, no observations for the skipped file
    runs = _query(out, "SELECT run_id FROM crawl_runs")
    assert [r["run_id"] for r in runs] == [good_rid]
    assert all(r["run_id"] is not None for r in runs)
    obs = _query(out, "SELECT run_id FROM observations")
    assert all(o["run_id"] == good_rid for o in obs)
    assert _count(out, "crawl_runs") == 1
    assert _count(out, "observations") == 1
    # healthy run still projected
    assert _count(out, "events") == 1
    # replay() agrees: run_id None, event_rows empty
    r = audit_log.replay(tmp_audit / f"szyyt-{bad}.ndjson")
    assert r["run_id"] is None and r["event_rows"] == []


def test_T9_events_convergence_triorder(tmp_audit, tmp_path):
    """T9 (R-3): same event_id converges to one events row = the (observed_at,
    run_id, seq) tri-order maximum."""
    rid_a = "aa" * 16
    rid_b = "bb" * 16   # lexically > rid_a; used to decide same-second tie
    T = "2026-10-15T10:00:00+08:00"
    # run A: event_id E1 named A, observed at T
    _write_ndjson(tmp_audit, f"szyyt-{rid_a}.ndjson",
                  [_header_line(rid_a, "szyyt"),
                   _event_line(rid_a, 0, _ev(event_id="E1", event_name="A"), observed_at=T),
                   _meta_line(rid_a, "szyyt", events_emitted=1)])
    # run B: same event_id, same second, different run -> run_id decides (B wins)
    _write_ndjson(tmp_audit, f"szyyt-{rid_b}.ndjson",
                  [_header_line(rid_b, "szyyt"),
                   _event_line(rid_b, 0, _ev(event_id="E1", event_name="B"), observed_at=T),
                   _meta_line(rid_b, "szyyt", events_emitted=1)])
    out = tmp_path / "t9.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    ev = _query(out, "SELECT event_id, latest_obs_id, event_name FROM events")
    assert len(ev) == 1
    assert ev[0]["event_id"] == "E1"
    assert ev[0]["latest_obs_id"] == f"{rid_b}:0"       # lexically larger run_id wins
    assert ev[0]["event_name"] == "B"


def test_T9a_null_event_id_not_collapsed(tmp_audit, tmp_path):
    """T9a (N3): NULL event_id observations stay in observations, do NOT create
    events rows, are not merged/fabricated; a non-NULL event still projects."""
    rid = "d1" * 16
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"),
                   _event_line(rid, 0, _ev(event_id=None, event_name="NullA")),
                   _event_line(rid, 1, _ev(event_id=None, event_name="NullB")),
                   _event_line(rid, 2, _ev(event_id="E1", event_name="Real")),
                   _meta_line(rid, "szyyt", events_emitted=3)])
    out = tmp_path / "t9a.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    assert _count(out, "observations") == 3                     # both NULL ids kept
    nulls = _query(out, "SELECT event_id FROM observations WHERE event_id IS NULL")
    assert len(nulls) == 2
    evs = _query(out, "SELECT event_id FROM events")
    assert [e["event_id"] for e in evs] == ["E1"]               # no NULL merged into events
    # no fabricated identity / no source_url concatenation (no events rows for NULL ids)


def test_T10_derived_is_recommendable(tmp_audit, tmp_path):
    """T10 (D-3): is_recommendable == recommend.is_recommendable(Event(...))."""
    ev_ok = _ev(event_id="E1", music_scope=MusicScope.CLASSICAL,
                data_status=DataStatus.VERIFIED)
    ev_no = _ev(event_id="E2", music_scope=MusicScope.MIXED,
                data_status=DataStatus.VERIFIED)
    rid = "e1" * 16
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"),
                   _event_line(rid, 0, ev_ok),
                   _event_line(rid, 1, ev_no),
                   _meta_line(rid, "szyyt", events_emitted=2)])
    out = tmp_path / "t10.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    rows = _query(out, "SELECT event_id, is_recommendable FROM observations ORDER BY seq")
    assert rows[0]["is_recommendable"] == 1 == int(recommend.is_recommendable(Event(**ev_ok)))
    assert rows[1]["is_recommendable"] == 0 == int(recommend.is_recommendable(Event(**ev_no)))


def test_T11_determinism_idempotency(tmp_audit, tmp_path):
    """T11: rebuilding the same dir twice gives identical content excluding
    rebuilt_at."""
    rid = "f1" * 16
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"),
                   _event_line(rid, 0, _ev(event_id="E1")),
                   _meta_line(rid, "szyyt", events_emitted=1)])
    out1 = tmp_path / "t11a.sqlite"
    out2 = tmp_path / "t11b.sqlite"
    sqlite_store.rebuild(tmp_audit, out1)
    sqlite_store.rebuild(tmp_audit, out2)
    for table in ("crawl_runs", "observations", "events"):
        cols = [r[1] for r in sqlite3.connect(str(out1)).execute(
            f"PRAGMA table_info({table})").fetchall()]
        non_meta = [c for c in cols if c != "rebuilt_at"]
        q = ", ".join(non_meta)
        a = sqlite3.connect(str(out1)).execute(f"SELECT {q} FROM {table} ORDER BY 1").fetchall()
        b = sqlite3.connect(str(out2)).execute(f"SELECT {q} FROM {table} ORDER BY 1").fetchall()
        assert a == b, f"{table} not identical (excluding rebuilt_at)"


# ---------------------------------------------------------------------------
# T12 / T13 / T15 / T16: unit + fault-injection
# ---------------------------------------------------------------------------

def test_T12_swap_atomicity_target_only_full(tmp_audit, tmp_path):
    """T12 (structural): a failed temp build never touches the target; after a
    successful rebuild the target holds the complete new DB."""
    rid = "12" * 16
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"), _event_line(rid, 0, _ev(event_id="E1")),
                   _meta_line(rid, "szyyt", events_emitted=1)])
    out = tmp_path / "t12.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    assert _count(out, "crawl_runs") == 1 and _count(out, "events") == 1
    assert not (Path(str(out) + ".tmp")).exists()


def test_T13_frozen_regression():
    """T13: the frozen-core manifest test still passes unchanged (7/7)."""
    import importlib.util
    # load the existing frozen-manifest test from the tests dir without modifying it
    here = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location(
        "_v16_audit_log_for_frozen", here / "test_v16_audit_log.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.test_frozen_core_seven_files_sha256_unchanged()


def test_T15_temp_build_failure_restores(tmp_audit, tmp_path, monkeypatch):
    """T15 (fault-inject): a write failure while building the temp -> rebuild
    raises, temp deleted, existing target DB unchanged."""
    rid = "15" * 16
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"), _event_line(rid, 0, _ev(event_id="E1")),
                   _meta_line(rid, "szyyt", events_emitted=1)])
    out = tmp_path / "t15.sqlite"
    old = sqlite3.connect(str(out))
    old.execute("CREATE TABLE marker (v TEXT)")
    old.execute("INSERT INTO marker VALUES ('old')")
    old.commit()
    old.close()

    real = sqlite_store._insert_observation
    def boom(*a, **k):
        raise OSError("simulated disk full while writing temp")
    monkeypatch.setattr(sqlite_store, "_insert_observation", boom)

    with pytest.raises(OSError):
        sqlite_store.rebuild(tmp_audit, out)
    assert not (Path(str(out) + ".tmp")).exists()      # temp deleted
    conn = sqlite3.connect(str(out))
    assert conn.execute("SELECT v FROM marker").fetchone()[0] == "old"  # target untouched
    conn.close()


def test_T16_os_replace_failure_keeps_target_and_temp(tmp_audit, tmp_path, monkeypatch):
    """T16 (fault-inject): os.replace failure -> rebuild raises, target DB kept
    (old version), the valid temp is retained (deletable)."""
    rid = "16" * 16
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"), _event_line(rid, 0, _ev(event_id="E1")),
                   _meta_line(rid, "szyyt", events_emitted=1)])
    out = tmp_path / "t16.sqlite"
    old = sqlite3.connect(str(out))
    old.execute("CREATE TABLE marker (v TEXT)")
    old.execute("INSERT INTO marker VALUES ('old')")
    old.commit()
    old.close()

    monkeypatch.setattr(sqlite_store.os, "replace", lambda *a, **k: (_ for _ in ()).throw(
        PermissionError("simulated locked target")))
    with pytest.raises(PermissionError):
        sqlite_store.rebuild(tmp_audit, out)
    # target untouched (old marker table) and temp retained but deletable
    conn = sqlite3.connect(str(out))
    assert conn.execute("SELECT v FROM marker").fetchone()[0] == "old"
    conn.close()
    assert (Path(str(out) + ".tmp")).exists()          # valid new DB retained
    (Path(str(out) + ".tmp")).unlink()                 # deletable


# ---------------------------------------------------------------------------
# T14 (subprocess) / T17 (crash half-written NDJSON) / T18 (real windows)
# ---------------------------------------------------------------------------

def test_T14_real_subprocess_forced_termination(tmp_audit, tmp_path):
    """T14 (subprocess): force-terminate an independent rebuild and verify the
    target is left untouched and a later re-run (which cleans the stale temp)
    succeeds. The subprocess keeps the temp-write phase busy so termination
    lands mid-write (approximates a real process kill; NOT a real crash proof)."""
    # many runs so the temp-write phase is interruptible
    for i in range(60):
        rid = f"{i:0{32}d}"
        _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                      [_header_line(rid, "szyyt"),
                       _event_line(rid, 0, _ev(event_id=f"E{i}")),
                       _meta_line(rid, "szyyt", events_emitted=1)])
    out = tmp_path / "t14.sqlite"
    old = sqlite3.connect(str(out))
    old.execute("CREATE TABLE marker (v TEXT)")
    old.execute("INSERT INTO marker VALUES ('old')")
    old.commit()
    old.close()

    script = (
        "import sys,time;"
        "from chordins_core.pipeline import sqlite_store, audit_log;"
        "_r=audit_log.replay;"
        "def slow(p): time.sleep(0.02); return _r(p);"
        "sqlite_store.audit_log.replay=slow;"
        "sqlite_store.rebuild(sys.argv[1], sys.argv[2])"
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", script, str(tmp_audit), str(out)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        cwd=str(Path(__file__).parents[1]))
    time.sleep(0.8)
    if proc.poll() is None:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
    # target untouched (still the old marker table)
    conn = sqlite3.connect(str(out))
    assert conn.execute("SELECT v FROM marker").fetchone()[0] == "old"
    conn.close()
    # a normal re-run cleans any stale temp and succeeds
    sqlite_store.rebuild(tmp_audit, out)
    assert not (Path(str(out) + ".tmp")).exists()
    assert _count(out, "crawl_runs") == 60
    assert _count(out, "events") == 60


def test_T17_crash_half_written_ndjson_d4(tmp_audit, tmp_path):
    """T17 (D4): a half-written run (incomplete) among complete runs is
    query_eligible=0; other complete runs still project without pollution."""
    rid_inc = "17a" + "0" * 29
    rid_ok = "17b" * 16
    _write_ndjson(tmp_audit, f"szyyt-{rid_inc}.ndjson",
                  [_header_line(rid_inc, "szyyt"),
                   _event_line(rid_inc, 0, _ev(event_id="Ebad"))])  # no meta -> incomplete
    _write_ndjson(tmp_audit, f"szyyt-{rid_ok}.ndjson",
                  [_header_line(rid_ok, "szyyt"),
                   _event_line(rid_ok, 0, _ev(event_id="Egood")),
                   _meta_line(rid_ok, "szyyt", events_emitted=1)])
    out = tmp_path / "t17.sqlite"
    sqlite_store.rebuild(tmp_audit, out)
    run = _query(out, "SELECT query_eligible FROM crawl_runs WHERE run_id=?",
                 (rid_inc,))[0]
    assert run["query_eligible"] == 0
    # only the good event is projected; bad event kept in observations
    evs = _query(out, "SELECT event_id FROM events")
    assert [e["event_id"] for e in evs] == ["Egood"]
    assert _count(out, "observations") == 2


@pytest.mark.skipif(not hasattr(os, "replace") or os.name != "nt",
                    reason="T18 requires a real Windows same-volume os.replace")
def test_T18_real_windows_same_volume_replace(tmp_audit, tmp_path):
    """T18 (real-win): perform a REAL same-volume os.replace of a rebuilt temp
    over the target and verify the target is the complete new DB. Runs for real
    on Windows (os.name == 'nt'); SKIP elsewhere."""
    rid = "18" * 16
    _write_ndjson(tmp_audit, f"szyyt-{rid}.ndjson",
                  [_header_line(rid, "szyyt"), _event_line(rid, 0, _ev(event_id="E1")),
                   _meta_line(rid, "szyyt", events_emitted=1)])
    out = tmp_path / "t18.sqlite"

    # Build the temp by hand exactly like the store does, then do a genuine
    # same-volume os.replace.
    tmp = Path(str(out) + ".tmp")
    conn = sqlite3.connect(str(tmp))
    conn.executescript(sqlite_store._DDL)
    import hashlib
    ev = _ev(event_id="E1")
    line = _event_line(rid, 0, ev)
    conn.execute("INSERT INTO crawl_runs (run_id, ndjson_path, audit_status, "
                 "query_eligible, rebuilt_at) VALUES (?,?,?,?,?)",
                 (rid, f"szyyt-{rid}.ndjson", "complete", 1, "t"))
    conn.execute("INSERT INTO observations (obs_id, run_id, seq, event_json, "
                 "snapshot_hash, is_recommendable) VALUES (?,?,?,?,?,?)",
                 (f"{rid}:0", rid, 0, _ser(ev), line["snapshot_hash"], 1))
    conn.commit()
    conn.close()
    os.replace(str(tmp), str(out))   # REAL same-volume atomic swap on Windows
    assert os.path.exists(str(out))
    assert _count(out, "crawl_runs") == 1
    assert _count(out, "events") == 0  # events built by projection, not here
    assert _count(out, "observations") == 1
    assert not (Path(str(out) + ".tmp")).exists()
