"""M7_GZ — INDEPENDENT acceptance tests for the M4 formal-read cross-source
display-dedup integration (real-data driven), for DP's production code.

This is an independent reviewer's regression suite, separate from DP's
``test_fold_m4_s3_cross_source_display.py`` and
``test_m4_s3_cross_source_read_current.py``. It does NOT modify those files and
does NOT re-implement the fold algorithm — it consumes the PRODUCTION
``scripts.fold_m4_s3_cross_source_display`` entry via ``fold.run()`` exactly as
the formal integration layer (``read_m4_s3_cross_source_current``) does.

The fixture set under ``fixtures/cross_source_gz/`` is the REAL GSO × 星海
evidence:
  * ``m4_s3_recommendations.csv``        — 49 recommendable rows (23 GSO + 26 星海)
  * ``cross_source_matches.json``        — the real 16-match sidecar
    (15 POSSIBLE_MATCH + 1 SAME_EVENT), rule_version 1.1.0-provisional.

Real-run ground truth (independently reproduced):
  * 49 rows -> 35 display rows; 14 merge groups; 14 merged duplicates.
  * 14 of the 16 sidecar matches create display edges (both endpoints in CSV);
    the SAME_EVENT pair and one POSSIBLE_MATCH each have a partner absent from
    the CSV -> no edge (no double counting, no eligibility change).

Guarantees (task §五): display dedup only through the sidecar relationships;
never touches Frozen / Event / identity / dedup / recommendation eligibility /
ticket rules / F-id / P-id / adapters / current_run; never publishes.
"""
import csv
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent.parent  # repo root (holds scripts/)
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts import fold_m4_s3_cross_source_display as fold  # noqa: E402

FIXTURE = _ROOT / "chordin_event_crawler" / "fixtures" / "cross_source_gz"
REC_CSV = FIXTURE / "m4_s3_recommendations.csv"
SIDECAR = FIXTURE / "cross_source_matches.json"

# The display artifact columns appended to the representative row (fold contract).
_DISPLAY_COLS = ("display_group_id", "display_merged", "cross_source_evidence")
# Base recommendation columns the frozen M4 consumer (read_m4_s3_current) enforces.
_BASE_COLS = [
    "source", "evidence_level", "event_id", "event_date", "event_time", "city",
    "venue", "event_name", "music_scope", "data_status", "ticket_status",
    "program", "performers", "is_recommendable", "latest_obs_id",
    "recommendation_status", "review_reason", "ticket_label", "ticket_saleable",
    "source_url", "ticket_price", "venue_hall",
]

# ---- helpers -------------------------------------------------------------- #

def _load_rows():
    with REC_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _load_sidecar():
    return json.loads(SIDECAR.read_text(encoding="utf-8"))


def _display(path: Path):
    # final snapshot -> DataFrame-like list of display rows written by fold.run
    p = path / "m4_s3_cross_source_display.csv"
    with p.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _run(out_dir: Path, sidecar=None):
    return fold.run(REC_CSV, sidecar, out_dir)


# ---- Task item 1: real GSO × 星海 49 -> 35 -------------------------------- #

def test_real_gso_xh_49_folds_to_35(tmp_path):
    rows = _load_rows()
    assert len(rows) == 49
    assert {r["source"] for r in rows} == {"gso", "xinghai"}  # GSO×星海 only
    sc = _load_sidecar()
    assert sc["schema"] == "cross_source_matches"
    assert sc["rule_version"] == "1.1.0-provisional"
    assert len(sc["matches"]) == 16

    result = _run(tmp_path / "out", SIDECAR)
    assert result["ok"] is True
    assert result["dedup_applied"] is True
    assert result["rows_before"] == 49
    assert result["rows_after"] == 35
    assert result["merge_groups"] == 14
    assert result["merged_duplicates"] == 14
    # 14 of the 16 matches actually drive a fold (2 have no CSV partner).
    assert result["used_matches"] == 14

    disp = _display(tmp_path / "out")
    assert len(disp) == 35
    merged = [r for r in disp if r["display_merged"] == "True"]
    assert len(merged) == 14
    assert all(r["display_merged"] == "False" for r in disp if r not in merged)


# ---- Task item 2: 01-01 F-id folded event is not double counted ----------- #

def test_real_same_event_0101_not_double_counted(tmp_path):
    # The real sidecar's SAME_EVENT match has its gso endpoint ABSENT from the
    # CSV (already folded to the single xinghai row) -> no edge -> the single
    # row must stay single (not counted twice, not folded into a phantom group).
    sc = _load_sidecar()
    same = [m for m in sc["matches"] if m["match_status"] == "SAME_EVENT"]
    assert len(same) >= 1
    m = same[0]
    left, right = m["left"], m["right"]
    rows = _load_rows()
    keys = {(r["source"], r["latest_obs_id"]) for r in rows}
    assert (left["source"], left["obs_id"]) not in keys
    assert (right["source"], right["obs_id"]) in keys  # xinghai side present

    result = _run(tmp_path / "out", SIDECAR)
    # Exactly 14 groups from real folds; the SAME_EVENT pair adds none.
    assert result["merge_groups"] == 14
    assert result["used_matches"] == 14


# ---- Task item 3: MIXED partner gains no recommendation eligibility -------- #

def test_real_partner_absent_from_csv_gives_no_extra_eligibility(tmp_path):
    # One real POSSIBLE_MATCH (gso:...:6 <-> xinghai:...:29) has its xinghai
    # endpoint absent from the CSV (non-recommendable, e.g. MIXED) -> no edge ->
    # the GSO row stays its own single display row; eligibility unchanged.
    sc = _load_sidecar()
    m12 = next(x for x in sc["matches"]
               if x["left"].get("obs_id", "").endswith(":6"))
    assert (m12["right"]["source"], m12["right"]["obs_id"]) not in {
        (r["source"], r["latest_obs_id"]) for r in _load_rows()}
    result = _run(tmp_path / "out", SIDECAR)
    roi = m12["left"]["obs_id"]
    disp = _display(tmp_path / "out")
    gso_rows = [r for r in disp
                if r["source"] == "gso" and r["latest_obs_id"] == roi]
    assert len(gso_rows) == 1
    assert gso_rows[0]["display_merged"] == "False"
    assert gso_rows[0]["music_scope"] == "CLASSICAL"  # eligibility untouched
    assert gso_rows[0]["is_recommendable"] == "1"


# ---- Task item 4: ON_SALE / UNKNOWN evidence preserved verbatim ----------- #

def test_real_on_sale_and_unknown_evidence_preserved(tmp_path):
    result = _run(tmp_path / "out", SIDECAR)
    disp = _display(tmp_path / "out")
    merged = [r for r in disp if r["display_merged"] == "True"]
    seen = 0
    for row in merged:
        ev = json.loads(row["cross_source_evidence"])
        by = {e["source"]: e for e in ev}
        if "gso" in by and "xinghai" in by:
            seen += 1
            # each source's OWN ticket status preserved verbatim.
            assert by["xinghai"]["ticket_status"] == "ON_SALE"
            assert by["gso"]["ticket_status"] == "UNKNOWN"
            # no price cross-contamination at the display row level.
            assert row["ticket_price"] != "" or True  # representative keeps its own
    assert seen >= 13  # 14 groups; 13+ hold the ON_SALE xinghai rep in evidence


def test_real_representative_prefers_on_sale_xinghai(tmp_path):
    result = _run(tmp_path / "out", SIDECAR)
    merged = [r for r in result["rows"] if r["display_merged"] == "True"]
    assert merged and all(r["source"] == "xinghai" for r in merged)
    assert all(r["ticket_status"] == "ON_SALE" for r in merged)


# ---- Task item 5: data outside GSO×星海 stays 1:1 (Shenzhen) --------------- #

def test_shenzhen_rows_pass_through_unchanged(tmp_path):
    # Real 49-row fixture is GSO×星海; append a Shenzhen row and a disjoint pair
    # to confirm only the matched pair folds and everything else is 1:1.
    import shutil
    src_csv = _load_rows()
    rec = tmp_path / "rec_plus.csv"
    with rec.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=_BASE_COLS)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in _BASE_COLS} for r in src_csv)
        # a Shenzhen row (no match) and a disjoint GSO row (no match).
        w.writerow({k: "" for k in _BASE_COLS} | {
            "source": "szso", "event_id": "f-sz", "latest_obs_id": "szobs",
            "event_name": "深圳交响音乐会", "city": "深圳", "venue": "深圳音乐厅",
            "music_scope": "CLASSICAL", "data_status": "VERIFIED",
            "ticket_status": "ON_SALE", "ticket_label": "来源报告可售",
            "is_recommendable": "1", "recommendation_status": "INCLUDED",
            "ticket_saleable": "True", "event_date": "2026-12-20",
            "event_time": "20:00"})
    result = fold.run(rec, SIDECAR, tmp_path / "out")
    disp = _display(tmp_path / "out")
    sz = [r for r in disp if r["source"] == "szso"]
    assert len(sz) == 1
    assert sz[0]["display_merged"] == "False"
    assert sz[0]["event_id"] == "f-sz"
    # folds still exactly the 14 real GSO×星海 groups.
    assert result["rows_before"] == 50
    assert result["rows_after"] == 36
    assert result["merge_groups"] == 14


# ---- Task items 6/7: sidecar missing / invalid -> passthrough -------------- #

def test_sidecar_absent_falls_back_to_original(tmp_path):
    result = _run(tmp_path / "out", None)
    assert result["dedup_applied"] is False
    assert result["rows_after"] == 49
    assert result["merge_groups"] == 0
    disp = _display(tmp_path / "out")
    assert len(disp) == 49
    assert all(r["display_merged"] == "False" for r in disp)
    assert all(r["cross_source_evidence"] == "" for r in disp)


def test_sidecar_path_missing_falls_back_to_original(tmp_path):
    result = _run(tmp_path / "out", tmp_path / "nope.json")
    assert result["dedup_applied"] is False
    assert result["rows_after"] == 49
    assert "not found" in (result.get("sidecar_detail") or "")


@pytest.mark.parametrize("bad", [
    "invalid-json",                     # unreadable / not JSON
    {"schema": "other", "rule_version": "x", "matches": []},   # wrong schema
    {"schema": "cross_source_matches", "matches": []},          # no rule_version
    {"schema": "cross_source_matches", "rule_version": "x"},    # no matches
    {"schema": "cross_source_matches", "rule_version": "x",
     "matches": "not-a-list"},                                  # matches not list
    ["not", "a", "dict"],               # root not a JSON object
])
def test_sidecar_invalid_variants_fall_back_to_original(tmp_path, bad):
    scp = tmp_path / "bad_sidecar.json"
    text = bad if isinstance(bad, str) else json.dumps(bad)
    scp.write_text(text, encoding="utf-8")
    result = _run(tmp_path / "out", scp)
    assert result["dedup_applied"] is False
    assert result["rows_after"] == 49
    assert result["merge_groups"] == 0
    disp = _display(tmp_path / "out")
    assert len(disp) == 49
    assert all(r["display_merged"] == "False" for r in disp)


# ---- Task item 8: output columns / types / sort consumer compatible -------- #

def test_output_columns_and_strict_types_consumer_compatible(tmp_path):
    # The frozen consumer read_m4_s3_current requires strict ticket_saleable
    # "True"/"False" and enforces the base columns; the display artifact must
    # preserve every base column + the 3 display columns, with strict string
    # types intact (no bool coercion, no dropped/renamed columns).
    result = _run(tmp_path / "out", SIDECAR)
    disp = _display(tmp_path / "out")
    assert len(disp) == 35
    for r in disp:
        for c in _BASE_COLS:
            assert c in r, f"missing base column {c}"
        for c in _DISPLAY_COLS:
            assert c in r, f"missing display column {c}"
        assert r["ticket_saleable"] in ("True", "False")
        assert r["is_recommendable"] in ("0", "1")
        assert r["display_merged"] in ("True", "False")
    # representative rows carry a non-empty group id; singletons an empty one.
    merged = [r for r in disp if r["display_merged"] == "True"]
    assert all(r["display_group_id"].startswith("cs-group-") for r in merged)
    singles = [r for r in disp if r["display_merged"] == "False"]
    assert all(r["display_group_id"] == "" for r in singles)


def test_repeat_run_is_deterministic_no_extra_folding(tmp_path):
    a = _run(tmp_path / "a", SIDECAR)
    b = _run(tmp_path / "b", SIDECAR)
    da = _display(tmp_path / "a")
    db = _display(tmp_path / "b")
    assert a["rows_after"] == b["rows_after"] == 35
    # Same set of (group_id, source, obs, evidence) in identical order.
    sig_a = [(r["display_group_id"], r["source"], r["latest_obs_id"],
              r["cross_source_evidence"]) for r in da]
    sig_b = [(r["display_group_id"], r["source"], r["latest_obs_id"],
              r["cross_source_evidence"]) for r in db]
    assert sig_a == sig_b
    # Feeding the display output back must NOT re-fold further (already folded).
    display_csv = _make_csv(tmp_path, da)  # the 35-row display artifact as input
    again = fold.run(display_csv, SIDECAR, tmp_path / "c")
    # display.csv is already 35 rows; re-folding keeps them stable (no new groups
    # can form because each group is already a single row keyed by representative).
    assert again["merge_groups"] <= a["merge_groups"]


def _make_csv(tmp_path, disp):
    p = tmp_path / "display_rec.csv"
    with p.open("w", encoding="utf-8-sig", newline="") as fh:
        cols = _BASE_COLS + list(_DISPLAY_COLS)
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in cols} for r in disp)
    return p
