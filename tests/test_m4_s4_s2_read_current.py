"""M4-S4-S2-S2 — targeted tests for the read-only consumer (read_m4_s3_current).

Covers ONLY scripts/read_m4_s3_current.py per design M4_S4_S2_S1_READ_... §八.
Does NOT re-test the frozen publish / rebuild / recommendation filter. No
network: archives are built in tmp roots via either the real frozen
``publish()`` (one authentic success case) or a direct archive writer for the
error cases. The consumer never writes files; tests assert no side effects.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "chordin_event_crawler"))

spec = importlib.util.spec_from_file_location(
    "read_m4_s3_current", ROOT / "scripts" / "read_m4_s3_current.py")
rd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rd)

pub_spec = importlib.util.spec_from_file_location(
    "publish_m4_s3_current", ROOT / "scripts" / "publish_m4_s3_current.py")
pub = importlib.util.module_from_spec(pub_spec)
pub_spec.loader.exec_module(pub)


# --------------------------------------------------------------------------
# Hand-written archive helpers (mirror publish()'s exact layout on disk).
# --------------------------------------------------------------------------

CSV_COLS = [
    "source", "evidence_level", "event_id", "event_date", "event_time", "city",
    "venue", "event_name", "music_scope", "data_status", "ticket_status",
    "program", "performers", "is_recommendable", "latest_obs_id",
    "recommendation_status", "review_reason", "ticket_label", "ticket_saleable",
    "source_url", "ticket_price", "venue_hall",
]


def base_row(**over):
    """A minimal row that is step-0 consistent (UNKNOWN -> saleable False)."""
    row = {
        "source": "szso", "evidence_level": "REAL_RUNTIME", "event_id": "F1",
        "event_date": "2026-11-22", "event_time": "19:30", "city": "深圳",
        "venue": "深圳音乐厅", "event_name": "海之交响音乐会",
        "music_scope": "CLASSICAL", "data_status": "VERIFIED",
        "ticket_status": "UNKNOWN", "program": "贝多芬第五交响曲",
        "performers": "深圳交响乐团", "is_recommendable": "True",
        "latest_obs_id": "run1:0", "recommendation_status": "INCLUDED",
        "review_reason": "", "ticket_label": "", "ticket_saleable": "False",
    }
    row.update(over)
    return row


def write_delivery(root, delivery_id="d1", rows=None, *,
                   manifest=None, pointer=None, csv_bytes=None,
                   header=None, csv_missing=False, manifest_missing=False,
                   temp_name=None):
    """Write an archive + pointer under root; return the root path.

    Defaults are consistent: manifest counts derived from rows, pointer paths
    well-formed. Overrides let tests inject specific defects.
    """
    rows = [base_row()] if rows is None else rows
    archive = root / "M4_S3_RUNS" / delivery_id
    current = root / "M4_S3_CURRENT"
    archive.mkdir(parents=True, exist_ok=True)
    current.mkdir(parents=True, exist_ok=True)

    csv_path = archive / (temp_name or "m4_s3_recommendations.csv")
    manifest_path = archive / "m4_s3_manifest.json"

    if not csv_missing:
        if csv_bytes is not None:
            csv_path.write_bytes(csv_bytes)
        else:
            cols = header if header is not None else CSV_COLS
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                import csv as _csv
                w = _csv.DictWriter(fh, fieldnames=cols)
                w.writeheader()
                # project each row onto the emitted columns so a reduced header
                # (used to test missing-column detection) does not raise.
                w.writerows({k: row.get(k, "") for k in cols} for row in rows)

    if not manifest_missing:
        m = manifest
        if m is None:
            inc_sale = sum(1 for r in rows
                           if r["recommendation_status"] == "INCLUDED"
                           and r["ticket_saleable"] == "True")
            m = {
                "inputs": [],
                "run_id_conflicts": {}, "cross_source_fid_groups": 0,
                "local_today": "2026-11-17", "rebuild": "PASS",
                "counts": {"runs_rebuilt": 1, "observations": 1,
                           "events_projected": 1, "recommendable_rows": len(rows)},
                "status_counts": {}, "on_sale_subset_count": inc_sale,
                "warnings": [],
            }
        manifest_path.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")

    if pointer is not None:
        ptr = pointer
    else:
        ptr = {
            "delivery_id": delivery_id,
            "generated_at": "2026-11-17T00:00:00+08:00",
            "local_today": "2026-11-17", "window_days": 30,
            "csv_path": f"M4_S3_RUNS/{delivery_id}/"
                        f"{temp_name or 'm4_s3_recommendations.csv'}",
            "manifest_path": f"M4_S3_RUNS/{delivery_id}/m4_s3_manifest.json",
            "inputs_dir": f"M4_S3_RUNS/{delivery_id}/inputs",
        }
    (current / "current_run.json").write_text(
        json.dumps(ptr, ensure_ascii=False), encoding="utf-8")
    return root


# --- Authentic success path via the frozen publisher -------------------------

def _ndjson(path: Path, source: str, run_id: str, *, on_sale=False):
    event = {
        "event_id": "F1", "source": source, "event_name": "贝多芬音乐会",
        "event_date": "2026-11-22", "start_time": "19:00", "city": "深圳",
        "venue": "深圳音乐厅", "music_scope": "CLASSICAL",
        "data_status": "VERIFIED",
        "ticket_status": "ON_SALE" if on_sale else "UNKNOWN",
        "program": "贝多芬第五交响曲", "performers": "深圳交响乐团",
    }
    lines = [
        {"type": "run_header", "run_id": run_id, "source": source},
        {"type": "event", "run_id": run_id, "seq": 0,
         "obs_id": f"{run_id}:0", "source": source,
         "observed_at": "2026-11-17T00:00:00+00:00",
         "event_json": event, "snapshot_hash": "fixture"},
        {"type": "run_meta", "run_id": run_id, "source": source,
         "outcome": "ok_with_output", "events_emitted": 1},
    ]
    path.write_text("\n".join(json.dumps(l) for l in lines) + "\n",
                    encoding="utf-8")


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------

def test_success_via_frozen_publisher(tmp_path):
    """Authentic: build a delivery with the frozen publish(), then consume."""
    root = tmp_path / "proj"
    data = tmp_path / "data"
    data.mkdir()
    p = data / "szso.ndjson"
    _ndjson(p, "szso", "run-szso-1", on_sale=True)
    # Pin the window baseline so the fixed fixture date (2026-11-22) stays
    # inside the 30-day window regardless of the real wall-clock date.
    pub.publish([(p, "szso", "REAL_RUNTIME")], root, today=date(2026, 11, 20),
                delivery_id="d1")

    res = rd.read_current(root)
    assert res["status"] == "OK"
    assert res["delivery_id"] == "d1"
    assert len(res["rows"]) == 1
    assert set(res["rows"][0].keys()) == set(CSV_COLS)
    # Chinese intact + ON_SALE row saleable True, counted
    assert "音乐" in res["rows"][0]["event_name"]
    assert res["counts"]["rows"] == 1
    assert res["counts"]["on_sale_observed"] == 1
    assert res["counts"]["pipeline_on_sale"] == 1
    # no write side-effect: root file set unchanged after read
    before = sorted(str(x.relative_to(root)) for x in root.rglob("*")
                    if x.is_file())
    rd.read_current(root)
    after = sorted(str(x.relative_to(root)) for x in root.rglob("*")
                   if x.is_file())
    assert before == after


def test_ok_direct(tmp_path):
    root = write_delivery(
        tmp_path, rows=[base_row(), base_row(ticket_status="ON_SALE",
                                             ticket_saleable="True")])
    res = rd.read_current(root)
    assert res["status"] == "OK"
    assert res["counts"]["rows"] == 2
    assert res["counts"]["on_sale_observed"] == 1


def test_pointer_missing(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    res = rd.read_current(root)
    assert res["status"] == "ERROR_POINTER_MISSING"
    assert "rows" not in res


def test_pointer_invalid_json(tmp_path):
    root = tmp_path / "proj"
    current = root / "M4_S3_CURRENT"
    current.mkdir(parents=True)
    (current / "current_run.json").write_text("{not json", encoding="utf-8")
    res = rd.read_current(root)
    assert res["status"] == "ERROR_POINTER_INVALID_JSON"


def test_pointer_missing_field(tmp_path):
    root = tmp_path / "proj"
    (root / "M4_S3_CURRENT").mkdir(parents=True)
    (root / "M4_S3_CURRENT" / "current_run.json").write_text(
        json.dumps({"delivery_id": "d1"}), encoding="utf-8")  # no csv_path
    res = rd.read_current(root)
    assert res["status"] == "ERROR_POINTER_INVALID_JSON"


def test_pointer_relative_dotdot_escape(tmp_path):
    root = write_delivery(tmp_path, pointer={
        "delivery_id": "d1",
        "csv_path": "../../escape.csv",
        "manifest_path": "M4_S3_RUNS/d1/m4_s3_manifest.json",
    })
    res = rd.read_current(root)
    assert res["status"] == "ERROR_POINTER_ESCAPE"


def test_pointer_absolute_escape(tmp_path):
    root = write_delivery(tmp_path, pointer={
        "delivery_id": "d1", "csv_path": "/absolute/path.csv",
        "manifest_path": "M4_S3_RUNS/d1/m4_s3_manifest.json",
    })
    res = rd.read_current(root)
    assert res["status"] == "ERROR_POINTER_ESCAPE"


def test_cross_delivery_reference_escape(tmp_path):
    # delivery_id is d1 but csv_path points into archive d2's dir.
    root = write_delivery(tmp_path, delivery_id="d1", pointer={
        "delivery_id": "d1",
        "csv_path": "M4_S3_RUNS/d2/m4_s3_recommendations.csv",
        "manifest_path": "M4_S3_RUNS/d1/m4_s3_manifest.json",
    })
    res = rd.read_current(root)
    assert res["status"] == "ERROR_POINTER_ESCAPE"


def test_symlink_escape(tmp_path):
    # csv is a symlink inside the archive pointing outside the archive. On
    # Windows, creating a symlink needs a privilege; skip if unavailable.
    import os
    import pytest
    outside = tmp_path / "outside.csv"
    outside.write_text("source,ticket_status\nszso,ON_SALE\n", encoding="utf-8")
    root = write_delivery(
        tmp_path, rows=[base_row()], csv_missing=True,
        temp_name="m4_s3_recommendations.csv")
    link = root / "M4_S3_RUNS" / "d1" / "m4_s3_recommendations.csv"
    try:
        os.symlink(outside, link)
    except OSError as exc:  # WinError 1314: no symlink privilege
        pytest.skip(f"symlink creation not permitted in this environment: {exc}")
    res = rd.read_current(root)
    assert res["status"] == "ERROR_POINTER_ESCAPE"


def test_manifest_missing(tmp_path):
    root = write_delivery(tmp_path, manifest_missing=True)
    res = rd.read_current(root)
    assert res["status"] == "ERROR_MANIFEST_MISSING"


def test_manifest_invalid_json(tmp_path):
    root = write_delivery(tmp_path)
    (root / "M4_S3_RUNS" / "d1" / "m4_s3_manifest.json").write_text(
        "{bad json", encoding="utf-8")
    res = rd.read_current(root)
    assert res["status"] == "ERROR_MANIFEST_INVALID"


def test_manifest_missing_key_field(tmp_path):
    root = write_delivery(tmp_path, manifest={
        "rebuild": "PASS",  # missing local_today / counts / on_sale_subset_count
    })
    res = rd.read_current(root)
    assert res["status"] == "ERROR_MANIFEST_INVALID"


def test_manifest_not_pass(tmp_path):
    root = write_delivery(tmp_path, manifest={
        **make_good_manifest(tmp_path), "rebuild": "STOPPED_RUN_ID_CONFLICT"})
    res = rd.read_current(root)
    assert res["status"] == "ERROR_MANIFEST_NOT_PASS"


def make_good_manifest(tmp_path, rows=None):
    rows = rows or [base_row()]
    return {
        "inputs": [], "run_id_conflicts": {}, "cross_source_fid_groups": 0,
        "local_today": "2026-11-17", "rebuild": "PASS",
        "counts": {"runs_rebuilt": 1, "observations": 1,
                   "events_projected": 1, "recommendable_rows": len(rows)},
        "status_counts": {}, "on_sale_subset_count": 0, "warnings": [],
    }


def test_csv_missing(tmp_path):
    root = write_delivery(tmp_path, csv_missing=True)
    res = rd.read_current(root)
    assert res["status"] == "ERROR_CSV_MISSING"


def test_csv_invalid_bad_encoding(tmp_path):
    root = write_delivery(tmp_path, csv_bytes=b"\xff\xfe\x00notadmin")
    res = rd.read_current(root)
    assert res["status"] == "ERROR_CSV_INVALID"


def test_csv_empty_header(tmp_path):
    root = write_delivery(tmp_path, rows=[], header=[])
    # header=[] -> only an empty header line is written; DictReader yields no
    # fieldnames -> empty header -> ERROR_CSV_INVALID
    res = rd.read_current(root)
    assert res["status"] == "ERROR_CSV_INVALID"


def test_csv_missing_required_column(tmp_path):
    # Drop the ticket_saleable column from the header -> missing required col.
    header = [c for c in CSV_COLS if c != "ticket_saleable"]
    root = write_delivery(tmp_path, rows=[base_row()], header=header)
    res = rd.read_current(root)
    assert res["status"] == "ERROR_CSV_INVALID"


def test_row_count_mismatch(tmp_path):
    # manifest says recommendable_rows=5 but CSV has 1 -> step 1 INCONSISTENT.
    root2 = write_delivery(
        tmp_path, manifest={
            **make_good_manifest(tmp_path),
            "counts": {"runs_rebuilt": 1, "observations": 1,
                       "events_projected": 1, "recommendable_rows": 5}})
    res = rd.read_current(root2)
    assert res["status"] == "ERROR_INCONSISTENT"


def test_ticket_saleable_invalid_value(tmp_path):
    root = write_delivery(tmp_path, rows=[base_row(ticket_saleable="Maybe")])
    res = rd.read_current(root)
    assert res["status"] == "ERROR_INCONSISTENT"
    assert res["issues"]  # contradiction/illegal recorded
    assert "rows" not in res


def test_ticket_saleable_contradicts_status(tmp_path):
    # saleable True but ticket_status UNKNOWN -> step 0 failure.
    root = write_delivery(tmp_path, rows=[base_row(ticket_saleable="True")])
    res = rd.read_current(root)
    assert res["status"] == "ERROR_INCONSISTENT"
    assert res["issues"]


def test_step0_failure_blocks_step1(tmp_path):
    # A contradiction AND a manifest row-count mismatch: must report step-0
    # INCONSISTENT, never proceed to report the step-1 mismatch as success.
    root = write_delivery(
        tmp_path, rows=[base_row(ticket_saleable="True")],
        manifest={
            **make_good_manifest(tmp_path),
            "counts": {"runs_rebuilt": 1, "observations": 1,
                       "events_projected": 1, "recommendable_rows": 99}})
    res = rd.read_current(root)
    assert res["status"] == "ERROR_INCONSISTENT"
    assert res["issues"]  # step-0 failure recorded; not swallowed


def test_on_sale_subset_mismatch(tmp_path):
    # One INCLUDED&ON_SALE row in CSV, but manifest says 3 -> step 2 INCONSISTENT.
    rows = [base_row(), base_row(ticket_status="ON_SALE",
                                 ticket_saleable="True")]
    root = write_delivery(
        tmp_path, rows=rows,
        manifest={**make_good_manifest(tmp_path, rows),
                  "on_sale_subset_count": 3})
    res = rd.read_current(root)
    assert res["status"] == "ERROR_INCONSISTENT"


def test_utf8_bom_and_chinese(tmp_path):
    root = write_delivery(tmp_path, rows=[base_row(event_name="海之交响")])
    res = rd.read_current(root)
    assert res["status"] == "OK"
    assert res["rows"][0]["event_name"] == "海之交响"
    assert res["rows"][0]["city"] == "深圳"


def test_cli_exit_codes(tmp_path):
    ok_root = write_delivery(tmp_path)
    assert rd.main(["--root", str(ok_root)]) == 0
    missing_root = tmp_path / "empty"
    missing_root.mkdir()
    assert rd.main(["--root", str(missing_root)]) == 2
