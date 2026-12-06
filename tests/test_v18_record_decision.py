import json
import os
import subprocess
import sys
import datetime
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from chordins_core.pipeline import review_log  # noqa: E402
from scripts import record_decision as cli  # noqa: E402


def _snapshot(path: Path) -> bytes:
    document = {
        "schema": "candidate-export",
        "version": 1,
        "observations": [
            {"obs_id": "run-a:1", "source": "source-a", "event": {"event_name": "A"}},
            {"obs_id": "run-b:2", "source": "source-b", "event": {"event_name": "B"}},
        ],
        "candidates": [
            {
                "obs_a": "run-a:1",
                "obs_b": "run-b:2",
                "reason": "BRIDGE_ARTIST_ALIAS",
                "merged": False,
                "confirmed": False,
                "matched": False,
                "id": "",
                "of_id": None,
                "bridge_evidence": {"entity": "example"},
            }
        ],
    }
    data = json.dumps(document, ensure_ascii=False, sort_keys=True).encode("utf-8")
    path.write_bytes(data)
    return data


def _durable(_directory: Path) -> None:
    return None


def _write_run(tmp_path: Path, source: str, event, index: int) -> Path:
    from chordins_core.pipeline import audit_log

    _run_id, run = audit_log.start(
        source, "2026-10-16T10:00:00+08:00", "test@v1.8-s3", tmp_path)
    run.append_event(event, f"2026-10-16T10:01:0{index}+08:00")
    run.finish("ok_with_output", 1, 0, "2026-10-16T10:02:00+08:00")
    return run.path


def test_decide_writes_through_frozen_api_and_reads_back(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    snapshot_before = _snapshot(snapshot)

    code = cli.main(
        [
            "decide",
            "--review-file", str(review),
            "--snapshot", str(snapshot),
            "--obs-a", "run-b:2",
            "--obs-b", "run-a:1",
            "--reason", "BRIDGE_ARTIST_ALIAS",
            "--decision", "ACCEPT",
            "--actor", "reviewer",
            "--yes",
        ],
        fsync_dir=_durable,
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_OK
    assert captured.err == ""
    assert "DECIDE" in captured.out and "ACCEPT" in captured.out
    assert "UNSEEN" in captured.out and "ACCEPT" in captured.out
    assert review_log.history(
        review,
        snapshot=snapshot,
        obs_a="run-a:1",
        obs_b="run-b:2",
        reason="BRIDGE_ARTIST_ALIAS",
    )["candidates"][0]["status"] == "ACCEPT"
    assert snapshot.read_bytes() == snapshot_before
    assert not list(tmp_path.glob("*.lock"))
    assert not list(tmp_path.glob("*.tmp"))


def test_preview_is_read_only_and_exits_without_confirmation(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    snapshot_before = _snapshot(snapshot)

    code = cli.main(
        [
            "decide",
            "--review-file", str(review),
            "--snapshot", str(snapshot),
            "--obs-a", "run-a:1",
            "--obs-b", "run-b:2",
            "--reason", "BRIDGE_ARTIST_ALIAS",
            "--decision", "DEFER",
            "--actor", "reviewer",
            "--preview",
        ],
        input_fn=lambda: pytest.fail("preview must not request confirmation"),
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_OK
    assert captured.err == ""
    assert "preview_only: true" in captured.out
    assert "current_status: UNSEEN" in captured.out
    assert not review.exists()
    assert snapshot.read_bytes() == snapshot_before
    assert not list(tmp_path.glob(".*.lock"))
    assert not list(tmp_path.glob("*.tmp"))


def test_confirmation_eof_cancels_without_writing(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    snapshot_before = _snapshot(snapshot)

    def eof():
        raise EOFError

    code = cli.main(
        [
            "decide",
            "--review-file", str(review),
            "--snapshot", str(snapshot),
            "--obs-a", "run-a:1",
            "--obs-b", "run-b:2",
            "--reason", "BRIDGE_ARTIST_ALIAS",
            "--decision", "REJECT",
            "--actor", "reviewer",
        ],
        input_fn=eof,
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_INVALID
    assert captured.out == ""
    assert "Cancelled; no write performed." in captured.err
    assert not review.exists()
    assert snapshot.read_bytes() == snapshot_before
    assert not list(tmp_path.glob(".*.lock"))
    assert not list(tmp_path.glob("*.tmp"))


def test_revoke_delegates_target_validation_and_reads_back(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    expected = review_log.snapshot_sha256(snapshot.read_bytes())
    review_log.decide(
        review, snapshot, "run-a:1", "run-b:2", "BRIDGE_ARTIST_ALIAS",
        "ACCEPT", "reviewer", expected_snapshot_sha256=expected,
        fsync_dir=_durable,
    )

    code = cli.main(
        [
            "revoke",
            "--review-file", str(review),
            "--snapshot", str(snapshot),
            "--obs-a", "run-b:2",
            "--obs-b", "run-a:1",
            "--reason", "BRIDGE_ARTIST_ALIAS",
            "--decision-idx", "1",
            "--actor", "reviewer",
            "--yes",
        ],
        fsync_dir=_durable,
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_OK
    assert captured.err == ""
    assert "write_record: REVOKE" in captured.out
    assert "revokes_decision_idx: 1" in captured.out
    assert "readback_status: UNSEEN" in captured.out
    assert "readback_record_count: 2" in captured.out
    history = review_log.history(review, snapshot=snapshot, obs_a="run-a:1",
                                 obs_b="run-b:2", reason="BRIDGE_ARTIST_ALIAS")
    assert history["candidates"][0]["status"] == "UNSEEN"


def test_5a_keeps_nonzero_exit_and_stderr_recovery_guidance(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)

    def fail_dir_sync(_directory):
        raise OSError("injected directory fsync failure")

    code = cli.main(
        [
            "decide",
            "--review-file", str(review),
            "--snapshot", str(snapshot),
            "--obs-a", "run-a:1",
            "--obs-b", "run-b:2",
            "--reason", "BRIDGE_ARTIST_ALIAS",
            "--decision", "ACCEPT",
            "--actor", "reviewer",
            "--yes",
        ],
        fsync_dir=fail_dir_sync,
    )
    captured = capsys.readouterr()

    assert code == 5
    assert captured.out == ""
    assert "error [5A]" in captured.err
    assert "durability is unconfirmed" in captured.err
    assert "do not retry blindly" in captured.err
    assert "Current ledger observation (not attributed" in captured.err
    assert review.exists()
    row = review_log.read_ledger(review)[0]
    assert row["action"] == "DECIDE" and row["decision"] == "ACCEPT"


def test_5b_keeps_unknown_exit_and_does_not_attribute_readback(tmp_path, capsys):
    import os

    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)

    def replace_then_report_error(source, target):
        os.replace(source, target)
        raise OSError("injected ambiguous replace result")

    code = cli.main(
        [
            "decide",
            "--review-file", str(review),
            "--snapshot", str(snapshot),
            "--obs-a", "run-a:1",
            "--obs-b", "run-b:2",
            "--reason", "BRIDGE_ARTIST_ALIAS",
            "--decision", "DEFER",
            "--actor", "reviewer",
            "--yes",
        ],
        replace=replace_then_report_error,
        fsync_dir=_durable,
    )
    captured = capsys.readouterr()

    assert code == 7
    assert captured.out == ""
    assert "error [5B]" in captured.err
    assert "do not retry blindly" in captured.err
    assert "Current ledger observation (not attributed" in captured.err
    assert review_log.read_ledger(review)[0]["decision"] == "DEFER"


def test_replace_failure_before_effect_exits_6_and_writes_nothing(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    snapshot_before = _snapshot(snapshot)

    def fail_replace(source, target):
        raise OSError("injected pre-effect replace failure")

    code = cli.main(
        [
            "decide", "--review-file", str(review), "--snapshot", str(snapshot),
            "--obs-a", "run-a:1", "--obs-b", "run-b:2",
            "--reason", "BRIDGE_ARTIST_ALIAS", "--decision", "ACCEPT",
            "--actor", "reviewer", "--yes",
        ],
        replace=fail_replace,
        fsync_dir=_durable,
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_WRITE_FAILED  # 6
    assert captured.out == ""
    assert "error [6]" in captured.err
    assert not review.exists()  # replace never took effect; no ledger written
    assert snapshot.read_bytes() == snapshot_before
    assert not list(tmp_path.glob(".reviews.ndjson.*.tmp"))
    assert not list(tmp_path.glob("*.lock"))


def test_snapshot_change_after_preview_fails_closed_without_write(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)

    def confirm_after_changing_snapshot():
        snapshot.write_bytes(snapshot.read_bytes() + b" ")
        return "yes"

    code = cli.main(
        [
            "decide",
            "--review-file", str(review),
            "--snapshot", str(snapshot),
            "--obs-a", "run-a:1",
            "--obs-b", "run-b:2",
            "--reason", "BRIDGE_ARTIST_ALIAS",
            "--decision", "ACCEPT",
            "--actor", "reviewer",
        ],
        input_fn=confirm_after_changing_snapshot,
        fsync_dir=_durable,
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_INVALID
    assert captured.out == ""
    assert "snapshot_sha256 does not match" in captured.err
    assert not review.exists()


def test_snapshot_sha256_override_is_not_accepted(tmp_path, capsys):
    snapshot = tmp_path / "must-not-be-read.json"
    review = tmp_path / "reviews.ndjson"
    code = cli.main([
        "decide", "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", "run-a:1", "--obs-b", "run-b:2",
        "--reason", "BRIDGE_ARTIST_ALIAS", "--decision", "ACCEPT",
        "--actor", "reviewer", "--snapshot-sha256", "0" * 64,
    ])
    captured = capsys.readouterr()

    assert code == review_log.EXIT_INVALID
    assert "unrecognized arguments: --snapshot-sha256" in captured.err
    assert not review.exists()


@pytest.mark.parametrize("args", [
    ["DECIDE"],
    ["decide", "--review-file", "reviews", "--snapshot", "missing",
     "--obs-a", "run-a:1", "--reason", "BRIDGE_ARTIST_ALIAS",
     "--decision", "ACCEPT", "--actor", "reviewer"],
    ["decide", "--review-file", "reviews", "--snapshot", "missing",
     "--obs-a", "run-a:1", "--obs-b", "run-b:2",
     "--reason", "BRIDGE_ARTIST_ALIAS", "--decision", "ACCEPT",
     "--decision-idx", "1", "--actor", "reviewer"],
    ["revoke", "--review-file", "reviews", "--snapshot", "missing",
     "--obs-a", "run-a:1", "--obs-b", "run-b:2",
     "--reason", "BRIDGE_ARTIST_ALIAS", "--decision", "ACCEPT",
     "--decision-idx", "1", "--actor", "reviewer"],
    ["decide", "--review-file", "reviews", "--snapshot", "missing",
     "--obs-a", "run-a:1", "--obs-b", "run-b:2",
     "--reason", "BRIDGE_ARTIST_ALIAS", "--decision", "ACCEPT",
     "--actor", "reviewer", "--yes", "--preview"],
])
def test_invalid_cli_shapes_fail_before_reading_inputs(tmp_path, capsys, monkeypatch, args):
    def must_not_read(*_args, **_kwargs):
        pytest.fail("invalid CLI shape must be rejected before input reads")

    monkeypatch.setattr(review_log, "history", must_not_read)
    code = cli.main(args)
    captured = capsys.readouterr()

    assert code == review_log.EXIT_INVALID
    assert captured.out == ""
    assert captured.err


def test_missing_candidate_fails_closed_without_writing(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    code = cli.main(
        [
            "decide", "--review-file", str(review), "--snapshot", str(snapshot),
            "--obs-a", "run-a:1", "--obs-b", "missing:9",
            "--reason", "BRIDGE_ARTIST_ALIAS", "--decision", "ACCEPT",
            "--actor", "reviewer", "--yes",
        ],
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_INVALID
    assert captured.out == ""
    assert "candidate pair does not resolve" in captured.err
    assert not review.exists()


def test_revoke_without_ledger_fails_without_creating_it(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    code = cli.main(
        [
            "revoke", "--review-file", str(review), "--snapshot", str(snapshot),
            "--obs-a", "run-a:1", "--obs-b", "run-b:2",
            "--reason", "BRIDGE_ARTIST_ALIAS", "--decision-idx", "1",
            "--actor", "reviewer", "--yes",
        ],
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_INVALID
    assert captured.out == ""
    assert "no review decision exists to revoke" in captured.err
    assert not review.exists()


def test_interactive_confirmation_yes_commits(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    asked = []

    code = cli.main(
        [
            "decide", "--review-file", str(review), "--snapshot", str(snapshot),
            "--obs-a", "run-a:1", "--obs-b", "run-b:2",
            "--reason", "BRIDGE_ARTIST_ALIAS", "--decision", "REJECT",
            "--actor", "reviewer",
        ],
        input_fn=lambda: asked.append(True) or "yes",
        fsync_dir=_durable,
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_OK
    assert asked == [True]
    assert "Confirm this operation?" in captured.err
    assert "readback_status: REJECT" in captured.out


@pytest.mark.parametrize("answer", ["n", "no", ""])
def test_confirmation_rejection_does_not_write(tmp_path, capsys, answer):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    snapshot_before = _snapshot(snapshot)
    code = cli.main(
        [
            "decide", "--review-file", str(review), "--snapshot", str(snapshot),
            "--obs-a", "run-a:1", "--obs-b", "run-b:2",
            "--reason", "BRIDGE_ARTIST_ALIAS", "--decision", "ACCEPT",
            "--actor", "reviewer",
        ],
        input_fn=lambda: answer,
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_INVALID
    assert captured.out == ""
    assert "Cancelled; no write performed." in captured.err
    assert not review.exists()
    assert snapshot.read_bytes() == snapshot_before


def test_revoke_invalid_target_is_rejected_without_changing_ledger(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    sha = review_log.snapshot_sha256(snapshot.read_bytes())
    review_log.decide(review, snapshot, "run-a:1", "run-b:2",
                      "BRIDGE_ARTIST_ALIAS", "ACCEPT", "reviewer",
                      expected_snapshot_sha256=sha, fsync_dir=_durable)
    before = review.read_bytes()

    code = cli.main(
        [
            "revoke", "--review-file", str(review), "--snapshot", str(snapshot),
            "--obs-a", "run-a:1", "--obs-b", "run-b:2",
            "--reason", "BRIDGE_ARTIST_ALIAS", "--decision-idx", "99",
            "--actor", "reviewer", "--yes",
        ],
        fsync_dir=_durable,
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_INVALID
    assert captured.out == ""
    assert "revocation target" in captured.err
    assert review.read_bytes() == before


def test_corrupt_ledger_fails_closed_before_commit(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    review.write_bytes(b"not-json\n")
    before = review.read_bytes()

    code = cli.main(
        [
            "decide", "--review-file", str(review), "--snapshot", str(snapshot),
            "--obs-a", "run-a:1", "--obs-b", "run-b:2",
            "--reason", "BRIDGE_ARTIST_ALIAS", "--decision", "ACCEPT",
            "--actor", "reviewer", "--yes",
        ],
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_CORRUPT
    assert captured.out == ""
    assert "error [4]" in captured.err
    assert review.read_bytes() == before


def test_lock_conflict_is_reported_without_touching_lock(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    lock = tmp_path / ".reviews.ndjson.lock"
    _snapshot(snapshot)
    lock.write_text("another writer owns this lock", encoding="utf-8")
    before = lock.read_bytes()

    code = cli.main(
        [
            "decide", "--review-file", str(review), "--snapshot", str(snapshot),
            "--obs-a", "run-a:1", "--obs-b", "run-b:2",
            "--reason", "BRIDGE_ARTIST_ALIAS", "--decision", "ACCEPT",
            "--actor", "reviewer", "--yes",
        ],
        fsync_dir=_durable,
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_LOCKED
    assert captured.out == ""
    assert "error [3]" in captured.err
    assert lock.read_bytes() == before
    assert not review.exists()


def test_decide_subprocess_uses_cli_and_honors_yes(tmp_path):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    script = _ROOT / "scripts" / "record_decision.py"
    bootstrap = (
        "import runpy, sys; "
        f"sys.path.insert(0, {str(_ROOT)!r}); "
        "from chordins_core.pipeline import review_log; "
        "original = review_log.decide; "
        "review_log.decide = lambda *a, **k: original(*a, **{**k, 'fsync_dir': lambda _: None}); "
        f"sys.argv = [{str(script)!r}, 'decide', '--review-file', {str(review)!r}, "
        f"'--snapshot', {str(snapshot)!r}, '--obs-a', 'run-a:1', '--obs-b', 'run-b:2', "
        "'--reason', 'BRIDGE_ARTIST_ALIAS', '--decision', 'ACCEPT', '--actor', 'reviewer', '--yes']; "
        f"runpy.run_path({str(script)!r}, run_name='__main__')"
    )
    result = subprocess.run([sys.executable, "-c", bootstrap], capture_output=True,
                            text=True, check=False)

    assert result.returncode == review_log.EXIT_OK
    assert result.stderr == ""
    assert "write_record: DECIDE" in result.stdout
    assert "readback_status: ACCEPT" in result.stdout
    assert review.exists()


def test_real_khatia_fixture_decision_preserves_frozen_candidate(tmp_path, capsys):
    from chordins_core.models.event import Event
    from chordins_core.pipeline import audit_log, bridge_candidate, candidate_export
    from chordins_core.sources import wu_promotion, xinghai

    fixtures = _ROOT / "chordins_core" / "fixtures"
    wu_html = (fixtures / "wu_promotion" / "news_1437.html").read_text(encoding="utf-8")
    wu_home = (fixtures / "wu_promotion" / "tour_slider.html").read_text(encoding="utf-8")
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
    before = snapshot.read_bytes()
    exported = json.loads(before)
    bridge = next(row for row in exported["candidates"]
                  if row["reason"] == "BRIDGE_ARTIST_ALIAS")
    review = tmp_path / "reviews.ndjson"
    sha = review_log.snapshot_sha256(before)

    code = cli.main(
        [
            "decide", "--review-file", str(review), "--snapshot", str(snapshot),
            "--obs-a", bridge["obs_a"], "--obs-b", bridge["obs_b"],
            "--reason", bridge["reason"], "--decision", "ACCEPT",
            "--actor", "fixture-reviewer", "--yes",
        ],
        fsync_dir=_durable,
    )
    captured = capsys.readouterr()

    assert code == review_log.EXIT_OK
    assert captured.err == ""
    assert "readback_status: ACCEPT" in captured.out
    assert snapshot.read_bytes() == before
    assert bridge["merged"] is False and bridge["confirmed"] is False
    record = review_log.read_ledger(review)[0]
    assert record["snapshot_sha256"] == sha
    assert record["candidate"] == {
        "obs_a": bridge["obs_a"], "obs_b": bridge["obs_b"],
        "reason": "BRIDGE_ARTIST_ALIAS",
    }
