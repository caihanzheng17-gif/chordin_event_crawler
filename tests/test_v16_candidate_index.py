"""V1.6-B4: read-only candidate index over audit NDJSON runs.

The slice under test is strictly read-only: it replays existing Event-snapshot
NDJSON runs through ``pipeline.audit_log.replay``, reuses the frozen dedup
verdict via ``pipeline.dedup_resolution.resolve``, and returns an in-memory,
deterministic *candidate* list. It never writes files, never mutates Events or
input logs, never confirms or merges, and never touches the network.
"""
import hashlib
from pathlib import Path

import pytest

from chordins_core.models.event import Event
from chordins_core.pipeline import audit_log
from chordins_core.pipeline.candidate_index import (
    index_runs,
    CandidatePair,
    EXACT_MATCH,
    PROBABLE_DUPLICATE,
)


# ---------------------------------------------------------------------------
# helpers --------------------------------------------------------------------
# ---------------------------------------------------------------------------

def _event(event_id="p-1", *, city="广州", event_date="2026-11-12",
           start_time="20:00", venue="星海音乐厅", event_name="卡蒂娅·布尼亚季什维莉钢琴独奏音乐会",
           source="xinghai", source_url="", performers=None, **overrides):
    values = dict(
        event_id=event_id, event_name=event_name, event_date=event_date,
        start_time=start_time, city=city, venue=venue, source=source,
        source_url=source_url, last_updated="2026-10-16T10:00:00+08:00",
    )
    if performers is not None:
        values["performers"] = performers
    values.update(overrides)
    return Event(**values)


def _begin(tmp_path, source="xinghai", app="test@v1.6-b4"):
    return audit_log.start(source, "2026-10-16T10:00:00+08:00", app, tmp_path)


def _read_bytes(path) -> bytes:
    return path.read_bytes()


def _sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_run(tmp_path, source, events, *, keys=None, name=None, meta=True):
    """Build one real NDJSON run in tmp_path and return its path."""
    run_id, run = _begin(tmp_path, source)
    for i, ev in enumerate(events):
        key = keys[i] if keys else None
        run.append_event(ev, f"2026-10-16T10:01:0{i}+08:00", source_key=key)
    if meta:
        run.finish("ok_with_output", len(events), 0, "2026-10-16T10:02:00+08:00")
    else:
        run.abort_close()
    return run.path


# ---------------------------------------------------------------------------
# 1. EXACT_MATCH (same F-id) is a candidate — never a merge/confirmation ------
# ---------------------------------------------------------------------------

def test_same_fid_two_independent_observations_is_exact_candidate(tmp_path):
    """Two independent observations (different sources) with an equal canonical
    F-id -> exactly one EXACT_MATCH candidate. It is a proposal, not a merge."""
    a = _event(event_id="x-1", source="xinghai")
    b = _event(event_id="w-1", source="wupromotion",
               source_url="https://wupromotion.com/en/news/1437")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])

    idx = index_runs(pa, pb)
    assert len(idx.observations) == 2
    assert len(idx.candidates) == 1
    cand = idx.candidates[0]
    assert cand.reason == EXACT_MATCH
    assert cand.matched is True
    # candidate semantics: NOT merged, NOT confirmed.
    assert cand.merged is False
    assert cand.confirmed is False
    # the two obs are distinct runs/observations.
    assert cand.obs_a != cand.obs_b


# ---------------------------------------------------------------------------
# 2. PROBABLE_DUPLICATE stays a candidate ------------------------------------
# ---------------------------------------------------------------------------

def test_frozen_probable_duplicate_is_only_a_candidate(tmp_path):
    """Frozen dedup returns a fuzzy probable-duplicate verdict for same-slot
    near-identical titles with differing F-ids -> a PROBABLE_DUPLICATE candidate,
    never upgraded to CONFIRMED / AUTO_MERGED / associated state."""
    a = _event(event_id="p-a", event_name="Khatia Buniatishvili Piano Recital")
    b = _event(event_id="p-b", event_name="Khatia Buniatishvili Piano Recital 2026")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "xinghai", [b])

    idx = index_runs(pa, pb)
    assert len(idx.candidates) == 1
    cand = idx.candidates[0]
    assert cand.reason == PROBABLE_DUPLICATE
    assert cand.matched is False
    # the two F-ids really differ (this is a fuzzy, not exact, match).
    assert cand.of_id is not None and cand.id != cand.of_id
    # strictly a proposal.
    assert cand.merged is False and cand.confirmed is False


# ---------------------------------------------------------------------------
# 3. unique / no-match records -> no candidate --------------------------------
# ---------------------------------------------------------------------------

def test_unique_records_produce_no_candidate(tmp_path):
    """Two observations that share no slot and do not fuzzy-match yield no pair."""
    a = _event(event_id="u-1", city="广州", event_date="2026-11-12",
               event_name="Khatia Recital")
    b = _event(event_id="u-2", city="深圳", event_date="2026-12-20",
               event_name="完全不同的一场演出 Beethoven Symphony No.9")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    idx = index_runs(pa, pb)
    assert idx.candidates == ()


def test_single_isolated_observation_produces_no_candidate(tmp_path):
    p = _write_run(tmp_path, "xinghai", [_event()])
    idx = index_runs(p)
    assert len(idx.observations) == 1
    assert idx.candidates == ()


# ---------------------------------------------------------------------------
# 4. no self-compare; input-order independence; no duplicate pairs ------------
# ---------------------------------------------------------------------------

def test_observation_never_compares_with_itself(tmp_path):
    """Two obs in the SAME run are distinct rows (distinct obs_id) and may pair;
    the single claim is still a candidate. Self-compare is structurally excluded
    because a pair needs two distinct obs_id values."""
    a = _event(event_id="s-1")
    b = _event(event_id="s-2", source="wupromotion",
               source_url="https://wupromotion.com/en/news/1437")
    same_fid = _event(event_id="s-3", source="wupromotion",
                      source_url="https://wupromotion.com/en/news/9999")
    p = _write_run(tmp_path, "xinghai", [a, a, b, same_fid])
    idx = index_runs(p)

    # three distinct obs rows but repeated payload (a twice) in the same run.
    assert len(idx.observations) == 4
    # every pair is between two distinct obs_ids.
    for cand in idx.candidates:
        assert cand.obs_a != cand.obs_b
    # each candidate pair appears exactly once (no (a,b) and (b,a) duplicates).
    seen = set()
    for cand in idx.candidates:
        pair = tuple(sorted([cand.obs_a, cand.obs_b]))
        assert pair not in seen
        seen.add(pair)


def test_input_order_does_not_change_normalized_result(tmp_path):
    """Same runs fed in different orders -> identical candidate set (order-
    independent normalization by obs_id)."""
    a = _event(event_id="f-a", source="xinghai")
    b = _event(event_id="f-b", source="wupromotion",
               source_url="https://wupromotion.com/en/news/1437")
    c = _event(event_id="f-c", city="深圳", event_date="2026-12-01",
               event_name="另一场演出完全不同")
    run_a = _write_run(tmp_path, "xinghai", [a])
    run_b = _write_run(tmp_path, "wupromotion", [b])
    run_c = _write_run(tmp_path, "wupromotion", [c])

    idx1 = index_runs(run_a, run_b, run_c)
    idx2 = index_runs(run_c, run_a, run_b)
    idx3 = index_runs(run_b, run_c, run_a)

    def _norm(idx):
        return tuple(
            (c.obs_a, c.obs_b, c.reason, c.id, c.of_id, c.matched)
            for c in idx.candidates
        )

    assert _norm(idx1) == _norm(idx2) == _norm(idx3)


def test_same_run_via_directory_and_path_is_indexed_once(tmp_path):
    a = _event(event_id="d-1", source="xinghai")
    pa = _write_run(tmp_path, "xinghai", [a])
    idx = index_runs(str(pa), directory=tmp_path)
    assert len(idx.observations) == 1          # indexed once despite two routes


# ---------------------------------------------------------------------------
# 5. P-id / missing source_key are NOT cross-run identity anchors -------------
# ---------------------------------------------------------------------------

def test_pid_equality_is_not_a_cross_run_identity_candidate(tmp_path):
    """Two observations that share only a source-local P-id (incomplete event
    folding in source+source_url) must produce NO identity candidate: P-id is
    not a stable cross-run anchor."""
    a = _event(event_id="q-1", start_time=None,
               source="szdjy", source_url="https://szdjy.example/1")
    b = _event(event_id="q-2", start_time=None,
               source="szdjy", source_url="https://szdjy.example/1")
    pa = _write_run(tmp_path, "szdjy", [a])
    pb = _write_run(tmp_path, "szdjy", [b])
    idx = index_runs(pa, pb)
    # both are incomplete -> P-id; the shared P-id must not yield a candidate.
    assert idx.candidates == ()


def test_missing_source_key_is_not_a_matching_anchor(tmp_path):
    """Rows that never carry a source_key are matched (or not) purely by the
    frozen dedup on Event content — no source_key is fabricated or required."""
    a = _event(event_id="n-1", source="xinghai")
    b = _event(event_id="n-2", source="wupromotion",
               source_url="https://wupromotion.com/en/news/1437")
    pa = _write_run(tmp_path, "xinghai", [a])     # no key
    pb = _write_run(tmp_path, "wupromotion", [b])  # no key
    idx = index_runs(pa, pb)
    # They share the same F-id -> EXACT_MATCH candidate, decided by content.
    assert len(idx.candidates) == 1
    assert idx.candidates[0].reason == EXACT_MATCH


def test_equal_source_key_alone_never_forces_a_candidate(tmp_path):
    """Two observations that share a source_key but are genuinely different
    events (different city => different F-id, no fuzzy match) produce no
    candidate — source_key is never an identity anchor."""
    a = _event(event_id="k-1", city="广州", event_name="音乐会甲")
    b = _event(event_id="k-2", city="深圳", event_name="音乐会乙完全不一样的内容")
    pa = _write_run(tmp_path, "szbo", [a], keys=["24255:955245"])
    pb = _write_run(tmp_path, "szbo", [b], keys=["24255:955245"])
    idx = index_runs(pa, pb)
    assert idx.candidates == ()


# ---------------------------------------------------------------------------
# 6. replay contract: incomplete runs and corrupted rows ----------------------
# ---------------------------------------------------------------------------

def test_incomplete_run_is_reported_incomplete_not_cancelled(tmp_path):
    """A run with a header but no final run_meta is 'incomplete' in the index.
    It must NOT be interpreted as the event being cancelled or absent."""
    a = _event(event_id="e-1", source="xinghai")
    p = _write_run(tmp_path, "xinghai", [a], meta=False)   # no run_meta
    idx = index_runs(p)
    assert len(idx.runs) == 1
    run = idx.runs[0]
    assert run.status == "incomplete"
    assert run.has_meta is False
    # the replayable event row IS still indexed (its observation exists).
    assert len(idx.observations) == 1
    # no lifecycle was applied: the event is not turned into a cancel/absence.
    event = idx.observations[0].event
    assert event["event_status"] in ("NORMAL", None)


def test_corrupted_rows_are_counted_and_replayable_rows_kept(tmp_path):
    """Corrupted/short rows are counted on the run and do NOT erase the healthy
    observations that DID replay."""
    a = _event(event_id="c-1", source="xinghai")
    b = _event(event_id="c-2", source="wupromotion",
               source_url="https://wupromotion.com/en/news/1437")  # same F-id as a
    p1 = _write_run(tmp_path, "xinghai", [a])
    p2 = _write_run(tmp_path, "wupromotion", [b])

    # corrupt the second file mid-way: break one line, keep the other.
    lines = p2.read_text(encoding="utf-8").splitlines()
    # inject a malformed line before the event line.
    p2.write_text("\n".join([lines[0], "{not json", lines[1], lines[2]]) + "\n",
                  encoding="utf-8")

    idx = index_runs(p1, p2)
    run2 = next(r for r in idx.runs if str(Path(p2).resolve())
                == str(Path(r.path).resolve()))
    assert run2.corrupted_lines >= 1
    # the healthy event in p2 still replayed and still produced the candidate.
    assert any(o.run_id == run2.run_id for o in idx.observations)
    assert any(c.reason == EXACT_MATCH for c in idx.candidates)


# ---------------------------------------------------------------------------
# 7. input logs are read-only ------------------------------------------------
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("meta", [True, False])
def test_input_logs_are_byte_identical_after_indexing(tmp_path, meta):
    """Building the index must leave every input NDJSON byte-for-byte intact."""
    a = _event(event_id="r-1", source="xinghai")
    b = _event(event_id="r-2", source="wupromotion",
               source_url="https://wupromotion.com/en/news/1437")
    p1 = _write_run(tmp_path, "xinghai", [a], meta=meta)
    p2 = _write_run(tmp_path, "wupromotion", [b], meta=meta)
    before = {p: _sha256(p) for p in (p1, p2)}
    index_runs(p1, p2)
    for p, h in before.items():
        assert _sha256(p) == h, f"{p} was modified by read-only indexing"


def test_directory_scanning_does_not_write_new_files(tmp_path):
    """Passing a directory must only reap the files that already exist — it must
    not create anything."""
    _write_run(tmp_path, "xinghai", [_event()])
    before = {p.name: _sha256(p) for p in tmp_path.glob("*.ndjson")}
    index_runs(directory=tmp_path)
    after = {p.name: _sha256(p) for p in tmp_path.glob("*.ndjson")}
    assert set(before) == set(after)
    assert before == after


# ---------------------------------------------------------------------------
# semantics helpers -----------------------------------------------------------
# ---------------------------------------------------------------------------

def test_candidate_exposes_explicit_non_merge_semantics():
    cand = CandidatePair("a", "b", EXACT_MATCH, "id", "id", True)
    assert cand.merged is False
    assert cand.confirmed is False
    assert cand.reason == EXACT_MATCH


def test_candidate_module_never_writes_or_touches_network(tmp_path):
    """Static guard: the module source contains no write/network primitives."""
    import inspect
    import chordins_core.pipeline.candidate_index as mod
    src = inspect.getsource(mod)
    for banned in ("open(", ".write_text", ".write_bytes", "requests.",
                   "urllib", "os.system", "subprocess"):
        assert banned not in src, f"module must be read-only, found {banned!r}"
