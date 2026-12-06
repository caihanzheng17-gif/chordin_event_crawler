"""M7 — Cross-Source Event Matching layer (read-only, conservative, PROVISIONAL).

Tests the independent side-branch ``pipeline.cross_source_matching`` and its
read-only sidecar builder ``scripts.build_cross_source_matches``.

This layer is deliberately isolated from the frozen recommendation / publish /
dedup pipeline. It:
  * never mutates an input Event (tests assert input dicts are untouched);
  * never merges, never changes event_id / F-id / P-id;
  * never computes recommendation eligibility;
  * never contacts the network.

Tests use synthetic fixtures only — no live collection, no real SHOAC↔SPO
matching is claimed or fabricated (SPO structured data is not yet landed).

Scope constraint: these tests only exercise the NEW independent layer. They do
not modify any Frozen Core file, `models/event.py`, `pipeline/dedup.py`,
identity, event_lifecycle, quality_flags, validate, adapters, publish, or
`current_run.json`.
"""
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent  # repo root (holds scripts/)
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from chordins_core.pipeline import cross_source_matching as csm  # noqa: E402
from scripts import build_cross_source_matches as bld  # noqa: E402

SAME_EVENT = csm.SAME_EVENT
POSSIBLE_MATCH = csm.POSSIBLE_MATCH
NOT_MATCHED = csm.NOT_MATCHED


# ---------------------------------------------------------------------------
# Helpers: build synthetic Event / NDJSON run fixtures ------------------------
# ---------------------------------------------------------------------------

def _event(**kw) -> dict:
    """A complete synthetic Event dict (mirrors what an adapter would emit)."""
    base = {
        "event_id": "evt-1",
        "source": "SHOAC",
        "event_date": "2026-11-30",
        "start_time": "19:30",
        "venue": "上海东方艺术中心",
        "venue_hall": "音乐厅",
        "event_name": "柴可夫斯基之夜",
        "city": "上海",
        "performers": None,
        "program": None,
        "conductor": None,
    }
    base.update(kw)
    return base


def _write_run(tmp_path, events, source, run_id) -> str:
    """Write a minimal replayable NDJSON run and return its path (str)."""
    p = tmp_path / f"{source}-{run_id}.ndjson"
    with p.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "run_header", "run_id": run_id, "seq": 0},
                            ensure_ascii=False) + "\n")
        for i, ev in enumerate(events, start=1):
            fh.write(json.dumps({
                "type": "event",
                "run_id": run_id,
                "seq": i,
                "seq_num": i,
                "obs_id": f"{run_id}:{i}",
                "observed_at": ev.get("observed_at"),
                "source": ev.get("source", source),
                "source_url": ev.get("source_url"),
                "event_json": ev,
            }, ensure_ascii=False) + "\n")
        fh.write(json.dumps({"type": "run_meta", "run_id": run_id, "seq": 999},
                            ensure_ascii=False) + "\n")
    return str(p)


# ---------------------------------------------------------------------------
# match(): basic same-event ------------------------------------------------
# ---------------------------------------------------------------------------

def test_full_same_slot_and_name_is_same_event():
    a = _event(event_id="a1", event_name="柴可夫斯基之夜")
    b = _event(event_id="b1", event_name="柴可夫斯基之夜")
    r = csm.match(a, b)
    assert r.verdict == SAME_EVENT
    assert r.name_sim >= 0.8
    assert "event_date" in r.matched_fields
    assert "venue" in r.matched_fields
    assert "start_time" in r.matched_fields


def test_spo_joined_venue_and_hall_style_aligns_with_shoac():
    # SPO often emits venue "东方艺术中心·音乐厅" as ONE string with no venue_hall;
    # SHOAC emits venue "上海东方艺术中心" + venue_hall "音乐厅". The hall alias +
    # joined-suffix split must reconcile them so a genuinely identical concert is
    # SAME_EVENT, not blocked by a hall/venue spelling mismatch.
    a = _event(event_id="a1", venue="上海东方艺术中心", venue_hall="音乐厅",
               event_name="拉赫玛尼诺夫之夜")
    b = _event(event_id="b1", venue="东方艺术中心·音乐厅", venue_hall=None,
               event_name="拉赫玛尼诺夫之夜")
    r = csm.match(a, b)
    assert r.verdict == SAME_EVENT


# ---------------------------------------------------------------------------
# match(): hard blockers take precedence over name similarity ----------------
# ---------------------------------------------------------------------------

def test_different_date_is_not_matched_even_with_identical_name():
    a = _event(event_name="柴可夫斯基之夜")
    b = _event(event_name="柴可夫斯基之夜", event_date="2026-12-01")
    r = csm.match(a, b)
    assert r.verdict == NOT_MATCHED
    assert r.hard_conflict == "date"


def test_different_start_time_is_not_matched_even_with_identical_name():
    a = _event(event_name="柴可夫斯基之夜")
    b = _event(event_name="柴可夫斯基之夜", start_time="20:00")
    r = csm.match(a, b)
    assert r.verdict == NOT_MATCHED
    assert r.hard_conflict == "time"


def test_different_venue_is_not_matched_even_with_identical_name():
    a = _event(event_name="柴可夫斯基之夜")
    b = _event(event_name="柴可夫斯基之夜", venue="北京音乐厅", venue_hall=None)
    r = csm.match(a, b)
    assert r.verdict == NOT_MATCHED
    assert r.hard_conflict == "venue"


def test_different_hall_within_same_venue_is_not_matched():
    a = _event(event_name="柴可夫斯基之夜", venue_hall="歌剧厅")
    b = _event(event_name="柴可夫斯基之夜", venue_hall="音乐厅")
    r = csm.match(a, b)
    assert r.verdict == NOT_MATCHED
    assert r.hard_conflict == "hall"


def test_missing_date_is_never_matched():
    a = _event(event_date=None)
    b = _event(event_name="柴可夫斯基之夜")
    r = csm.match(a, b)
    assert r.verdict == NOT_MATCHED
    assert r.hard_conflict == "date_missing"


def test_missing_time_on_one_side_is_capped_at_possible():
    # M7 fix 1: a MISSING / non-concrete time on either side means the slot is
    # not fully confirmed (one date/venue/hall may hold several sessions), so the
    # verdict is capped at POSSIBLE_MATCH — never upgraded to SAME_EVENT, even
    # with identical date/venue/hall/name.
    a = _event(event_name="柴可夫斯基之夜", start_time="待公布")
    b = _event(event_name="柴可夫斯基之夜", start_time=None)
    r = csm.match(a, b)
    assert r.verdict == POSSIBLE_MATCH
    assert "time_not_confirmed_cap" in r.evidence


# ---------------------------------------------------------------------------
# match(): fuzzy zone / auxiliary corroboration -------------------------------
# ---------------------------------------------------------------------------

def test_same_slot_but_plain_different_name_is_conservative_possible():
    # "音乐会A" vs "音乐会B" share the slot and a 0.6<=sim<0.8 prefix overlap but
    # embed no shared known ensemble -> POSSIBLE_MATCH, never auto-SAME_EVENT.
    a = _event(event_name="音乐会A")
    b = _event(event_name="音乐会B")
    r = csm.match(a, b)
    assert r.verdict == POSSIBLE_MATCH


def test_auxiliary_conflict_downgrades_strong_name_to_possible():
    # Even a >=0.8 name match is downgraded when both sides carry a clearly
    # conflicting auxiliary (performers) field — precision over recall.
    a = _event(event_name="柴可夫斯基之夜", performers="上海爱乐乐团")
    b = _event(event_name="柴可夫斯基之夜", performers="完全不同的另一个乐团")
    r = csm.match(a, b)
    assert r.verdict == POSSIBLE_MATCH
    assert "aux_conflict_downgrade" in r.evidence


def test_missing_auxiliary_is_neutral_not_a_conflict():
    a = _event(event_name="柴可夫斯基之夜", performers=None)
    b = _event(event_name="柴可夫斯基之夜", performers="上海爱乐乐团")
    r = csm.match(a, b)
    assert r.verdict == SAME_EVENT


def test_fuzzy_zone_with_shared_embedded_ensemble_upgrades_to_same():
    # sim in [0.6, 0.8) AND both names embed the same known ensemble -> SAME_EVENT.
    a = _event(event_name="上海爱乐乐团柴可夫斯基音乐会")
    b = _event(event_name="向上海爱乐乐团致敬·柴可夫斯基之夜")
    r = csm.match(a, b)
    assert r.verdict == SAME_EVENT


# ---------------------------------------------------------------------------
# match(): pure / non-mutating / type contracts -------------------------------
# ---------------------------------------------------------------------------

def test_match_never_mutates_input_events():
    a = _event(event_id="a1", event_name="柴可夫斯基之夜")
    b = _event(event_id="b1", event_name="柴可夫斯基之夜")
    a_before = dict(a)
    b_before = dict(b)
    csm.match(a, b)
    assert a == a_before
    assert b == b_before


def test_verdicts_are_the_three_contract_values():
    assert set(csm.VERDICTS) == {SAME_EVENT, POSSIBLE_MATCH, NOT_MATCHED}
    assert csm.MATCHING_RULE_VERSION  # non-empty, PROVISIONAL marker


def test_rule_version_is_marked_provisional():
    # Thresholds are NOT validated product rules yet (task authorisation);
    # the version string must carry an explicit provisional marker.
    assert "provisional" in csm.MATCHING_RULE_VERSION.lower()


# ---------------------------------------------------------------------------
# build_cross_source_matches: sidecar semantics -------------------------------
# ---------------------------------------------------------------------------

def _compute(tmp_path):
    shoac = _write_run(
        tmp_path,
        [
            _event(event_id="a1", source="SHOAC", source_url="https://s/shoac-1",
                   event_name="柴可夫斯基之夜"),
            _event(event_id="a2", source="SHOAC", source_url="https://s/shoac-2",
                   event_name="拉赫玛尼诺夫之夜"),
        ],
        source="SHOAC", run_id="run-sh-oac",
    )
    spo = _write_run(
        tmp_path,
        [
            _event(event_id="b1", source="SPO", source_url="https://s/spo-1",
                   event_name="柴可夫斯基之夜"),
            _event(event_id="b2", source="SPO", source_url="https://s/spo-2",
                   event_name="另一个完全不同的音乐会标题XYZ"),
        ],
        source="SPO", run_id="run-spo",
    )
    return bld.compute([shoac, spo]), shoac, spo


def test_compute_emits_cross_source_matches_with_full_provenance(tmp_path):
    result, _, _ = _compute(tmp_path)
    assert result["ok"] is True
    sidecar = result["sidecar"]
    assert sidecar["schema"] == "cross_source_matches"
    assert sidecar["rule_version"] == csm.MATCHING_RULE_VERSION
    assert sidecar["event_count"] == 4
    # SHOAC a1 (~柴可夫斯基之夜) x SPO b1 (~柴可夫斯基之夜) must be SAME_EVENT.
    same = [m for m in sidecar["matches"] if m["match_status"] == SAME_EVENT]
    assert same, "expected at least one SAME_EVENT cross-source pair"
    rec = same[0]
    # Full two-sided provenance, nulls never fabricated.
    for side in ("left", "right"):
        assert rec[side]["run_id"]
        assert rec[side]["obs_id"]
        assert rec[side]["event_id"]
        assert rec[side]["source"]
        assert rec[side]["source_url"]
    assert rec["match_id"].startswith("cs:")


def test_compute_skips_same_source_pairs(tmp_path):
    # Two SHOAC events (same source) must NOT produce a cross-source SAME_EVENT.
    p = _write_run(
        tmp_path,
        [
            _event(event_id="a1", source="SHOAC", source_url="u/1",
                   event_name="柴可夫斯基之夜"),
            _event(event_id="a2", source="SHOAC", source_url="u/2",
                   event_name="柴可夫斯基之夜"),
        ],
        source="SHOAC", run_id="run-only-shoac",
    )
    result = bld.compute([p])
    assert result["ok"] is True
    assert result["sidecar"]["match_count"] == 0


def test_compute_no_input_returns_no_input_status():
    result = bld.compute([])
    assert result["ok"] is False
    assert result["status"] == "NO_INPUT"


def test_sidecar_preserves_each_side_event_id(tmp_path):
    result, _, _ = _compute(tmp_path)
    eids = set()
    for m in result["sidecar"]["matches"]:
        eids.add(m["left"]["event_id"])
        eids.add(m["right"]["event_id"])
    # Every referenced event_id is one of the four input ids — no fabrication.
    assert eids <= {"a1", "a2", "b1", "b2"}


# ---------------------------------------------------------------------------
# M7 code-audit fix 1: missing start_time caps at POSSIBLE_MATCH --------------
# ---------------------------------------------------------------------------

def test_missing_time_both_sides_is_capped_at_possible():
    # Both sides non-concrete time -> slot time not confirmed -> never SAME_EVENT.
    a = _event(event_name="柴可夫斯基之夜", start_time=None)
    b = _event(event_name="柴可夫斯基之夜", start_time="待公布")
    r = csm.match(a, b)
    assert r.verdict == POSSIBLE_MATCH
    assert "time_not_confirmed_cap" in r.evidence


def test_concrete_equal_time_still_allows_same_event():
    # Control: both concrete & equal -> SAME_EVENT still allowed.
    a = _event(event_name="柴可夫斯基之夜", start_time="19:30")
    b = _event(event_name="柴可夫斯基之夜", start_time="19:30")
    r = csm.match(a, b)
    assert r.verdict == SAME_EVENT


def test_fuzzy_shared_ensemble_is_capped_when_time_missing():
    # Even strong shared-ensemble corroboration cannot reach SAME_EVENT if the
    # time slot is not confirmed on both sides.
    a = _event(event_id="a1", start_time="19:30",
               event_name="上海爱乐乐团柴可夫斯基音乐会")
    b = _event(event_id="b1", start_time=None,
               event_name="向上海爱乐乐团致敬·柴可夫斯基之夜")
    r = csm.match(a, b)
    assert r.verdict == POSSIBLE_MATCH
    assert "time_not_confirmed_cap" in r.evidence


# ---------------------------------------------------------------------------
# M7 code-audit fix 2: cross-run fold picks the newest observation ------------
# ---------------------------------------------------------------------------

def test_fold_selects_newest_observation_and_provenance(tmp_path):
    # Same (source=SHOAC, event_id=evt-9) appears in two runs: an OLD observation
    # (stale source_url, old last_updated) and a NEW one (fixed source_url,
    # newer last_updated). The fold must keep the NEW one and the sidecar must
    # cite its run_id / obs_id / source_url.
    old = tmp_path / "old.ndjson"
    she = tmp_path / "spo.ndjson"
    with old.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "run_header", "run_id": "old-run", "seq": 0})
                 + "\n")
        fh.write(json.dumps({
            "type": "event", "run_id": "old-run", "seq": 1, "seq_num": 1,
            "obs_id": "old-run:1", "observed_at": "2026-11-24T10:00:00+08:00",
            "source": "SHOAC", "source_url": "OLD-URL",
            "event_json": _event(event_id="evt-9", source="SHOAC",
                                 source_url="OLD-URL",
                                 last_updated="2026-11-24T02:00:00+00:00"),
        }, ensure_ascii=False) + "\n")
        fh.write(json.dumps({"type": "run_meta", "run_id": "old-run", "seq": 999})
                 + "\n")
    nw = tmp_path / "new.ndjson"
    with nw.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "run_header", "run_id": "new-run", "seq": 0})
                 + "\n")
        fh.write(json.dumps({
            "type": "event", "run_id": "new-run", "seq": 1, "seq_num": 1,
            "obs_id": "new-run:1", "observed_at": "2026-11-26T10:00:00+08:00",
            "source": "SHOAC", "source_url": "NEW-URL",
            "event_json": _event(event_id="evt-9", source="SHOAC",
                                 source_url="NEW-URL",
                                 last_updated="2026-11-26T02:00:00+00:00"),
        }, ensure_ascii=False) + "\n")
        fh.write(json.dumps({"type": "run_meta", "run_id": "new-run", "seq": 999})
                 + "\n")
    # A SPO counterpart that shares the slot/name so a cross-source match is real.
    spo_ev = _event(event_id="spo-9", source="SPO", source_url="SPO-URL")
    spo = _write_run(tmp_path, [spo_ev], "SPO", "spo-run")

    result = bld.compute([str(old), str(nw), spo])
    assert result["ok"] is True
    assert result["sidecar"]["event_count"] == 2  # 1 SHOAC (folded) + 1 SPO
    same = [m for m in result["sidecar"]["matches"] if m["match_status"] == SAME_EVENT]
    assert same, "expected a SHOAC<->SPO SAME_EVENT"
    m = same[0]
    side = m["left"] if m["left"]["source"] == "SHOAC" else m["right"]
    # NEW observation (newer last_updated) must be the representative.
    assert side["run_id"] == "new-run"
    assert side["obs_id"] == "new-run:1"
    assert side["source_url"] == "NEW-URL"


def test_fold_falls_back_to_observed_at_when_no_last_updated(tmp_path):
    # No last_updated on either record -> observed_at (row-level) decides; the
    # newer observed_at wins even when its run uuid / obs_id would sort lower.
    old = tmp_path / "a.ndjson"
    nw = tmp_path / "z.ndjson"
    with old.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "run_header", "run_id": "a-low", "seq": 0}) + "\n")
        fh.write(json.dumps({
            "type": "event", "run_id": "a-low", "seq": 1, "seq_num": 1,
            "obs_id": "a-low:1", "observed_at": "2026-11-20T10:00:00+08:00",
            "source": "SHOAC", "source_url": "OLD-URL",
            "event_json": _event(event_id="evt-x", source="SHOAC",
                                 source_url="OLD-URL", last_updated=None),
        }, ensure_ascii=False) + "\n")
        fh.write(json.dumps({"type": "run_meta", "run_id": "a-low", "seq": 999}) + "\n")
    with nw.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "run_header", "run_id": "z-high", "seq": 0}) + "\n")
        fh.write(json.dumps({
            "type": "event", "run_id": "z-high", "seq": 1, "seq_num": 1,
            "obs_id": "z-high:1", "observed_at": "2026-11-26T10:00:00+08:00",
            "source": "SHOAC", "source_url": "NEW-URL",
            "event_json": _event(event_id="evt-x", source="SHOAC",
                                 source_url="NEW-URL", last_updated=None),
        }, ensure_ascii=False) + "\n")
        fh.write(json.dumps({"type": "run_meta", "run_id": "z-high", "seq": 999}) + "\n")
    spo_ev = _event(event_id="spo-x", source="SPO", source_url="SPO-URL")
    spo = _write_run(tmp_path, [spo_ev], "SPO", "spo-run")

    result = bld.compute([str(old), str(nw), spo])
    same = [m for m in result["sidecar"]["matches"] if m["match_status"] == SAME_EVENT]
    assert same
    m = same[0]
    side = m["left"] if m["left"]["source"] == "SHOAC" else m["right"]
    assert side["run_id"] == "z-high"        # newer observed_at, not lexical uuid
    assert side["source_url"] == "NEW-URL"


def test_fold_keeps_min_seq_within_same_run(tmp_path):
    # Same (source=SHOAC, event_id=z) appears twice in ONE run: seq=1 with an
    # EARLIER last_updated, seq=2 with a LATER last_updated. Within a run the
    # smallest seq must win unconditionally (later seq never overwrites the
    # earlier one), so the representative keeps seq=1's provenance.
    p = tmp_path / "one-run.ndjson"
    with p.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "run_header", "run_id": "m", "seq": 0}) + "\n")
        fh.write(json.dumps({
            "type": "event", "run_id": "m", "seq": 1, "seq_num": 1,
            "obs_id": "m:1", "observed_at": "2026-11-25T10:00:00+08:00",
            "source": "SHOAC", "source_url": "FIRST",
            "event_json": _event(event_id="z", source="SHOAC", source_url="FIRST",
                                 last_updated="2026-11-25T02:00:00+00:00"),
        }, ensure_ascii=False) + "\n")
        fh.write(json.dumps({
            "type": "event", "run_id": "m", "seq": 2, "seq_num": 2,
            "obs_id": "m:2", "observed_at": "2026-11-26T10:00:00+08:00",
            "source": "SHOAC", "source_url": "SECOND",
            "event_json": _event(event_id="z", source="SHOAC", source_url="SECOND",
                                 last_updated="2026-11-26T02:00:00+00:00"),
        }, ensure_ascii=False) + "\n")
        fh.write(json.dumps({"type": "run_meta", "run_id": "m", "seq": 999}) + "\n")
    spo_ev = _event(event_id="spo-z", source="SPO", source_url="SPO-URL")
    spo = _write_run(tmp_path, [spo_ev], "SPO", "spo-run")

    result = bld.compute([str(p), spo])
    same = [m for m in result["sidecar"]["matches"] if m["match_status"] == SAME_EVENT]
    assert same
    m = same[0]
    side = m["left"] if m["left"]["source"] == "SHOAC" else m["right"]
    # seq=1 (min) must be kept despite its earlier last_updated.
    assert side["obs_id"] == "m:1"
    assert side["run_id"] == "m"
    assert side["source_url"] == "FIRST"


# ---------------------------------------------------------------------------
# M7 code-audit fix 3: source-qualified, undirected match_id ------------------
# ---------------------------------------------------------------------------

def test_match_id_distinguishes_source_pairs_with_reused_event_id(tmp_path):
    # Two DIFFERENT physical events, but the event_id string "X" is reused by
    # different sources (cross-source event_id is NOT globally unique). The two
    # distinct source pairs must get distinct match_ids.
    run_a = _write_run(tmp_path, [
        _event(event_id="X", source="SHOAC"),
    ], "SHOAC", "ra")
    run_b = _write_run(tmp_path, [
        _event(event_id="Y", source="SPO"),
    ], "SPO", "rb")
    run_c = _write_run(tmp_path, [
        _event(event_id="X", source="SPO", event_date="2026-12-01",
               event_name="完全不同的音乐会"),
    ], "SPO", "rc")
    run_d = _write_run(tmp_path, [
        _event(event_id="Y", source="SSO"),
    ], "SSO", "rd")
    result = bld.compute([run_a, run_b, run_c, run_d])
    ids = [m["match_id"] for m in result["sidecar"]["matches"]]
    assert len(ids) == len(set(ids)), f"collision in {ids}"
    # sanity: there should be multiple distinct records (not 0)
    assert any(m["match_status"] == SAME_EVENT for m in result["sidecar"]["matches"])
    # The pair (SHOAC-X, SPO-Y) and the pair (SPO-X, SSO-Y) share no id.
    label = {tuple(sorted((m["left"]["source"], m["right"]["source"]))): m["match_id"]
             for m in result["sidecar"]["matches"]}
    assert label[("SHOAC", "SPO")] != label[("SPO", "SSO")]


def test_match_id_is_order_independent():
    # Swapping which side is "left" vs "right" must not change the match_id
    # (undirected). We exercise _build_match_record directly with the same pair
    # in both orders; the sorted (source, event_id) side-keys make it invariant.
    def side(src, eid):
        return {"run_id": f"{src}-run", "obs_id": f"{src}-run:1", "source": src,
                "source_url": f"u/{src}", "event": {
                    "event_id": eid, "source": src, "event_date": "2026-11-30",
                    "start_time": "19:30", "venue": "上海东方艺术中心",
                    "venue_hall": "音乐厅", "event_name": "柴可夫斯基之夜",
                    "source_url": f"u/{src}"}}
    a, b = side("SHOAC", "evt-A"), side("SPO", "evt-B")
    res = csm.MatchResult(verdict=SAME_EVENT, matched_fields=["event_date"],
                          evidence=["same_date"], name_sim=1.0)
    r_ab = bld._build_match_record(a, b, res)
    r_ba = bld._build_match_record(b, a, res)
    assert r_ab["match_id"] == r_ba["match_id"]
    assert r_ab["match_id"].count(":") >= 3  # cs:src:eid:src:eid (source-qualified)


# ---------------------------------------------------------------------------
# M7 GZ minimal extension: 星海 hall aliases + person-name positive match ----
# ---------------------------------------------------------------------------
# These synthetic fixtures mirror the REAL GSO (广州交响乐团) vs 星海音乐厅 same-slot
# run fields (venue "星海音乐厅" -> canonical venue "星海", GSO hall "交响乐厅" vs
# 星海 "交响乐演奏大厅"; conductor/soloists as collected). The candidate layer is
# read-only: it never merges, never changes recommendation eligibility / ticket /
# F-id, and the 01-01 exact-name event stays SAME_EVENT (folded by F-id elsewhere).

def _gz_event(**kw) -> dict:
    """A 广州/星海 event dict (canonical venue token resolves to '星海')."""
    base = {
        "event_id": "gz-ev", "source": "GSO", "event_date": "2026-12-18",
        "start_time": "20:00", "venue": "星海音乐厅", "venue_hall": "交响乐厅",
        "event_name": "乐季音乐会 6", "city": "广州",
        "performers": "广州交响乐团", "program": None, "conductor": None,
        "soloists": None,
    }
    base.update(kw)
    return base


GSO_16 = [
    # (date, gso_name, conductor, soloists, xinghai_name, xh_cond, xh_solo)
    ("2026-12-18", "乐季音乐会 6", "黄屹", "让-伊夫·蒂博戴",
     "黄屹×蒂博戴 法式璀璨浪漫夜", "黄屹", "让-伊夫·蒂博戴 Jean-Yves Thibaudet"),
    ("2026-12-24", "乐季音乐会 7", "余隆", "左章；周颖",
     "余隆的柴科夫斯基协奏曲之夜", "余隆", "周颖；左章"),
    ("2027-01-01", "2027（第 35 届）广州新年音乐会", "叶詠诗", None,
     "2027（第35届）广州新年音乐会", "叶詠诗", "吕思清、李金珠；戴梓伊；张龙"),
    ("2027-01-10", "乐季音乐会 8", "丁嘉滢", "伊曼纽尔·帕胡德",
     "丁嘉滢携手长笛之王帕胡德", "丁嘉滢", "伊曼纽尔·帕胡德 Emmanuel Pahud"),
    ("2027-03-06", "乐季音乐会 9", "西尔凡·坎布雷林", "贝特朗·沙马尤",
     "德彪西与拉威尔的梦幻交响", "西尔万·康布勒兰", "贝特朗·沙马尤 Bertrand Chamayou"),
    ("2027-03-14", "乐季音乐会 10", "黄屹", "莱昂尼达斯·卡瓦科斯",
     "黄屹携手卡瓦科斯", "黄屹", "莱昂尼达斯·卡瓦科斯 Leonidas Kavakos"),
    ("2027-03-27", "乐季音乐会 11", None, "朱利安•拉赫林；莎拉·麦克尔拉维",
     "拉赫林的马勒第一交响曲", "朱利安·拉赫林", "莎拉·麦克尔拉维 Sarah McElravy"),
    ("2027-04-02", "乐季音乐会 12", "余隆", "朱慧玲",
     "余隆的柴科夫斯基第六交响曲", "余隆", "朱慧玲"),
    ("2027-04-17", "乐季音乐会 13", "克劳斯•彼得•弗洛尔", "刘孟捷",
     "彼得·弗洛的布鲁克纳第四交响曲", "克劳斯·彼得·弗洛", "刘孟捷"),
    ("2027-04-23", "乐季音乐会 14", "汉斯约尔格·阿尔布雷希特", "拉明·巴赫拉米",
     "交响巴赫", "汉斯约尔格·阿尔布雷希特", "拉明·巴赫拉米 Ramin Bahrami"),
    ("2027-05-05", "特别制作 乐季音乐会 15", "黄屹", "马蒂亚斯•戈埃内",
     "黄屹×戈埃内×音乐永恒合唱团演绎肖斯塔科维奇第十三交响曲", "黄屹",
     "马蒂亚斯·戈埃内 Matthias Goerne"),
    ("2027-05-14", "乐季音乐会 16", "金郁矿", "阿尔班·格哈特",
     "阿尔班·格哈特演绎舒曼大提琴协奏曲", "金郁矿", "阿尔班·格哈特 Alban Gerhardt"),
    ("2027-06-06", "乐季音乐会 17", "安德里斯•波嘉", "王雅伦；曾韵",
     "安德里斯·波嘉演绎柴科夫斯基", "安德里斯·波嘉", "曾韵；王雅伦"),
    ("2027-06-11", "乐季音乐会 18", "亚历山大·布里格", "王紫桐",
     "柴科夫斯基与肖邦", "亚历山大·布里格", "王紫桐"),
    ("2027-07-09", "乐季音乐会 19", "黄屹", "张昊辰；上海四重奏",
     "黄屹×张昊辰×上海四重奏", "黄屹", "张昊辰"),
    ("2027-07-16", "广州交响乐团2026/2027音乐季闭幕音乐会", "余隆", "李伟纲；李宏刚",
     "闭幕音乐会 余隆的马勒第五交响曲", "余隆", "李伟纲；李宏刚"),
]


def test_gz_hall_alias_reconciles_gso_and_xinghai_halls():
    # Same physical hall, different raw token (GSO 交响乐厅 vs 星海 交响乐演奏大厅)
    # -> without the alias this is a hard hall blocker. With the 星海-scoped alias
    # the slot fully confirms, then a shared artist lifts the generic name up.
    a = _gz_event(event_name="乐季音乐会 6", conductor="黄屹", soloists="让-伊夫·蒂博戴")
    b = _gz_event(event_id="xh", source="XINGHAI", venue_hall="交响乐演奏大厅",
                  event_name="黄屹×蒂博戴 法式璀璨浪漫夜", conductor="黄屹",
                  soloists="让-伊夫·蒂博戴 Jean-Yves Thibaudet")
    r = csm.match(a, b)
    assert r.verdict == POSSIBLE_MATCH
    assert r.name_sim < csm.SIM_LO          # generic vs theme name is far apart
    assert "name_low_sim_person_corroborated" in r.evidence
    assert "conductor_or_soloists" in r.matched_fields


def test_gz_hall_alias_is_scoped_to_xinghai_only():
    # The same raw hall spellings at a NON-星海 venue must NOT alias together:
    # a different physical venue's "交响乐厅"/"交响乐演奏大厅" tokens stay distinct
    # (the alias is keyed on canonical venue "星海").
    a = _gz_event(event_id="v1", venue="某市文化艺术中心", venue_hall="交响乐厅",
                  event_name="乐季音乐会 6", conductor="黄屹")
    b = _gz_event(event_id="v2", venue="某市文化艺术中心", venue_hall="交响乐演奏大厅",
                  event_name="乐季音乐会 6", conductor="黄屹")
    r = csm.match(a, b)
    assert r.verdict == NOT_MATCHED
    assert r.hard_conflict == "hall"


def test_person_order_difference_is_a_shared_token():
    a = _gz_event(event_name="乐季音乐会 7", conductor="余隆", soloists="左章；周颖")
    b = _gz_event(event_id="xh", source="XINGHAI", event_name="余隆的柴科夫斯基协奏曲之夜",
                  conductor="余隆", soloists="周颖；左章")
    r = csm.match(a, b)
    assert r.verdict == POSSIBLE_MATCH
    assert "王雅伦" not in r.evidence  # (sanity: no fabricated artist)
    assert any("余隆" in e and "左章" in e for e in r.evidence)


def test_person_middle_dot_and_latin_suffix_are_normalized():
    # 马蒂亚斯•戈埃内 (U+2022) vs 马蒂亚斯·戈埃内 Matthias Goerne -> shared exact token.
    a = _gz_event(event_name="乐季音乐会 17", conductor="安德里斯•波嘉", soloists="王雅伦；曾韵")
    b = _gz_event(event_id="xh", source="XINGHAI", event_name="安德里斯·波嘉演绎柴科夫斯基",
                  conductor="安德里斯·波嘉", soloists="曾韵；王雅伦")
    r = csm.match(a, b)
    assert r.verdict == POSSIBLE_MATCH
    assert "安德里斯·波嘉" in "|".join(r.evidence)


def test_person_cross_field_conductor_soloists_match():
    # 03-27: GSO lists 朱利安•拉赫林 in SOLOISTS (no conductor); 星海 lists him in
    # CONDUCTOR. Both feed the same token bucket -> cross-field positive match.
    a = _gz_event(event_name="乐季音乐会 11", conductor=None,
                  soloists="朱利安•拉赫林；莎拉·麦克尔拉维")
    b = _gz_event(event_id="xh", source="XINGHAI", event_name="拉赫林的马勒第一交响曲",
                  conductor="朱利安·拉赫林", soloists="莎拉·麦克尔拉维 Sarah McElravy")
    r = csm.match(a, b)
    assert r.verdict == POSSIBLE_MATCH
    assert "朱利安·拉赫林" in "|".join(r.evidence)


def test_person_transliteration_alias_matches():
    # 克劳斯·彼得·弗洛尔 (GSO) vs 克劳斯·彼得·弗洛 (星海) differ in chars; the small
    # curated alias unifies them. The soloist 刘孟捷 also matches (belt and suspenders).
    a = _gz_event(event_name="乐季音乐会 13", conductor="克劳斯•彼得•弗洛尔", soloists=None)
    b = _gz_event(event_id="xh", source="XINGHAI", event_name="彼得·弗洛的布鲁克纳第四交响曲",
                  conductor="克劳斯·彼得·弗洛", soloists="刘孟捷")
    r = csm.match(a, b)
    assert r.verdict == POSSIBLE_MATCH
    assert csm._PERSON_ALIASES["克劳斯·彼得·弗洛尔"] == "克劳斯·彼得·弗洛"


def test_person_corroboration_caps_at_possible_never_same():
    # Even with strong shared person + full slot, a low name_sim may only reach
    # POSSIBLE_MATCH (keep-for-review), never SAME_EVENT (that needs name_sim>=0.8).
    a = _gz_event(event_name="乐季音乐会 6", conductor="黄屹", soloists="让-伊夫·蒂博戴")
    b = _gz_event(event_id="xh", source="XINGHAI", event_name="黄屹×蒂博戴 法式璀璨浪漫夜",
                  conductor="黄屹", soloists="让-伊夫·蒂博戴")
    r = csm.match(a, b)
    assert r.verdict == POSSIBLE_MATCH
    assert r.verdict != SAME_EVENT


def test_person_not_rescued_when_slot_not_fully_confirmed():
    # Missing hall on one side -> slot not fully confirmed -> person evidence alone
    # must NOT rescue the low-sim name to POSSIBLE_MATCH (it stays NOT_MATCHED).
    # A non-hall-suffixed venue keeps venue_hall=None truly "missing" (no generic
    # hall carved by the frozen split), so the slot is genuinely not hall-confirmed.
    a = _gz_event(venue="跨城演艺中心", venue_hall=None, event_name="乐季音乐会 6",
                  conductor="黄屹", soloists="让-伊夫·蒂博戴")
    b = _gz_event(event_id="xh", source="XINGHAI", venue="跨城演艺中心",
                  venue_hall="交响乐演奏大厅", event_name="黄屹×蒂博戴 法式璀璨浪漫夜",
                  conductor="黄屹", soloists="让-伊夫·蒂博戴")
    r = csm.match(a, b)
    assert r.verdict == NOT_MATCHED
    assert r.hard_conflict == "name"


def test_person_never_overrides_date_conflict():
    # Shared conductor (余隆) on a DIFFERENT date/premise is a hard date conflict;
    # person evidence must not turn a genuinely different pair into a match.
    a = _gz_event(event_date="2026-12-24", event_name="乐季音乐会 7", conductor="余隆",
                  soloists="左章；周颖")
    b = _gz_event(event_id="xh", source="XINGHAI", event_date="2027-04-02",
                  event_name="余隆的柴科夫斯基第六交响曲", conductor="余隆", soloists="朱慧玲")
    r = csm.match(a, b)
    assert r.verdict == NOT_MATCHED
    assert r.hard_conflict == "date"


def test_person_not_rescued_when_time_conflicts():
    # Same date/venue/hall but different time -> hard time conflict, not a match.
    a = _gz_event(event_name="乐季音乐会 6", conductor="黄屹", soloists="让-伊夫·蒂博戴")
    b = _gz_event(event_id="xh", source="XINGHAI", start_time="15:00",
                  event_name="黄屹×蒂博戴 法式璀璨浪漫夜", conductor="黄屹",
                  soloists="让-伊夫·蒂博戴")
    r = csm.match(a, b)
    assert r.verdict == NOT_MATCHED
    assert r.hard_conflict == "time"


def test_ensemble_performers_alone_never_person_matches():
    # performers carries the SEASON-WIDE ensemble (广州交响乐团), which every GSO event
    # shares; it is deliberately EXCLUDED from person evidence so two same-slot events
    # with the same orchestra but DIFFERENT artists stay NOT_MATCHED.
    a = _gz_event(event_name="乐季音乐会 6", conductor="黄屹", soloists="让-伊夫·蒂博戴")
    b = _gz_event(event_id="xh", source="XINGHAI", event_name="某完全不同的音乐会",
                  conductor="张三", soloists="李四；王五")
    r = csm.match(a, b)
    assert r.verdict == NOT_MATCHED
    assert r.hard_conflict == "name"


def test_gz_real_sweep_16_pairs_15_possible_1_same():
    # The 16 real GSO↔星海 same-slot pairs: the 14 recommendable duplicates + the
    # 03-14 MIXED pair must be POSSIBLE_MATCH; the 01-01 exact-name pair stays
    # SAME_EVENT (folded by exact F-id elsewhere, never re-created as a duplicate).
    verdicts = []
    for (date, gn, gc, gs, xhn, xc, xs) in GSO_16:
        a = _gz_event(event_date=date, event_name=gn, conductor=gc, soloists=gs)
        b = _gz_event(event_id=f"xh-{date}", source="XINGHAI", event_date=date,
                      venue_hall="交响乐演奏大厅", event_name=xhn, conductor=xc, soloists=xs)
        verdicts.append((date, csm.match(a, b).verdict))
    poss = [d for d, v in verdicts if v == POSSIBLE_MATCH]
    same = [d for d, v in verdicts if v == SAME_EVENT]
    assert len(same) == 1 and same[0] == "2027-01-01"
    assert len(poss) == 15
    assert "2027-03-14" in poss        # MIXED pair is identified as same-event relation
    assert set(poss) | set(same) == {row[0] for row in GSO_16}


def test_gz_not_matched_against_different_slot_xinghai_events():
    # 星海 concerts that are genuinely different performances (different date/hall
    # or solo event) must NOT be matched to a GSO season concert on a NON-overlapping
    # slot. Every same-date GSO↔星海 pair is the SAME event, so a different-date
    # Xinghai event must be rejected via the date hard blocker.
    a = _gz_event(event_date="2026-12-18", event_name="乐季音乐会 6", conductor="黄屹",
                  soloists="让-伊夫·蒂博戴")
    xh_other = _gz_event(event_id="xh2", source="XINGHAI", event_date="2026-12-19",
                         event_name="黄屹×蒂博戴 法式璀璨浪漫夜", conductor="黄屹",
                         soloists="让-伊夫·蒂博戴")
    r = csm.match(a, xh_other)
    assert r.verdict == NOT_MATCHED
    assert r.hard_conflict == "date"


def test_fuzzy_zone_person_behavior_unchanged():
    # Person corroboration must NOT change the relative-name ([0.6,0.8)) zone: a
    # plain fuzzy-zone pair still returns POSSIBLE_MATCH (existing conservative
    # behavior preserved; no SAME_EVENT without name_sim>=0.8 / shared ensemble).
    a = _gz_event(event_name="音乐会A", conductor="黄屹", soloists="让-伊夫·蒂博戴")
    b = _gz_event(event_id="xh", source="XINGHAI", event_name="音乐会B", conductor="张三")
    r = csm.match(a, b)
    assert r.verdict == POSSIBLE_MATCH
    assert r.name_sim >= csm.SIM_LO


def test_gz_build_sidecar_emits_16_cross_source_matches(tmp_path):
    # End-to-end through build_cross_source_matches: the synthetic GSO↔星海 pair
    # produces exactly the intended cross-source matches (15 POSSIBLE + 1 SAME),
    # with full provenance and no fabricated side.
    gso_ev = [_gz_event(event_id=f"g-{row[0]}", source="GSO", event_date=row[0],
                        event_name=row[1], conductor=row[2], soloists=row[3],
                        source_url=f"https://g/{row[0]}")
              for row in GSO_16]
    xh_ev = [_gz_event(event_id=f"x-{row[0]}", source="XINGHAI", event_date=row[0],
                       venue_hall="交响乐演奏大厅", event_name=row[4], conductor=row[5],
                       soloists=row[6], source_url=f"https://x/{row[0]}")
             for row in GSO_16]
    g = _write_run(tmp_path, gso_ev, "GSO", "gso-run")
    x = _write_run(tmp_path, xh_ev, "XINGHAI", "xh-run")
    result = bld.compute([g, x])
    assert result["ok"] is True
    sc = result["sidecar"]
    assert sc["event_count"] == 32
    from collections import Counter
    counts = Counter(m["match_status"] for m in sc["matches"])
    assert counts[POSSIBLE_MATCH] == 15
    assert counts[SAME_EVENT] == 1
    assert sc["match_count"] == 16
    # every match cites both sides' provenance
    for m in sc["matches"]:
        assert m["left"]["source"] in ("GSO", "XINGHAI")
        assert m["right"]["source"] in ("GSO", "XINGHAI")
        assert m["left"]["source"] != m["right"]["source"]

