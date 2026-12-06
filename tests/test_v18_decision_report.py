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
from scripts import decision_report, view_review_history


def _snapshot(path: Path) -> str:
    doc = {
        "schema": "candidate-export",
        "version": 1,
        "observations": [
            {"obs_id": "runA:1", "source": "wu", "event": {
                "event_name": "Pianist Example", "city": "Guangzhou",
                "event_date": "2026-11-12", "start_time": "20:00",
                "venue": "Xinghai Concert Hall"}},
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


def _decide(review: Path, snapshot: Path, decision: str = "ACCEPT") -> None:
    sha = review_log.snapshot_sha256(snapshot.read_bytes())
    review_log.decide(
        review, snapshot, "runA:1", "runB:2", "BRIDGE_ARTIST_ALIAS",
        decision, "reviewer-a", expected_snapshot_sha256=sha,
        fsync_dir=lambda _directory: None,
    )


def _revoke(review: Path, snapshot: Path, idx: int = 1) -> None:
    sha = review_log.snapshot_sha256(snapshot.read_bytes())
    review_log.revoke(
        review, snapshot, "runA:1", "runB:2", "BRIDGE_ARTIST_ALIAS", idx,
        "reviewer-b", expected_snapshot_sha256=sha,
        fsync_dir=lambda _directory: None,
    )


def _write_run(tmp_path: Path, source: str, event: Event, index: int) -> Path:
    _run_id, run = audit_log.start(
        source, "2026-10-16T10:00:00+08:00", "test@v1.8-s4", tmp_path)
    run.append_event(event, f"2026-10-16T10:01:0{index}+08:00")
    run.finish("ok_with_output", 1, 0, "2026-10-16T10:02:00+08:00")
    return run.path


def _run(args: list[str], capsys) -> tuple[int, str, str]:
    code = decision_report.main(args)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_snapshot_report_shows_each_candidate_key_status_and_is_read_only(tmp_path, capsys):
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
    assert "report_scope: snapshot" in out
    assert "candidate_count: 2" in out
    # Candidate 1: decided (ACCEPT).
    assert "candidate: runA:1 <-> runB:2 | BRIDGE_ARTIST_ALIAS" in out
    assert "status: ACCEPT" in out
    assert "record_count: 1" in out
    assert "DECIDE #1 ACCEPT" in out
    # Candidate 2: unchecked -> UNSEEN / 0.
    assert "candidate: runA:1 <-> runC:3 | PROBABLE_DUPLICATE" in out
    assert "status: UNSEEN" in out
    assert "record_count: 0" in out
    assert "decision_history: none" in out
    # No event details are rendered (no source= / event_name=).
    assert "source=" not in out
    assert "event_name=" not in out
    assert "Xinghai Concert Hall" not in out
    # Read-only invariant.
    assert (snapshot.read_bytes(), review.read_bytes(), set(tmp_path.iterdir())) == before


def test_single_candidate_filter_applies_and_read_only(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    _decide(review, snapshot)
    before = (snapshot.read_bytes(), review.read_bytes(), set(tmp_path.iterdir()))

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", "runA:1", "--obs-b", "runB:2",
    ], capsys)

    assert code == review_log.EXIT_OK and not err
    assert "report_scope: single-candidate" in out
    assert "candidate_filter_applied: true" in out
    assert "candidate_count: 1" in out
    assert "status: ACCEPT" in out
    assert (snapshot.read_bytes(), review.read_bytes(), set(tmp_path.iterdir())) == before


def test_decide_then_revoke_shows_unseen_with_history(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    _decide(review, snapshot)
    _revoke(review, snapshot, 1)

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", "runA:1", "--obs-b", "runB:2",
    ], capsys)

    assert code == review_log.EXIT_OK and not err
    assert "status: UNSEEN" in out
    assert "record_count: 2" in out
    assert "DECIDE #1 ACCEPT" in out
    assert "REVOKE -> #1" in out


def test_unseen_zero_distinct_from_unseen_with_history(tmp_path, capsys):
    """The two UNSEEN cases must be distinguishable by record_count."""
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)

    # single-candidate, never decided -> UNSEEN / 0.
    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", "runA:1", "--obs-b", "runB:2",
    ], capsys)
    assert code == review_log.EXIT_OK and not err
    assert "candidate_filter_applied: true" in out
    assert "status: UNSEEN" in out
    assert "record_count: 0" in out
    assert "decision_history: none" in out
    assert not review.exists()  # absent ledger is not created by the report


def test_unverifiable_snapshot_withholds_report(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    _decide(review, snapshot)
    snapshot.unlink()

    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", "runA:1", "--obs-b", "runB:2",
    ], capsys)

    assert code == review_log.EXIT_OK and not err
    assert "snapshot_status: snapshot_unverifiable" in out
    assert "candidate_filter_applied: false" in out
    assert "DECIDE" not in out and "reviewer-a" not in out
    assert "决定报告抑制" in out


def test_missing_candidate_is_error_not_unseen(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    _snapshot(snapshot)
    code, out, err = _run([
        "--review-file", str(tmp_path / "reviews.ndjson"),
        "--snapshot", str(snapshot),
        "--obs-a", "missing:1", "--obs-b", "missing:2",
    ], capsys)
    assert code == review_log.EXIT_INVALID
    assert not out and "does not resolve to exactly one candidate" in err
    assert "UNSEEN" not in err


def test_corrupt_ledger_fails_closed_without_partial_report(tmp_path, capsys):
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


@pytest.mark.parametrize("args", [
    ["--obs-a", "runA:1"],                      # obs without its pair
    ["--reason", "BRIDGE_ARTIST_ALIAS"],        # reason without obs
    ["--snapshot-sha256", "0" * 64],            # not an S4 parameter
    ["--output", "report.txt"],                 # not an S4 parameter
])
def test_invalid_arguments_exit_two_before_reading_inputs(tmp_path, capsys, monkeypatch, args):
    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("history must not be called for invalid arguments")

    monkeypatch.setattr(decision_report.review_log, "history", fail_if_called)
    code, out, err = _run([
        "--review-file", str(tmp_path / "not-created.ndjson"),
        "--snapshot", str(tmp_path / "not-created.json"), *args,
    ], capsys)
    assert code == review_log.EXIT_INVALID
    assert not out and err
    assert not (tmp_path / "not-created.ndjson").exists()


def test_snapshot_change_during_assembly_withholds_report(tmp_path, capsys, monkeypatch):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    original_history = decision_report.review_log.history
    changed = False

    def history_then_change(*hargs, **hkwargs):
        nonlocal changed
        result = original_history(*hargs, **hkwargs)
        if not changed:
            changed = True
            snapshot.write_bytes(snapshot.read_bytes() + b" ")
        return result

    monkeypatch.setattr(decision_report.review_log, "history", history_then_change)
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
    assert code == review_log.EXIT_OK and not err
    assert "status: UNSEEN" in out and "record_count: 0" in out
    assert not review.exists()
    assert not list(tmp_path.glob("*.lock"))
    assert not list(tmp_path.glob("*.tmp"))


def test_generated_timestamp_is_variable_but_labelled(tmp_path, capsys, monkeypatch):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    values = iter(["2026-10-24T10:00:00Z", "2026-10-24T10:00:01Z"])
    monkeypatch.setattr(decision_report, "_generated_at", lambda: next(values))
    args = ["--review-file", str(review), "--snapshot", str(snapshot)]

    first_code, first, first_err = _run(args, capsys)
    second_code, second, second_err = _run(args, capsys)
    assert first_code == second_code == 0 and not first_err and not second_err
    assert "[generated: 2026-10-24T10:00:00Z]" in first
    assert "[generated: 2026-10-24T10:00:01Z]" in second
    assert first.split("[generated:")[0] == second.split("[generated:")[0]


def test_real_khatia_fixture_decision_report(tmp_path, capsys):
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

    sha = review_log.snapshot_sha256(snapshot.read_bytes())

    # Before any decision: UNSEEN / 0, absent ledger not created.
    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", bridge["obs_a"], "--obs-b", bridge["obs_b"],
    ], capsys)
    assert code == 0 and not err
    assert "report_scope: single-candidate" in out
    assert f"candidate: {bridge['obs_a']} <-> {bridge['obs_b']} | BRIDGE_ARTIST_ALIAS" in out
    assert "status: UNSEEN" in out and "record_count: 0" in out
    assert not review.exists()

    # After DECIDE ACCEPT: ACCEPT / 1 with chain.
    review_log.decide(
        review, snapshot, bridge["obs_a"], bridge["obs_b"], bridge["reason"],
        "ACCEPT", "fixture-reviewer", expected_snapshot_sha256=sha,
        fsync_dir=lambda _directory: None,
    )
    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", bridge["obs_a"], "--obs-b", bridge["obs_b"],
    ], capsys)
    expected = review_log.history(review, snapshot=snapshot,
                                  obs_a=bridge["obs_a"], obs_b=bridge["obs_b"],
                                  reason=bridge["reason"])
    expected_item = next(item for item in expected["candidates"]
                         if tuple(item["candidate_key"]) ==
                         (sha, bridge["obs_a"], bridge["obs_b"], bridge["reason"]))
    assert code == 0 and not err
    assert f"status: {expected_item['status']}" in out
    assert f"record_count: {expected_item['record_count']}" in out
    assert "DECIDE #1 ACCEPT" in out


def test_cli_subprocess_is_read_only(tmp_path):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    _decide(review, snapshot)
    before = (snapshot.read_bytes(), review.read_bytes(), set(tmp_path.iterdir()))
    script = _ROOT / "scripts" / "decision_report.py"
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


def test_reason_mismatch_raises(tmp_path, capsys):
    snapshot = tmp_path / "export.json"
    _snapshot(snapshot)
    code, out, err = _run([
        "--review-file", str(tmp_path / "reviews.ndjson"),
        "--snapshot", str(snapshot),
        "--obs-a", "runA:1", "--obs-b", "runB:2", "--reason", "EXACT_MATCH",
    ], capsys)
    assert code == review_log.EXIT_INVALID
    assert not out and "does not resolve to exactly one candidate" in err


# --- V1.8-B1 S4 补测：T1 最终渲染前第三阶段 SHA 复核 --------------------
# 目标分支：decision_report.main() L223-226（final_sha != doc_sha -> 抑制报告，退出 2）。
# 命中证据：对快照路径的 read_bytes 计数——前 3 次读取（history 内部一次、_read_snapshot
# 一次、doc_sha 一次）全部返回原始字节，仅第 4 次读取（final_sha）返回改写字节。
# 因此第一阶段（history verified）与第二阶段（doc_sha == first_sha）必然通过，
# 唯一可能触发的失败分支就是第三阶段终读护栏；错误信息为第三阶段独有
# "snapshot changed while the report was being assembled"。
def test_final_render_recheck_rejects_modified_snapshot(tmp_path, capsys, monkeypatch):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    _decide(review, snapshot)
    before_review = review.read_bytes()

    original_read_bytes = Path.read_bytes
    snapshot_str = str(snapshot)
    reads = {"n": 0}

    def patched_read_bytes(self, *args, **kwargs):
        data = original_read_bytes(self, *args, **kwargs)
        if str(self) == snapshot_str:
            reads["n"] += 1
            if reads["n"] > 3:
                # Only the final (phase-3) read observes changed bytes; the first
                # three reads (phase-1 history + phase-2 doc_sha) stay original, so
                # phase 2 cannot be the failing branch.
                return data + b" "
        return data

    monkeypatch.setattr(Path, "read_bytes", patched_read_bytes)
    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
    ], capsys)

    assert reads["n"] == 4  # exactly the four snapshot reads described above
    assert code == review_log.EXIT_INVALID
    assert not out
    assert "snapshot changed while the report was being assembled" in err
    # Read-only invariant: the original ledger is byte-identical after the run.
    assert review.read_bytes() == before_review


# --- V1.8-B1 S4 补测：T2 单候选项二次检查 --------------------------------
# 目标分支：decision_report.main() L215-219（单候选项的第二次 history 返回
# candidate_filter_applied=False / sha 不符 / 未 verified -> 抑制报告，退出 2）。
# 命中证据：仅篡改第二次 history()（带 obs_a 的单候选项查询）的
# candidate_filter_applied 为 False；首次无候选过滤查询保持原样，故第一/二阶段与
# 第三阶段终读均不受影响。candidate_filter_applied 仅在单候选项路径被求值，
# 且错误信息 "candidate filter was not applied" 为该分支独有（与
# "snapshot changed while the report was being assembled" 可区分）。
def test_single_candidate_recheck_rejects_unapplied_filter(tmp_path, capsys, monkeypatch):
    snapshot = tmp_path / "export.json"
    review = tmp_path / "reviews.ndjson"
    _snapshot(snapshot)
    _decide(review, snapshot)
    before_review = review.read_bytes()

    original_history = decision_report.review_log.history

    def tampered_history(*args, **kwargs):
        result = original_history(*args, **kwargs)
        if kwargs.get("obs_a") is not None:
            # Simulate the candidate-filter state changing between the initial
            # snapshot query and the single-candidate re-query.
            result = dict(result)
            result["candidate_filter_applied"] = False
        return result

    monkeypatch.setattr(decision_report.review_log, "history", tampered_history)
    code, out, err = _run([
        "--review-file", str(review), "--snapshot", str(snapshot),
        "--obs-a", "runA:1", "--obs-b", "runB:2",
    ], capsys)

    assert code == review_log.EXIT_INVALID
    assert not out
    # T2-branch-only error signature.
    assert "candidate filter was not applied" in err
    assert "snapshot changed while the report was being assembled" not in err
    # Read-only invariant: ledger byte-identical after the run.
    assert review.read_bytes() == before_review
