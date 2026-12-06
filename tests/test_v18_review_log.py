import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts import review_candidates as cli
from chordins_core.pipeline import review_log as ledger


def _snapshot(path: Path, *, reverse=False) -> str:
    a, b = ("runA:1", "runB:2")
    if reverse:
        a, b = b, a
    doc = {"schema": "candidate-export", "version": 1, "candidates": [
        {"obs_a": a, "obs_b": b, "reason": "BRIDGE_ARTIST_ALIAS",
         "merged": False, "confirmed": False, "matched": False,
         "id": "", "of_id": None, "bridge_evidence": {"bilingual": True}}
    ]}
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return ledger.snapshot_sha256(path.read_bytes())


def _durable(_directory):
    return None


def _decide(p, s, value="ACCEPT", **kw):
    kw.setdefault("fsync_dir", _durable)
    return ledger.decide(p, s, "runB:2", "runA:1", "BRIDGE_ARTIST_ALIAS",
                         value, "reviewer",
                         expected_snapshot_sha256=ledger.snapshot_sha256(s.read_bytes()), **kw)


def test_first_history_is_unseen_and_does_not_create_file(tmp_path):
    review, snapshot = tmp_path / "reviews.ndjson", tmp_path / "export.json"
    _snapshot(snapshot)
    result = ledger.history(review)
    assert result["candidates"] == [] and result["record_count"] == 0
    assert not review.exists()


def test_first_decision_creates_ledger_idx_one_and_canonical_order(tmp_path):
    review, snapshot = tmp_path / "reviews.ndjson", tmp_path / "export.json"
    _snapshot(snapshot)
    row = _decide(review, snapshot)
    assert row["decision_idx"] == 1
    assert row["candidate"]["obs_a"] == "runA:1"
    assert len(ledger.read_ledger(review)) == 1


def test_unverifiable_snapshot_history_discloses_filter_failure_and_keeps_history(tmp_path):
    review, snapshot = tmp_path / "reviews.ndjson", tmp_path / "export.json"
    _snapshot(snapshot)
    _decide(review, snapshot)
    snapshot.unlink()

    result = ledger.history(review, snapshot=snapshot, obs_a="runA:1", obs_b="runB:2",
                            reason="BRIDGE_ARTIST_ALIAS")

    assert result["snapshot_status"] == "snapshot_unverifiable"
    assert result["candidate_filter_requested"] is True
    assert result["candidate_filter_applied"] is False
    assert result["record_count"] == 1
    assert "status" not in result


def test_revoke_missing_ledger_refuses_without_creating_it(tmp_path):
    review, snapshot = tmp_path / "reviews.ndjson", tmp_path / "export.json"
    _snapshot(snapshot)
    with pytest.raises(ledger.ReviewError) as err:
        ledger.revoke(review, snapshot, "runA:1", "runB:2", "BRIDGE_ARTIST_ALIAS", 1,
                      "reviewer", expected_snapshot_sha256=ledger.snapshot_sha256(snapshot.read_bytes()),
                      fsync_dir=_durable)
    assert err.value.code == 2 and not review.exists()
    assert not ledger._lock_path(review).exists()


def test_decide_revoke_state_machine_and_no_index_reuse(tmp_path):
    review, snapshot = tmp_path / "reviews.ndjson", tmp_path / "export.json"
    _snapshot(snapshot)
    first = _decide(review, snapshot, "ACCEPT")
    second = _decide(review, snapshot, "REJECT")
    assert (first["decision_idx"], second["decision_idx"]) == (1, 2)
    ledger.revoke(review, snapshot, "runB:2", "runA:1", "BRIDGE_ARTIST_ALIAS", 1,
                  "reviewer", expected_snapshot_sha256=ledger.snapshot_sha256(snapshot.read_bytes()),
                  fsync_dir=_durable)
    third = _decide(review, snapshot, "DEFER")
    assert third["decision_idx"] == 3
    result = ledger.history(review, snapshot=snapshot, obs_a="runB:2", obs_b="runA:1",
                            reason="BRIDGE_ARTIST_ALIAS")
    assert result["candidates"][0]["status"] == "DEFER"
    assert result["candidates"][0]["record_count"] == 4


def test_revoke_invalid_or_duplicate_target_rejected_without_change(tmp_path):
    review, snapshot = tmp_path / "reviews.ndjson", tmp_path / "export.json"
    _snapshot(snapshot)
    _decide(review, snapshot)
    ledger.revoke(review, snapshot, "runA:1", "runB:2", "BRIDGE_ARTIST_ALIAS",
                  1, "reviewer", expected_snapshot_sha256=ledger.snapshot_sha256(snapshot.read_bytes()),
                  fsync_dir=_durable)
    before = review.read_bytes()
    for idx in (9, 1):
        with pytest.raises(ledger.ReviewError):
            ledger.revoke(review, snapshot, "runA:1", "runB:2", "BRIDGE_ARTIST_ALIAS",
                          idx, "reviewer", expected_snapshot_sha256=ledger.snapshot_sha256(snapshot.read_bytes()),
                          fsync_dir=_durable)
    assert review.read_bytes() == before


def test_snapshot_hash_and_candidate_validation(tmp_path):
    review, snapshot = tmp_path / "reviews.ndjson", tmp_path / "export.json"
    _snapshot(snapshot)
    with pytest.raises(ledger.ReviewError):
        ledger._snapshot_candidates(snapshot, "0" * 64)
    with pytest.raises(ledger.ReviewError):
        ledger.decide(review, snapshot, "runA:1", "runB:2", "BRIDGE_ARTIST_ALIAS",
                      "ACCEPT", "reviewer", expected_snapshot_sha256="0" * 64,
                      fsync_dir=_durable)
    assert not review.exists()
    with pytest.raises(ledger.ReviewError):
        ledger.decide(review, snapshot, "missing:1", "missing:2", "BRIDGE_ARTIST_ALIAS",
                      "ACCEPT", "reviewer",
                      expected_snapshot_sha256=ledger.snapshot_sha256(snapshot.read_bytes()),
                      fsync_dir=_durable)
    assert not review.exists()


def test_wrong_expected_hash_revoke_keeps_existing_history_unchanged(tmp_path):
    review, snapshot = tmp_path / "reviews.ndjson", tmp_path / "export.json"
    _snapshot(snapshot)
    _decide(review, snapshot)
    before = review.read_bytes()

    with pytest.raises(ledger.ReviewError) as err:
        ledger.revoke(review, snapshot, "runA:1", "runB:2", "BRIDGE_ARTIST_ALIAS", 1,
                      "reviewer", expected_snapshot_sha256="0" * 64,
                      fsync_dir=_durable)

    assert err.value.code == ledger.EXIT_INVALID
    assert review.read_bytes() == before
    assert not ledger._lock_path(review).exists()


def test_corrupt_and_truncated_ledger_fails_closed(tmp_path):
    p = tmp_path / "reviews.ndjson"
    p.write_bytes(b'{"broken":\n')
    before = p.read_bytes()
    with pytest.raises(ledger.CorruptLedger):
        ledger.read_ledger(p)
    assert p.read_bytes() == before


@pytest.mark.parametrize("field,value", [
    ("action", []),
    ("candidate.reason", {}),
    ("decision", []),
])
def test_malformed_json_field_types_are_corruption_not_runtime_errors(field, value):
    row = {
        "schema": ledger.SCHEMA, "version": 1, "snapshot_sha256": "a" * 64,
        "candidate": {"obs_a": "runA:1", "obs_b": "runB:2", "reason": "EXACT_MATCH"},
        "action": "DECIDE", "decision": "ACCEPT", "decision_idx": 1,
        "revokes_decision_idx": None, "actor": "reviewer", "at": "2026-10-21T09:00:00Z",
    }
    if field.startswith("candidate."):
        row["candidate"][field.split(".", 1)[1]] = value
    else:
        row[field] = value
    with pytest.raises(ledger.CorruptLedger):
        ledger.validate_records([row])


def test_lock_conflict_and_token_safe_release(tmp_path):
    p = tmp_path / "reviews.ndjson"
    lock = ledger._lock_path(p)
    lock.write_text('{"token":"other"}', encoding="utf-8")
    with pytest.raises(ledger.LockUnavailable):
        with ledger._exclusive_lock(p, "alice"):
            pass
    assert json.loads(lock.read_text(encoding="utf-8"))["token"] == "other"


def test_lock_holder_does_not_remove_lock_after_ownership_changes(tmp_path):
    review = tmp_path / "reviews.ndjson"
    lock = ledger._lock_path(review)
    with ledger._exclusive_lock(review, "alice"):
        changed = {"pid": os.getpid(), "token": "replacement-token", "actor": "other"}
        lock.write_text(json.dumps(changed), encoding="utf-8")
    assert json.loads(lock.read_text(encoding="utf-8"))["token"] == "replacement-token"


def test_replace_failure_codes_and_first_create_state(tmp_path):
    review, snapshot = tmp_path / "reviews.ndjson", tmp_path / "export.json"
    _snapshot(snapshot)
    def definitely_not_replaced(src, dst):
        raise OSError("injected before replace")
    with pytest.raises(ledger.ReviewError) as err:
        _decide(review, snapshot, replace=definitely_not_replaced)
    assert err.value.code == 6
    assert not review.exists()
    assert not list(tmp_path.glob(".reviews.ndjson.*.tmp"))


def test_replace_unknown_and_directory_fsync_failure(tmp_path):
    review, snapshot = tmp_path / "reviews.ndjson", tmp_path / "export.json"
    _snapshot(snapshot)
    def replace_then_raise(src, dst):
        os.replace(src, dst)
        raise OSError("injected after replace")
    with pytest.raises(ledger.ReplaceOutcomeUnknown):
        _decide(review, snapshot, replace=replace_then_raise)
    assert len(ledger.read_ledger(review)) == 1
    review.unlink()
    def fail_fsync(_):
        raise OSError("directory fsync unavailable")
    with pytest.raises(ledger.ReplacedNotDurable):
        _decide(review, snapshot, fsync_dir=fail_fsync)
    assert len(ledger.read_ledger(review)) == 1


def test_cli_history_missing_file(tmp_path):
    script = Path(__file__).resolve().parents[1] / "scripts" / "review_candidates.py"
    p = tmp_path / "missing.ndjson"
    result = subprocess.run([sys.executable, str(script), "history", "--review-file", str(p)],
                            capture_output=True, text=True)
    assert result.returncode == 0
    assert '"status": "UNSEEN"' in result.stdout
    assert '"candidates": []' in result.stdout
    assert not p.exists()


@pytest.mark.parametrize(("error_type", "expected_code", "label"), [
    (ledger.ReplacedNotDurable, 5, "5A"),
    (ledger.ReplaceOutcomeUnknown, 7, "5B"),
])
def test_cli_maps_symbolic_replace_outcomes_to_distinct_process_codes(
        monkeypatch, capsys, error_type, expected_code, label):
    def fail(*args, **kwargs):
        raise error_type("injected")

    monkeypatch.setattr(ledger, "decide", fail)

    code = cli.main([
        "decide", "--review-file", "reviews.ndjson", "--snapshot", "snapshot.json",
        "--snapshot-sha256", "a" * 64,
        "--obs-a", "runA:1", "--obs-b", "runB:2", "--reason", "EXACT_MATCH",
        "--decision", "ACCEPT", "--actor", "reviewer",
    ])
    captured = capsys.readouterr()
    assert code == expected_code
    assert f"error [{label}]" in captured.err
