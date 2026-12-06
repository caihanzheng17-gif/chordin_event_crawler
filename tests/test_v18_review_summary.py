import datetime
import json
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from chordins_core.models.event import Event
from chordins_core.pipeline import audit_log, bridge_candidate, candidate_export, review_log
from scripts import review_summary, view_review_history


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


def _decide(review: Path, snapshot: Path) -> int:
    sha = review_log.snapshot_sha256(snapshot.read_bytes())
    review_log.decide(
        review, snapshot, "runA:1", "runB:2", "BRIDGE_ARTIST_ALIAS",
        "ACCEPT", "reviewer-a", expected_snapshot_sha256=sha,
        fsync_dir=lambda _directory: None,
    )
    return sha


def _write_run(tmp_path: Path, source: str, event: Event, index: int) -> Path:
    _run_id, run = audit_log.start(
        source, "2026-10-16T10:00:00+08:00", "test@v1.8-s2", tmp_path)
    run.append_event(event, f"2026-10-16T10:01:0{index}+08:00")
    run.finish("ok_with_output", 1, 0, "2026-10-16T10:02:00+08:00")
    return run.path


def _run(args: list[str], capsys) -> tuple[int, str, str]:
    code = review_summary.main(args)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_snapshot_summary_includes_all_candidates_and_is_read_only(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    _decide(review, snapshot)
    before = (snapshot.read_bytes(), review.read_bytes(), set(tmp_path.iterdir()))

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
    ], capsys)

    assert code == review_log.EXIT_OK and not err
    assert "snapshot_status: verified" in out
    assert "candidate_filter_applied: false" in out
    assert "candidate_count: 2" in out
    assert "status: ACCEPT" in out and "record_count: 1" in out
    assert "status: UNSEEN" in out and "Unreviewed Event" in out
    assert "source=wu" in out and "bilingual" in out
    assert "merged: false" in out and "confirmed: false" in out
    assert "摘要生成时间，非审核时间" in out
    assert (snapshot.read_bytes(), review.read_bytes(), set(tmp_path.iterdir())) == before


def test_r2_helpers_match_s1_current_output(tmp_path):
    snapshot = tmp_path / "export.json"
    _snapshot(snapshot)
    doc = json.loads(snapshot.read_text(encoding="utf-8"))
    for obs_id in ("runA:1", "runB:2", "runC:3"):
        assert review_summary._observation_map(doc)[obs_id] == \
            view_review_history._observation_map(doc)[obs_id]
        assert review_summary._event_summary(
            review_summary._observation_map(doc)[obs_id]) == \
            view_review_history._event_summary(
                view_review_history._observation_map(doc)[obs_id])
    assert review_summary._matching_candidate(
        doc, "runB:2", "runA:1", None) == view_review_history._matching_candidate(
            doc, "runB:2", "runA:1", None)


def test_real_khatia_fixture_summary_preserves_candidate_export_fields(tmp_path, capsys):
    fixtures = _ROOT / "chordins_core" / "fixtures"
    wu_html = (fixtures / "wu_promotion" / "news_1437.html").read_text(encoding="utf-8")
    wu_home = (fixtures / "wu_promotion" / "tour_slider.html").read_text(encoding="utf-8")
    from chordins_core.sources import wu_promotion, xinghai

    window = wu_promotion.parse_homepage_windows(wu_home)["Khatia Buniatishvili China Tour"]
    wu_events = wu_promotion.build_events_from_article(
        wu_html, "1437", window, today=datetime.date(2026, 11, 12), cities=("广州",))
    detail = json.loads((fixtures / "xinghai" / "detail_22010.json").read_text(encoding="utf-8"))
    sessions = json.loads((fixtures / "xinghai" / "sessions_22010_2026-11-12.json")
                          .read_text(encoding="utf-8"))["data"]
    program = xinghai.parse_program_info(detail)
    xinghai_events = xinghai.build_events(detail_payload=detail, sessions=sessions,
                                          program=program)
    assert len(wu_events) == len(xinghai_events) == 1

    wu_run = _write_run(tmp_path, "wupromotion", wu_events[0], 1)
    xinghai_run = _write_run(tmp_path, "xinghai", xinghai_events[0], 2)
    index = bridge_candidate.index_runs_with_bridge(wu_run, xinghai_run)
    snapshot = tmp_path / "real-candidate-export.json"
    snapshot.write_text(candidate_export.render_candidate_index(index), encoding="utf-8")
    review = tmp_path / "reviews.ndjson"
    exported = json.loads(snapshot.read_text(encoding="utf-8"))
    bridge = next(row for row in exported["candidates"]
                  if row["reason"] == "BRIDGE_ARTIST_ALIAS")

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
    ], capsys)

    assert code == 0 and not err
    assert f"candidate: {bridge['obs_a']} <-> {bridge['obs_b']} | BRIDGE_ARTIST_ALIAS" in out
    assert '\"entity\":\"khatia-buniatishvili\"' in out
    assert "bilingual" in out
    assert "merged: false" in out and "confirmed: false" in out
    assert "status: UNSEEN" in out and "record_count: 0" in out
    assert not review.exists()

    # Real-fixture + ledger parity: summary state/events reflect history() as-is.
    sha = review_log.snapshot_sha256(snapshot.read_bytes())
    review_log.decide(
        review, snapshot, bridge["obs_a"], bridge["obs_b"], bridge["reason"],
        "ACCEPT", "fixture-reviewer", expected_snapshot_sha256=sha,
        fsync_dir=lambda _directory: None,
    )
    expected = review_log.history(review, snapshot=snapshot)
    expected_item = next(item for item in expected["candidates"]
                         if tuple(item["candidate_key"]) ==
                         (sha, bridge["obs_a"], bridge["obs_b"], bridge["reason"]))
    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
    ], capsys)
    assert code == 0 and not err
    assert f"status: {expected_item['status']}" in out
    assert f"record_count: {expected_item['record_count']}" in out
    assert "DECIDE #1 ACCEPT — actor=fixture-reviewer" in out


def test_revoked_history_remains_visible_with_unseen_derived_state(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    sha = _snapshot(snapshot)
    _decide(review, snapshot)
    review_log.revoke(
        review, snapshot, "runA:1", "runB:2", "BRIDGE_ARTIST_ALIAS", 1,
        "reviewer-b", expected_snapshot_sha256=sha,
        fsync_dir=lambda _directory: None,
    )

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", "runA:1", "--obs-b", "runB:2",
    ], capsys)

    assert code == 0 and not err
    assert "candidate_filter_applied: true" in out
    assert "status: UNSEEN" in out and "record_count: 2" in out
    assert "DECIDE #1 ACCEPT" in out and "REVOKE -> #1" in out


def test_unverifiable_snapshot_withholds_all_ledger_rows(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    _decide(review, snapshot)
    snapshot.unlink()

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", "runA:1", "--obs-b", "runB:2",
    ], capsys)

    assert code == 0 and not err
    assert "snapshot_status: snapshot_unverifiable" in out
    assert "candidate_filter_applied: false" in out
    assert "reviewer-a" not in out and "DECIDE" not in out
    assert "摘要抑制" in out


def test_missing_candidate_is_error_not_unseen(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    _snapshot(snapshot)
    code, out, err = _run([
        "--review-file", str(tmp_path / "reviews.ndjson"),
        "--snapshot", str(snapshot), "--obs-a", "missing:1", "--obs-b", "missing:2",
    ], capsys)
    assert code == review_log.EXIT_INVALID
    assert not out and "does not resolve to exactly one candidate" in err
    assert "UNSEEN" not in err


def test_corrupt_ledger_fails_closed_without_partial_summary(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    review.write_bytes(b'{"schema":"candidate-review"}\nnot-json\n')
    before = review.read_bytes()

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
    ], capsys)

    assert code == review_log.EXIT_CORRUPT
    assert not out and "line 1: missing fields" in err
    assert review.read_bytes() == before


def test_full_snapshot_with_unsupported_reason_fails_closed_c1(tmp_path, capsys):
    # C1 (ACCEPTABLE_LIMITATION): S2's full-snapshot rendering validates every
    # candidate reason against the supported set; an unknown reason exits 2 and
    # withholds the whole summary. Unlike S1, S2 does not render such a snapshot.
    # This test pins that fail-closed behavior: no partial summary, ledger bytes
    # untouched. It exercises the full-snapshot path (no --obs-a/--obs-b).
    valid_snap = tmp_path / "export-ok.json"
    _snapshot(valid_snap)
    review = tmp_path / "reviews.ndjson"
    _decide(review, valid_snap)
    before = review.read_bytes()

    bad_snap = tmp_path / "export-unknown-reason.json"
    bad_snap.write_text(json.dumps({
        "schema": "candidate-export", "version": 1,
        "observations": [
            {"obs_id": "runA:1", "source": "wu", "event": {"event_name": "X"}},
            {"obs_id": "runB:2", "source": "xh", "event": {"event_name": "Y"}},
        ],
        "candidates": [
            {"obs_a": "runA:1", "obs_b": "runB:2", "reason": "NOT_A_REAL_REASON",
             "merged": False, "confirmed": False, "bridge_evidence": None},
        ],
    }, ensure_ascii=False), encoding="utf-8")

    # Confirm the bad snapshot is otherwise valid and verifiable, so the only
    # failure cause is the unsupported reason (render-time, full-snapshot path).
    checked = review_log.history(review, snapshot=bad_snap)
    assert checked["snapshot_status"] == "verified" and checked["snapshot_sha256"]

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(bad_snap),
    ], capsys)

    assert code == review_log.EXIT_INVALID  # 2, not 0
    assert not out                          # no partial / normal summary
    assert "unsupported reason" in err
    assert review.read_bytes() == before    # ledger bytes unchanged


@pytest.mark.parametrize("args", [
    ["--obs-a", "runA:1"],
    ["--reason", "BRIDGE_ARTIST_ALIAS"],
    ["--snapshot-sha256", "0" * 64],
    ["--output", "summary.txt"],
])
def test_invalid_arguments_exit_two_before_reading_inputs(tmp_path, capsys, monkeypatch, args):
    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("history must not be called for invalid arguments")

    monkeypatch.setattr(review_summary.review_log, "history", fail_if_called)
    code, out, err = _run([
        "--review-file", str(tmp_path / "not-created.ndjson"),
        "--snapshot", str(tmp_path / "not-created.json"), *args,
    ], capsys)
    assert code == 2
    assert not out and err
    assert not (tmp_path / "not-created.ndjson").exists()


def test_snapshot_change_during_assembly_withholds_summary(tmp_path, capsys, monkeypatch):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    original_history = review_summary.review_log.history
    changed = False

    def history_then_change(*args, **kwargs):
        nonlocal changed
        result = original_history(*args, **kwargs)
        if not changed:
            changed = True
            snapshot.write_bytes(snapshot.read_bytes() + b" ")
        return result

    monkeypatch.setattr(review_summary.review_log, "history", history_then_change)
    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
    ], capsys)
    assert code == review_log.EXIT_INVALID
    assert not out and "snapshot changed" in err


def test_absent_ledger_is_read_as_empty_without_creating_it(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
    ], capsys)
    assert code == 0 and not err
    assert "UNSEEN" in out and "record_count: 0" in out
    assert not review.exists()
    assert not list(tmp_path.glob("*.lock"))
    assert not list(tmp_path.glob("*.tmp"))


def test_generated_timestamp_is_variable_but_labelled(tmp_path, capsys, monkeypatch):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    values = iter(["2026-10-24T10:00:00Z", "2026-10-24T10:00:01Z"])
    monkeypatch.setattr(review_summary, "_generated_at", lambda: next(values))
    args = ["--review-file", str(review), "--snapshot", str(snapshot)]

    first_code, first, first_err = _run(args, capsys)
    second_code, second, second_err = _run(args, capsys)
    assert first_code == second_code == 0 and not first_err and not second_err
    assert "[generated: 2026-10-24T10:00:00Z]" in first
    assert "[generated: 2026-10-24T10:00:01Z]" in second
    assert first.split("[generated:")[0] == second.split("[generated:")[0]


def test_cli_subprocess_is_read_only(tmp_path):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    _decide(review, snapshot)
    before = (snapshot.read_bytes(), review.read_bytes(), set(tmp_path.iterdir()))
    script = _ROOT / "scripts" / "review_summary.py"
    result = subprocess.run(
        [sys.executable, str(script), "--review-file", str(review),
         "--snapshot", str(snapshot)],
        cwd=_ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0
    assert "snapshot_status: verified" in result.stdout
    assert "candidate: runA:1 <-> runB:2" in result.stdout
    assert not result.stderr
    assert (snapshot.read_bytes(), review.read_bytes(), set(tmp_path.iterdir())) == before
