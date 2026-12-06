"""M4-S4-S1 — minimal tests for the thin publish layer only.

Covers ONLY the new ``scripts/publish_m4_s3_current.py`` (archive + pointer +
replacement + failure behaviour). It does NOT re-test the already-frozen
rebuild / recommendation filter / cross-source validation (those are covered by
M4-S3-S1 / M4-S4-S2 / M4-S4-S4 tests). No network is used: inputs are minimal
synthetic NDJSON that replay cleanly through the existing read path, and all
output lands in per-test tmp dirs via the ``publish(..., root)`` seam.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "chordin_event_crawler"))

spec = importlib.util.spec_from_file_location(
    "publish_m4_s3_current", ROOT / "scripts" / "publish_m4_s3_current.py")
pub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pub)

from chordins_core.pipeline import recommendation_filter as rf  # noqa: E402


def _ndjson(path: Path, source: str, run_id: str, *, date_v="2026-11-17",
            event_id="F1", ticket_status="UNKNOWN") -> None:
    """A minimal, complete, replay-clean REAL_RUNTIME-style NDJSON run."""
    event = {
        "event_id": event_id, "source": source, "event_name": "贝多芬音乐会",
        "event_date": date_v, "start_time": "19:00", "city": "深圳",
        "venue": "深圳音乐厅", "music_scope": "CLASSICAL",
        "data_status": "VERIFIED", "ticket_status": ticket_status,
        "program": "贝多芬第五交响曲", "performers": "深圳交响乐团",
    }
    rows = [
        {"type": "run_header", "run_id": run_id, "source": source},
        {"type": "event", "run_id": run_id, "seq": 0,
         "obs_id": f"{run_id}:0", "source": source,
         "observed_at": date_v + "T00:00:00+00:00",
         "event_json": event, "snapshot_hash": "fixture"},
        {"type": "run_meta", "run_id": run_id, "source": source,
         "outcome": "ok_with_output", "events_emitted": 1},
    ]
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def _inputs(tmp_path, sources_runids):
    """Build NDJSON files and return ``list[(path, source, evidence_level)]``."""
    result = []
    for i, (src, run_id) in enumerate(sources_runids):
        p = tmp_path / f"{src}_{i}.ndjson"
        _ndjson(p, src, run_id)
        result.append((p, src, "REAL_RUNTIME"))
    return result


def test_first_pass_publish_creates_archive_and_pointer(tmp_path):
    root = tmp_path / "proj"
    inputs = _inputs(tmp_path, [("szso", "run-szso-1")])
    ptr = pub.publish(inputs, root, today=date(2026, 11, 17),
                      delivery_id="20261117-0001")

    # archive dir with CSV + manifest + inputs copy
    archive = root / "M4_S3_RUNS" / "20261117-0001"
    assert (archive / "m4_s3_recommendations.csv").is_file()
    assert (archive / "m4_s3_manifest.json").is_file()
    assert len(list((archive / "inputs").glob("*.ndjson"))) == 1

    # pointer file is the ONLY file in CURRENT; content + relative paths resolve
    current = root / "M4_S3_CURRENT"
    assert sorted(p.name for p in current.iterdir()) == ["current_run.json"]
    assert ptr["delivery_id"] == "20261117-0001"
    assert ptr["local_today"] == "2026-11-17"
    assert ptr["window_days"] == rf.WINDOW_DAYS

    assert (root / ptr["csv_path"]).is_file()
    assert (root / ptr["manifest_path"]).is_file()
    manifest = json.loads((root / ptr["manifest_path"]).read_text(encoding="utf-8"))
    assert manifest["rebuild"] == "PASS"


def test_conflict_run_keeps_old_pointer(tmp_path):
    root = tmp_path / "proj"
    # seed an existing "current" pointer
    current = root / "M4_S3_CURRENT"
    current.mkdir(parents=True)
    (current / "current_run.json").write_text(
        json.dumps({"delivery_id": "keep-me"}), encoding="utf-8")

    # conflicting inputs share ONE run_id -> run() returns rebuild STOPPED
    inputs = _inputs(tmp_path, [("a", "dup"), ("b", "dup")])
    try:
        pub.publish(inputs, root, today=date(2026, 11, 17),
                    delivery_id="20261117-9999")
        raise AssertionError("expected PublishError on conflict")
    except pub.PublishError:
        pass

    # old pointer untouched; nothing new published to CURRENT
    got = json.loads((current / "current_run.json").read_text(encoding="utf-8"))
    assert got["delivery_id"] == "keep-me"
    assert not (root / "M4_S3_RUNS" / "20261117-9999" / "current_run.json").exists()


def test_explicit_and_default_today_recorded(tmp_path):
    root = tmp_path / "proj"
    # explicit today
    ptr = pub.publish(_inputs(tmp_path, [("szso", "r1")]), root,
                      today=date(2026, 11, 17), delivery_id="a1")
    assert ptr["local_today"] == "2026-11-17"

    # default today (today=None) -> publisher uses event-city local date, recorded
    ptr2 = pub.publish(_inputs(tmp_path, [("szso", "r2")]), root,
                       today=None, delivery_id="a2")
    # must be a real ISO date (never "None")
    date.fromisoformat(ptr2["local_today"])
    # and it matches what the frozen filter considers "today" for 深圳
    assert ptr2["local_today"] == str(rf.local_today("深圳"))


def test_second_pass_publishes_new_pointer_keeps_old_archive(tmp_path):
    root = tmp_path / "proj"
    pub.publish(_inputs(tmp_path, [("szso", "r1")]), root,
                today=date(2026, 11, 17), delivery_id="first")
    old_archive = root / "M4_S3_RUNS" / "first"
    assert old_archive.exists()

    pub.publish(_inputs(tmp_path, [("szso", "r2")]), root,
                today=date(2026, 11, 18), delivery_id="second")

    ptr = json.loads((root / "M4_S3_CURRENT" / "current_run.json")
                     .read_text(encoding="utf-8"))
    assert ptr["delivery_id"] == "second"
    assert ptr["local_today"] == "2026-11-18"
    # old archive retained, not overwritten
    assert old_archive.exists()
    assert (old_archive / "m4_s3_recommendations.csv").is_file()


def test_pointer_relative_paths_locate_csv_and_manifest(tmp_path):
    root = tmp_path / "proj"
    pub.publish(_inputs(tmp_path, [("szso", "r1")]), root,
                today=date(2026, 11, 17), delivery_id="locate")
    ptr = json.loads((root / "M4_S3_CURRENT" / "current_run.json")
                     .read_text(encoding="utf-8"))
    assert (root / ptr["csv_path"]).is_file()
    assert (root / ptr["manifest_path"]).is_file()
    manifest = json.loads((root / ptr["manifest_path"]).read_text(encoding="utf-8"))
    assert manifest["rebuild"] == "PASS"


def test_existing_delivery_id_archive_is_refused_and_preserved(tmp_path):
    root = tmp_path / "proj"
    delivery_id = "20261117-8888"

    # 1) pre-create an archive dir with an existing file
    archive = root / "M4_S3_RUNS" / delivery_id
    archive.mkdir(parents=True)
    sentinel = archive / "keep.txt"
    sentinel.write_text("original-content", encoding="utf-8")

    # 2) pre-create an old current pointer
    current = root / "M4_S3_CURRENT"
    current.mkdir(parents=True)
    (current / "current_run.json").write_text(
        json.dumps({"delivery_id": "old-run"}), encoding="utf-8")

    # 3) publish with the SAME delivery_id must fail WITHOUT calling run()
    with mock.patch.object(pub.rm, "run") as mock_run:
        try:
            pub.publish(_inputs(tmp_path, [("szso", "r1")]), root,
                        today=date(2026, 11, 17), delivery_id=delivery_id)
            raise AssertionError("expected PublishError for existing delivery_id")
        except pub.PublishError as exc:
            assert exc.code == 3  # the dedicated immutable-archive guard

        # 7) underlying run() must NOT have been invoked
        mock_run.assert_not_called()

    # 4) existing archive file unchanged
    assert sentinel.read_text(encoding="utf-8") == "original-content"
    assert sorted(p.name for p in archive.iterdir()) == ["keep.txt"]

    # 5/6) old pointer unchanged (still points to old-run, no new pointer written)
    got = json.loads((current / "current_run.json").read_text(encoding="utf-8"))
    assert got["delivery_id"] == "old-run"
