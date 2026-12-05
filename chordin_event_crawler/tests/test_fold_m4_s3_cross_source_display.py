"""M7_GZ — READ-ONLY display dedup of M4-S3 recommendations via the M7
cross-source matching sidecar.

Tests ``scripts.fold_m4_s3_cross_source_display`` (the display-layer consumer of
the M7 candidate sidecar). All fixtures are synthetic but mirror the REAL GSO ×
星海 run fields and the real M4 recommendation CSV structure.

Scope / guarantees (task §五):
  * never modifies Frozen / Event / identity / dedup / classifier / ticket /
    F-id / P-id; never merges or deletes an Event/Observation; never touches
    current_run / publishes;
  * display dedup happens ONLY through the (already-validated) sidecar
    relationships — never by weakening matching thresholds;
  * absent / invalid / inapplicable sidecar -> passthrough (never a guess).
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

BASE_FIELDS = [
    "source", "evidence_level", "event_id", "event_date", "event_time", "city",
    "venue", "event_name", "music_scope", "data_status", "ticket_status",
    "program", "performers", "is_recommendable", "latest_obs_id",
    "recommendation_status", "review_reason", "ticket_label",
    "ticket_saleable", "source_url", "ticket_price", "venue_hall",
]


def _row(**kw) -> dict:
    base = {
        "source": "gso", "evidence_level": "REAL_RUNTIME", "event_id": "fid-x",
        "event_date": "2026-12-18", "event_time": "20:00", "city": "广州",
        "venue": "星海音乐厅", "event_name": "乐季音乐会 6",
        "music_scope": "CLASSICAL", "data_status": "VERIFIED",
        "ticket_status": "UNKNOWN", "program": "", "performers": "广州交响乐团",
        "is_recommendable": "1", "latest_obs_id": "r:0",
        "recommendation_status": "INCLUDED", "review_reason": "",
        "ticket_label": "票务未知", "ticket_saleable": "False",
        "source_url": "https://g/1", "ticket_price": "￥380/280/180/80",
        "venue_hall": "交响乐厅",
    }
    base.update(kw)
    return base


def _sidecar_doc(matches, rule_version="1.1.0-provisional") -> dict:
    return {"schema": "cross_source_matches", "rule_version": rule_version,
            "matches": matches}


def _match(source_a, obs_a, source_b, obs_b, status="POSSIBLE_MATCH",
           match_id=None) -> dict:
    return {
        "match_id": match_id or f"cs:{source_a}:{obs_a}:{source_b}:{obs_b}",
        "match_status": status, "rule_version": "1.1.0-provisional",
        "left": {"source": source_a, "obs_id": obs_a, "event_id": f"e-{obs_a}",
                 "run_id": "r", "source_url": f"https://x/{obs_a}"},
        "right": {"source": source_b, "obs_id": obs_b, "event_id": f"e-{obs_b}",
                  "run_id": "r", "source_url": f"https://x/{obs_b}"},
    }


def _write_csv(tmp_path, rows) -> Path:
    p = tmp_path / "rec.csv"
    with p.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=BASE_FIELDS)
        w.writeheader()
        w.writerows(rows)
    return p


def _write_sidecar(tmp_path, doc) -> Path:
    p = tmp_path / "sidecar.json"
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return p


def _gso_xh_pair(date, obs_g, obs_x, xh_name="艺术家之夜"):
    g = _row(source="gso", event_id=f"f-{date}-g", latest_obs_id=obs_g,
             event_name="乐季音乐会", ticket_status="UNKNOWN",
             ticket_saleable="False", ticket_label="票务未知",
             source_url=f"https://g/{date}", venue_hall="交响乐厅",
             event_date=date)
    x = _row(source="xinghai", event_id=f"f-{date}-x", latest_obs_id=obs_x,
             event_name=xh_name, ticket_status="ON_SALE",
             ticket_saleable="True", ticket_label="来源报告可售",
             source_url=f"https://x/{date}", venue_hall="交响乐演奏大厅",
             program="拉威尔 幻想交响曲", ticket_price="¥80–380",
             event_date=date)
    return g, x


# --------------------------------------------------------------------------- #
# Core: 14 GSO↔星海 duplicates -> one display row each, xinghai representative
# --------------------------------------------------------------------------- #

def test_14_duplicate_pairs_fold_to_14_display_rows(tmp_path):
    dates = [f"2026-12-{d:02d}" for d in range(1, 15)]
    rows, matches = [], []
    for i, d in enumerate(dates):
        g, x = _gso_xh_pair(d, f"gobs-{i}", f"xobs-{i}", xh_name=f"主题{i}")
        rows += [g, x]
        matches.append(_match("gso", f"gobs-{i}", "xinghai", f"xobs-{i}"))
    csvp = _write_csv(tmp_path, rows)
    scp = _write_sidecar(tmp_path, _sidecar_doc(matches))
    out = tmp_path / "out"
    result = fold.run(csvp, scp, out)
    assert result["ok"] is True and result["dedup_applied"] is True
    assert result["rows_before"] == 28
    assert result["rows_after"] == 14          # 14 pairs -> 14 display rows
    assert result["merge_groups"] == 14
    assert result["merged_duplicates"] == 14
    # Representative on every merged row is the ON_SALE xinghai copy.
    disp = _read_csv(out)
    merged = [r for r in disp if r["display_merged"] == "True"]
    assert len(merged) == 14
    for r in merged:
        assert r["source"] == "xinghai"
        assert r["ticket_status"] == "ON_SALE"
        assert r["ticket_saleable"] == "True"
        assert r["display_group_id"].startswith("cs-group-")
        ev = json.loads(r["cross_source_evidence"])
        assert [e["source"] for e in ev] == ["gso", "xinghai"]
        # ticket statuses preserved VERBATIM, no cross-contamination.
        by_src = {e["source"]: e for e in ev}
        assert by_src["gso"]["ticket_status"] == "UNKNOWN"
        assert by_src["xinghai"]["ticket_status"] == "ON_SALE"
        assert by_src["gso"]["event_id"].startswith("f-")


def _read_csv(out: Path):
    return list(csv.DictReader(
        (out / "m4_s3_cross_source_display.csv").open(encoding="utf-8-sig")))


# --------------------------------------------------------------------------- #
# 01-01 exact F-id fold: already one row, never double counted
# --------------------------------------------------------------------------- #

def test_exact_fid_folded_single_row_not_double_counted(tmp_path):
    # 01-01 already collapsed to ONE CSV row (the xinghai representative); the
    # sidecar still lists gso<->xinghai as SAME_EVENT, but the gso side has no
    # CSV row -> no edge, so the single row stays single.
    rows = [_row(source="xinghai", event_id="f-0101", latest_obs_id="xobs1",
                 event_name="2027广州新年音乐会", ticket_status="ON_SALE")]
    sc = _sidecar_doc([_match("gso", "gobs1", "xinghai", "xobs1",
                              status="SAME_EVENT")])
    csvp = _write_csv(tmp_path, rows)
    scp = _write_sidecar(tmp_path, sc)
    result = fold.run(csvp, scp, tmp_path / "out")
    assert result["rows_before"] == 1
    assert result["rows_after"] == 1
    assert result["merge_groups"] == 0
    disp = _read_csv(tmp_path / "out")
    assert len(disp) == 1
    assert disp[0]["display_merged"] == "False"
    assert disp[0]["event_id"] == "f-0101"


# --------------------------------------------------------------------------- #
# 03-14 MIXED partner outside CSV: single recommendable row, no eligibility change
# --------------------------------------------------------------------------- #

def test_mixed_partner_outside_csv_keeps_single_row(tmp_path):
    # Xinghai 03-14 is MIXED (not recommendable -> absent from CSV); GSO 03-14
    # is CLASSICAL and recommendable. The sidecar still lists the pair, but the
    # xinghai side has no CSV row -> no edge -> GSO stays single.
    rows = [_row(source="gso", event_id="f-0314", latest_obs_id="gobs0314",
                 event_name="乐季音乐会 10", music_scope="CLASSICAL",
                 ticket_status="UNKNOWN")]
    sc = _sidecar_doc([_match("gso", "gobs0314", "xinghai", "xobs0314"),
                       _match("gso", "fid-other", "xinghai", "xobs_other")])
    csvp = _write_csv(tmp_path, rows)
    scp = _write_sidecar(tmp_path, sc)
    result = fold.run(csvp, scp, tmp_path / "out")
    assert result["rows_before"] == 1
    assert result["rows_after"] == 1
    assert result["merge_groups"] == 0
    disp = _read_csv(tmp_path / "out")
    assert disp[0]["display_merged"] == "False"
    assert disp[0]["music_scope"] == "CLASSICAL"   # eligibility unchanged


# --------------------------------------------------------------------------- #
# Single-source & unrelated rows passthrough (Shenzhen / negative)
# --------------------------------------------------------------------------- #

def test_single_source_and_negative_rows_pass_through(tmp_path):
    # A Shenzhen row (szso) and a negative same-slot-different-event pair that
    # is NOT in the sidecar must both pass through untouched.
    sz = _row(source="szso", event_id="f-sz", latest_obs_id="szobs1",
              event_name="深圳交响乐音乐会", city="深圳", venue="深圳音乐厅",
              ticket_status="ON_SALE", ticket_saleable="True", venue_hall="")
    neg_a = _row(source="gso", event_id="f-nega", latest_obs_id="ngoba",
                 event_name="音乐会A", ticket_status="UNKNOWN")
    neg_b = _row(source="xinghai", event_id="f-negb", latest_obs_id="ngobb",
                 event_name="音乐会B", ticket_status="ON_SALE",
                 ticket_saleable="True")
    rows = [sz, neg_a, neg_b]
    # Sidecar deliberately has no usable edge touching sz / neg_a / neg_b.
    sc = _sidecar_doc([])
    csvp = _write_csv(tmp_path, rows)
    scp = _write_sidecar(tmp_path, sc)
    result = fold.run(csvp, scp, tmp_path / "out")
    assert result["merge_groups"] == 0
    disp = _read_csv(tmp_path / "out")
    assert len(disp) == 3
    assert all(r["display_merged"] == "False" for r in disp)
    by_oid = {r["latest_obs_id"]: r for r in disp}
    assert by_oid["szobs1"]["source"] == "szso"
    assert by_oid["ngoba"]["event_id"] == "f-nega"
    assert by_oid["ngobb"]["event_id"] == "f-negb"


def test_negative_same_slot_pair_present_in_csv_but_not_in_sidecar_not_merged(tmp_path):
    # Two genuinely different events on the same date/venue/time are both in the
    # CSV, but the matcher did NOT make them a candidate -> the sidecar has no
    # edge -> they must stay as two display rows.
    a = _row(source="gso", event_id="f-a", latest_obs_id="oa",
             event_name="音乐会A", ticket_status="UNKNOWN")
    b = _row(source="xinghai", event_id="f-b", latest_obs_id="ob",
             event_name="音乐会B", ticket_status="ON_SALE",
             ticket_saleable="True")
    rows = [a, b]
    # sidecar has matches, but NONE between oa/ob (a different pair).
    sc = _sidecar_doc([_match("szso", "zz", "szyyt", "yy")])
    csvp = _write_csv(tmp_path, rows)
    scp = _write_sidecar(tmp_path, sc)
    result = fold.run(csvp, scp, tmp_path / "out")
    assert result["rows_after"] == 2
    assert result["merge_groups"] == 0
    disp = _read_csv(tmp_path / "out")
    assert len(disp) == 2 and all(r["display_merged"] == "False" for r in disp)


# --------------------------------------------------------------------------- #
# Fallback: no / invalid sidecar -> passthrough (never guess)
# --------------------------------------------------------------------------- #

def test_no_sidecar_is_passthrough(tmp_path):
    rows = [_row(event_id="f-a", latest_obs_id="oa"),
            _row(source="xinghai", event_id="f-b", latest_obs_id="ob",
                 ticket_status="ON_SALE", ticket_saleable="True")]
    csvp = _write_csv(tmp_path, rows)
    result = fold.run(csvp, None, tmp_path / "out")
    assert result["dedup_applied"] is False
    assert result["rows_before"] == result["rows_after"] == 2
    assert result["merge_groups"] == 0
    disp = _read_csv(tmp_path / "out")
    assert len(disp) == 2


def test_missing_sidecar_path_is_passthrough(tmp_path):
    rows = [_row(event_id="f-a", latest_obs_id="oa")]
    csvp = _write_csv(tmp_path, rows)
    result = fold.run(csvp, tmp_path / "nope.json", tmp_path / "out")
    assert result["dedup_applied"] is False
    assert result["rows_after"] == 1
    assert "not found" in (result.get("sidecar_detail") or "")


def test_wrong_schema_sidecar_is_passthrough(tmp_path):
    rows = [_row(event_id="f-a", latest_obs_id="oa"),
            _row(source="xinghai", event_id="f-b", latest_obs_id="ob")]
    csvp = _write_csv(tmp_path, rows)
    scp = _write_sidecar(tmp_path, {"schema": "other", "matches": []})
    result = fold.run(csvp, scp, tmp_path / "out")
    assert result["dedup_applied"] is False
    assert result["rows_after"] == 2


# --------------------------------------------------------------------------- #
# Version gate (post-implementation-review fix): only the recognised
# MATCHING_RULE_VERSION folds; missing / unknown / illegal versions passthrough
# --------------------------------------------------------------------------- #

def test_recognised_version_still_folds(tmp_path):
    """The explicitly recognised version folds the duplicate pair as before."""
    g, x = _gso_xh_pair("2026-12-18", "go", "xo")
    csvp = _write_csv(tmp_path, [g, x])
    scp = _write_sidecar(tmp_path, _sidecar_doc([
        _match("gso", "go", "xinghai", "xo")]))
    result = fold.run(csvp, scp, tmp_path / "out")
    assert result["dedup_applied"] is True
    assert result["rows_after"] == 1
    assert result["rule_version"] == fold.MATCHING_RULE_VERSION


def test_unknown_rule_version_is_passthrough(tmp_path):
    """A sidecar whose rule_version is not the recognised version is rejected:
    the fold is NOT applied (never fold on an unknown rule)."""
    g, x = _gso_xh_pair("2026-12-18", "go", "xo")
    csvp = _write_csv(tmp_path, [g, x])
    scp = _write_sidecar(tmp_path, _sidecar_doc(
        [_match("gso", "go", "xinghai", "xo")],
        rule_version="9.9.9-future"))
    result = fold.run(csvp, scp, tmp_path / "out")
    assert result["dedup_applied"] is False
    assert result["rows_after"] == 2
    assert result["merge_groups"] == 0
    assert result["used_matches"] == 0
    assert fold.MATCHING_RULE_VERSION in (result.get("sidecar_detail") or "")


def test_missing_rule_version_is_passthrough(tmp_path):
    """Missing rule_version -> passthrough (original rows, no fold)."""
    g, x = _gso_xh_pair("2026-12-18", "go", "xo")
    csvp = _write_csv(tmp_path, [g, x])
    doc = {"schema": "cross_source_matches", "matches": [
        _match("gso", "go", "xinghai", "xo")]}   # no rule_version key
    scp = _write_sidecar(tmp_path, doc)
    result = fold.run(csvp, scp, tmp_path / "out")
    assert result["dedup_applied"] is False
    assert result["rows_after"] == 2


def test_non_string_rule_version_is_passthrough(tmp_path):
    """An illegal (non-string) rule_version -> passthrough."""
    g, x = _gso_xh_pair("2026-12-18", "go", "xo")
    csvp = _write_csv(tmp_path, [g, x])
    scp = _write_sidecar(tmp_path, {"schema": "cross_source_matches",
                                    "rule_version": 12345,
                                    "matches": [_match("gso", "go", "xinghai",
                                                       "xo")]})
    result = fold.run(csvp, scp, tmp_path / "out")
    assert result["dedup_applied"] is False
    assert result["rows_after"] == 2


# --------------------------------------------------------------------------- #
# Robustness: transitive chain, and output column preservation
# --------------------------------------------------------------------------- #

def test_transitive_chain_folds_to_one_group(tmp_path):
    # A~B and B~C edges -> one display group of 3, not 2.
    a = _row(source="srcA", event_id="f-a", latest_obs_id="oa", event_name="X")
    b = _row(source="srcB", event_id="f-b", latest_obs_id="ob", event_name="Y",
             ticket_status="ON_SALE", ticket_saleable="True")
    c = _row(source="srcC", event_id="f-c", latest_obs_id="oc", event_name="Z")
    rows = [a, b, c]
    sc = _sidecar_doc([
        _match("srcA", "oa", "srcB", "ob"),
        _match("srcB", "ob", "srcC", "oc"),
    ])
    csvp = _write_csv(tmp_path, rows)
    scp = _write_sidecar(tmp_path, sc)
    result = fold.run(csvp, scp, tmp_path / "out")
    assert result["rows_after"] == 1
    assert result["merge_groups"] == 1
    assert result["merged_duplicates"] == 2
    disp = _read_csv(tmp_path / "out")
    assert len(disp) == 1
    ev = json.loads(disp[0]["cross_source_evidence"])
    assert len(ev) == 3


def test_display_rows_preserve_all_original_columns(tmp_path):
    g, x = _gso_xh_pair("2026-12-18", "go", "xo")
    csvp = _write_csv(tmp_path, [g, x])
    scp = _write_sidecar(tmp_path, _sidecar_doc([
        _match("gso", "go", "xinghai", "xo")]))
    result = fold.run(csvp, scp, tmp_path / "out")
    disp = _read_csv(tmp_path / "out")
    merged = [r for r in disp if r["display_merged"] == "True"][0]
    # every original field present with a value
    for k in BASE_FIELDS:
        assert k in merged
    # plus the 3 new display fields
    for k in ("display_group_id", "display_merged", "cross_source_evidence"):
        assert k in merged


def test_eligibility_flag_never_changes_in_fold(tmp_path):
    # is_recommendable / music_scope on the representative are untouched by fold.
    g, x = _gso_xh_pair("2026-12-18", "go", "xo")
    csvp = _write_csv(tmp_path, [g, x])
    scp = _write_sidecar(tmp_path, _sidecar_doc([
        _match("gso", "go", "xinghai", "xo")]))
    fold.run(csvp, scp, tmp_path / "out")
    disp = _read_csv(tmp_path / "out")
    merged = [r for r in disp if r["display_merged"] == "True"][0]
    assert merged["is_recommendable"] == "1"
    assert merged["music_scope"] == "CLASSICAL"
