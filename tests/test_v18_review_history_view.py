import json
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts import view_review_history as viewer
from chordins_core.pipeline import review_log


def _snapshot(path: Path) -> str:
    doc = {
        "schema": "candidate-export",
        "version": 1,
        "observations": [
            {"obs_id": "runA:1", "source": "wu", "event": {
                "event_name": "Pianist Example", "city": "Guangzhou",
                "event_date": "2026-11-12", "start_time": "20:00",
                "venue": "Xinghai Concert Hall", "performers": "Example"}},
            {"obs_id": "runB:2", "source": "xinghai", "event": {
                "event_name": "Example Piano Recital", "city": "Guangzhou"}},
            {"obs_id": "runC:3", "source": "other", "event": {
                "event_name": "Unreviewed Event", "city": "Shanghai"}},
        ],
        "candidates": [
            {"obs_a": "runA:1", "obs_b": "runB:2",
             "reason": "BRIDGE_ARTIST_ALIAS", "merged": False,
             "confirmed": False, "bridge_evidence": {"bilingual": True}},
            {"obs_a": "runA:1", "obs_b": "runC:3",
             "reason": "PROBABLE_DUPLICATE", "merged": False,
             "confirmed": False, "bridge_evidence": None},
        ],
    }
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return review_log.snapshot_sha256(path.read_bytes())


def _record(review: Path, snapshot: Path) -> None:
    sha = review_log.snapshot_sha256(snapshot.read_bytes())
    review_log.decide(
        review, snapshot, "runA:1", "runB:2", "BRIDGE_ARTIST_ALIAS",
        "ACCEPT", "reviewer-a", expected_snapshot_sha256=sha,
        fsync_dir=lambda _directory: None,
    )


def _run(args: list[str], capsys) -> tuple[int, str, str]:
    code = viewer.main(args)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_snapshot_view_shows_all_candidates_and_event_history_read_only(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    _record(review, snapshot)
    snapshot_before, review_before = snapshot.read_bytes(), review.read_bytes()

    code, out, err = _run(["--review-file", str(review), "--snapshot", str(snapshot)], capsys)

    assert code == 0 and not err
    assert "snapshot_status: verified" in out
    assert "candidate_count: 2" in out
    assert "status: ACCEPT" in out and "record_count: 1" in out
    assert "DECIDE #1 ACCEPT" in out and "reviewer-a" in out
    assert "status: UNSEEN" in out and "Unreviewed Event" in out
    assert "merged: false" in out and "confirmed: false" in out
    assert snapshot.read_bytes() == snapshot_before
    assert review.read_bytes() == review_before


def test_unverifiable_snapshot_never_displays_unfiltered_ledger_as_candidate_history(
        tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    _record(review, snapshot)
    snapshot.unlink()

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", "runA:1", "--obs-b", "runB:2",
        "--reason", "BRIDGE_ARTIST_ALIAS",
    ], capsys)

    assert code == 0 and not err
    assert "snapshot_status: snapshot_unverifiable" in out
    assert "candidate_filter_applied: false" in out
    assert "Candidate-specific history is withheld" in out
    assert "reviewer-a" not in out
    assert "DECIDE ACCEPT" not in out


def test_candidate_not_found_is_an_error_not_unseen(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", "missing:1", "--obs-b", "missing:2",
    ], capsys)

    assert code == review_log.EXIT_INVALID
    assert not out
    assert "does not resolve to exactly one candidate" in err
    assert "UNSEEN" not in err
    assert not review.exists()


def test_corrupt_ledger_fails_closed_without_partial_timeline(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    review.write_bytes(b'{"schema":"candidate-review"}\nnot-json\n')

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
    ], capsys)

    assert code == review_log.EXIT_CORRUPT
    assert not out
    assert "line 1: missing fields" in err
    assert "DECIDE" not in out
    assert review.read_bytes().endswith(b"not-json\n")


def test_incomplete_candidate_arguments_are_rejected(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", "runA:1",
    ], capsys)

    assert code == 2
    assert not out
    assert "must be supplied together" in err


def test_script_entrypoint_runs_as_read_only_cli(tmp_path):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    _record(review, snapshot)
    snapshot_before, review_before = snapshot.read_bytes(), review.read_bytes()
    script = _ROOT / "scripts" / "view_review_history.py"

    result = subprocess.run(
        [sys.executable, str(script), "--review-file", str(review),
         "--snapshot", str(snapshot)],
        cwd=_ROOT, capture_output=True, text=True, check=False,
    )

    assert result.returncode == 0
    assert "snapshot_status: verified" in result.stdout
    assert "DECIDE #1 ACCEPT" in result.stdout
    assert result.stderr == ""
    assert snapshot.read_bytes() == snapshot_before
    assert review.read_bytes() == review_before
