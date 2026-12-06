"""M7_GZ — integration of the cross-source display-dedup into the formal M4
read chain (``scripts/read_m4_s3_cross_source_current``).

The formal read entrypoint is the frozen ``read_m4_s3_current.read_current``;
this integration WRAPS it (never modifies it) and applies the M7 display fold
with a fallback to the original rows when the sidecar is absent/invalid.

Scope / guarantees (task §五): never modifies Frozen / Event / Observation /
identity / dedup / recommendation eligibility / ticket rules / F-id / P-id /
adapters; never merges/deletes an Event or Observation; never touches
current_run / publishes; never guesses a match relationship.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "chordin_event_crawler"))

# Load the wrapper (plain script module, like the frozen consumer tests do).
_spec = importlib.util.spec_from_file_location(
    "read_m4_s3_cross_source_current",
    ROOT / "scripts" / "read_m4_s3_cross_source_current.py")
rwd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rwd)

from read_m4_s3_current import read_current  # noqa: E402

CSV_COLS = [
    "source", "evidence_level", "event_id", "event_date", "event_time", "city",
    "venue", "event_name", "music_scope", "data_status", "ticket_status",
    "program", "performers", "is_recommendable", "latest_obs_id",
    "recommendation_status", "review_reason", "ticket_label", "ticket_saleable",
    "source_url", "ticket_price", "venue_hall",
]


def base_row(**over):
    row = {
        "source": "szso", "evidence_level": "REAL_RUNTIME", "event_id": "F1",
        "event_date": "2026-12-18", "event_time": "20:00", "city": "深圳",
        "venue": "深圳音乐厅", "event_name": "深圳交响音乐会",
        "music_scope": "CLASSICAL", "data_status": "VERIFIED",
        "ticket_status": "UNKNOWN", "program": "贝多芬第五交响曲",
        "performers": "深圳交响乐团", "is_recommendable": "1",
        "latest_obs_id": "run1:0", "recommendation_status": "INCLUDED",
        "review_reason": "", "ticket_label": "票务未知",
        "ticket_saleable": "False", "source_url": "https://sz/1",
        "ticket_price": "￥380", "venue_hall": "交响乐厅",
    }
    row.update(over)
    return row


def _gso_xh_pair(date, obs_g, obs_x, xh_label, xh_status="ON_SALE",
                 xh_price="¥80–380", gso_price="￥380"):
    g = base_row(source="gso", event_id=f"f-{date}-g", latest_obs_id=obs_g,
                 event_name="乐季音乐会", city="广州", venue="星海音乐厅",
                 ticket_status="UNKNOWN", ticket_saleable="False",
                 ticket_price=gso_price, venue_hall="交响乐厅", program="")
    x = base_row(source="xinghai", event_id=f"f-{date}-x", latest_obs_id=obs_x,
                 event_name=xh_label, city="广州", venue="星海音乐厅",
                 ticket_status=xh_status,
                 ticket_saleable="True" if xh_status == "ON_SALE" else "False",
                 ticket_label="来源报告可售" if xh_status == "ON_SALE" else "票务未知",
                 ticket_price=xh_price, venue_hall="交响乐演奏大厅",
                 program="拉威尔 幻想交响曲")
    return g, x


def _match(source_a, obs_a, source_b, obs_b, **kw):
    base = {
        "match_id": f"cs:{obs_a}:{obs_b}", "match_status": "POSSIBLE_MATCH",
        "rule_version": "1.1.0-provisional",
        "left": {"source": source_a, "obs_id": obs_a, "event_id": f"e-{obs_a}",
                 "run_id": "r", "source_url": f"https://x/{obs_a}"},
        "right": {"source": source_b, "obs_id": obs_b, "event_id": f"e-{obs_b}",
                  "run_id": "r", "source_url": f"https://x/{obs_b}"},
    }
    base.update(kw)
    return base


def write_delivery(tmp_path, rows, *, sidecar=None, sidecar_schema_ok=True,
                   delivery_id="d1", bad_pointer=False,
                   sidecar_rule_version=None):
    """Build a minimal-but-consistent delivery root and return it.

    ``sidecar`` — list of match dicts to write at the conventional in-archive
    path (``M4_S3_RUNS/<delivery_id>/cross_source_matches.json``). If None, no
    sidecar file is written. ``sidecar_schema_ok=False`` writes a wrong-schema
    doc to exercise the invalid-sidecar fallback.
    ``sidecar_rule_version`` — optional override so tests can write a
    schema-valid sidecar carrying a non-recognised (or missing) rule_version and
    verify the strict version gate falls back to passthrough."""
    root = tmp_path / "proj"
    archive = root / "M4_S3_RUNS" / delivery_id
    current = root / "M4_S3_CURRENT"
    archive.mkdir(parents=True, exist_ok=True)
    current.mkdir(parents=True, exist_ok=True)

    csv_path = archive / "m4_s3_recommendations.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_COLS)
        w.writeheader()
        w.writerows({k: row.get(k, "") for k in CSV_COLS} for row in rows)

    inc_sale = sum(1 for r in rows
                   if r["recommendation_status"] == "INCLUDED"
                   and r["ticket_saleable"] == "True")
    manifest = {
        "inputs": [], "run_id_conflicts": {}, "cross_source_fid_groups": 1,
        "local_today": "2026-12-03", "rebuild": "PASS",
        "counts": {"runs_rebuilt": 2, "observations": len(rows),
                   "events_projected": len(rows),
                   "recommendable_rows": len(rows)},
        "status_counts": {}, "on_sale_subset_count": inc_sale, "warnings": [],
    }
    (archive / "m4_s3_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

    if sidecar is not None:
        if not sidecar_schema_ok:
            doc = {"schema": "not_cross_source_matches", "rule_version": "x",
                   "matches": []}
        else:
            doc = {"schema": "cross_source_matches", "matches": sidecar}
            if sidecar_rule_version is not None:
                # explicit override (may be a non-string -> keep verbatim)
                doc["rule_version"] = sidecar_rule_version
            else:
                doc["rule_version"] = "1.1.0-provisional"
        (archive / "cross_source_matches.json").write_text(
            json.dumps(doc, ensure_ascii=False), encoding="utf-8")

    ptr = {
        "delivery_id": delivery_id,
        "generated_at": "2026-12-03T00:00:00+08:00",
        "local_today": "2026-12-03", "window_days": 30,
        "csv_path": f"M4_S3_RUNS/{delivery_id}/m4_s3_recommendations.csv",
        "manifest_path": f"M4_S3_RUNS/{delivery_id}/m4_s3_manifest.json",
        "inputs_dir": f"M4_S3_RUNS/{delivery_id}/inputs",
    }
    if not bad_pointer:
        (current / "current_run.json").write_text(
            json.dumps(ptr, ensure_ascii=False), encoding="utf-8")
    return root


# --------------------------------------------------------------------------- #
# Core integration: valid sidecar folds the 14 duplicates in the formal chain
# --------------------------------------------------------------------------- #

def test_valid_sidecar_folds_14_duplicates_through_formal_read(tmp_path):
    dates = [f"2026-12-{d:02d}" for d in range(1, 15)]
    rows, matches = [], []
    for i, d in enumerate(dates):
        g, x = _gso_xh_pair(d, f"g-{i}", f"x-{i}", f"主题{i}")
        rows += [g, x]
        matches.append(_match("gso", f"g-{i}", "xinghai", f"x-{i}"))
    root = write_delivery(tmp_path, rows, sidecar=matches)

    res = rwd.read_current_display(root)
    assert res["status"] == "OK"
    assert res["cross_source_dedup"]["applied"] is True
    assert res["cross_source_dedup"]["rows_before"] == 28
    assert res["cross_source_dedup"]["rows_after"] == 14
    assert res["cross_source_dedup"]["merge_groups"] == 14
    # authoritative counts preserved verbatim (projection = 28 rows)
    assert res["counts"]["rows"] == 28
    # display view = 14 (each duplicate shown once), representative xinghai
    assert len(res["rows"]) == 14
    assert all(r["display_merged"] == "True" for r in res["rows"])
    assert all(r["source"] == "xinghai" for r in res["rows"])
    assert all(r["ticket_status"] == "ON_SALE" for r in res["rows"])


def test_authoritative_counts_and_manifest_passed_through_verbatim(tmp_path):
    g, x = _gso_xh_pair("2026-12-18", "g0", "x0", "主题")
    root = write_delivery(tmp_path, [g, x], sidecar=[
        _match("gso", "g0", "xinghai", "x0")])
    res = rwd.read_current_display(root)
    assert res["manifest"]["rebuild"] == "PASS"
    assert res["manifest"]["counts"]["recommendable_rows"] == 2
    assert res["counts"]["rows"] == 2          # authoritative, not the display
    assert res["counts"]["pipeline_on_sale"] == 1
    # display view folded to one
    assert len(res["rows"]) == 1


# --------------------------------------------------------------------------- #
# Fallback: no / invalid sidecar -> original rows, and never a guess
# --------------------------------------------------------------------------- #

def test_fallback_when_sidecar_absent(tmp_path):
    rows = [base_row(), base_row(source="xinghai", event_id="F2",
                                 latest_obs_id="r:1", ticket_status="ON_SALE",
                                 ticket_saleable="True",
                                 ticket_label="来源报告可售")]
    root = write_delivery(tmp_path, rows, sidecar=None)  # no sidecar written
    res = rwd.read_current_display(root)
    assert res["status"] == "OK"
    assert res["cross_source_dedup"]["applied"] is False
    assert res["cross_source_dedup"]["rows_after"] == 2
    assert len(res["rows"]) == 2
    assert all(r.get("display_merged", "False") == "False" for r in res["rows"])


def test_fallback_when_sidecar_invalid_schema(tmp_path):
    rows = [base_row(), base_row(source="xinghai", event_id="F2",
                                 latest_obs_id="r:1")]
    root = write_delivery(tmp_path, rows, sidecar=[], sidecar_schema_ok=False)
    res = rwd.read_current_display(root)
    assert res["status"] == "OK"
    assert res["cross_source_dedup"]["applied"] is False
    assert res["cross_source_dedup"]["sidecar_detail"]
    assert len(res["rows"]) == 2


def test_formal_read_error_is_propagated_not_folded(tmp_path):
    rows = [base_row()]
    root = write_delivery(tmp_path, rows, sidecar=[], bad_pointer=True)
    res = rwd.read_current_display(root)
    assert res["status"] == "ERROR_POINTER_MISSING"
    assert "rows" not in res
    assert res["cross_source_dedup"]["applied"] is False
    assert res["cross_source_dedup"]["formal_status"] == "ERROR_POINTER_MISSING"


# --------------------------------------------------------------------------- #
# Version gate in the formal chain (post-implementation-review fix): only the
# recognised MATCHING_RULE_VERSION folds; unknown / missing versions fall back
# to the original rows and are never applied.
# --------------------------------------------------------------------------- #

def test_unknown_rule_version_sidecar_falls_back_when_delivery_bound(tmp_path):
    """A schema-valid sidecar at the CURRENT delivery's archive path but with a
    non-recognised rule_version must NOT fold — the display view is the original
    rows (never fold on an unknown rule)."""
    g, x = _gso_xh_pair("2026-12-18", "g0", "x0", "主题")
    root = write_delivery(tmp_path, [g, x], sidecar=[
        _match("gso", "g0", "xinghai", "x0")],
        sidecar_rule_version="9.9.9-future")
    res = rwd.read_current_display(root)
    assert res["status"] == "OK"
    d = res["cross_source_dedup"]
    assert d["applied"] is False
    assert d["rule_version"] is None
    assert "rule_version" in (d["sidecar_detail"] or "")
    assert len(res["rows"]) == 2
    assert all(r.get("display_merged", "False") == "False" for r in res["rows"])


def test_missing_rule_version_sidecar_falls_back(tmp_path):
    """A schema-valid sidecar with no rule_version key -> passthrough (no fold)."""
    g, x = _gso_xh_pair("2026-12-18", "g0", "x0", "主题")
    root = write_delivery(tmp_path, [g, x], sidecar=[
        _match("gso", "g0", "xinghai", "x0")],
        sidecar_rule_version=None)   # sidecar_rule_version=None -> version added
    # rewrite the sidecar WITHOUT a rule_version key (the helper adds a default,
    # so overwrite here to the exact missing-version shape).
    doc = {"schema": "cross_source_matches",
           "matches": [_match("gso", "g0", "xinghai", "x0")]}
    (root / "M4_S3_RUNS" / "d1" / "cross_source_matches.json").write_text(
        json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    res = rwd.read_current_display(root)
    d = res["cross_source_dedup"]
    assert d["applied"] is False
    assert len(res["rows"]) == 2
    assert all(r.get("display_merged", "False") == "False" for r in res["rows"])


def test_recognised_version_sidecar_still_folds_through_chain(tmp_path):
    """The recognised version applied at the in-archive path folds the pair."""
    g, x = _gso_xh_pair("2026-12-18", "g0", "x0", "主题")
    root = write_delivery(tmp_path, [g, x], sidecar=[
        _match("gso", "g0", "xinghai", "x0")])          # default 1.1.0-provisional
    res = rwd.read_current_display(root)
    assert res["cross_source_dedup"]["applied"] is True
    assert res["cross_source_dedup"]["rows_after"] == 1
    assert len(res["rows"]) == 1


# --------------------------------------------------------------------------- #
# No spread of price/ticket/program across sources
# --------------------------------------------------------------------------- #

def test_no_price_ticket_propagation_across_members(tmp_path):
    g, x = _gso_xh_pair("2026-12-18", "g0", "x0", "主题",
                        xh_status="ON_SALE", xh_price="¥80–380",
                        gso_price="￥380/280/180/80")
    root = write_delivery(tmp_path, [g, x], sidecar=[
        _match("gso", "g0", "xinghai", "x0")])
    res = rwd.read_current_display(root)
    row = res["rows"][0]
    ev = json.loads(row["cross_source_evidence"])
    by = {e["source"]: e for e in ev}
    # representative carries xinghai's OWN values only.
    assert row["source"] == "xinghai"
    assert row["ticket_status"] == "ON_SALE"
    assert row["ticket_price"] == by["xinghai"]["ticket_price"]
    # gso member keeps gso UNKNOWN + gso price verbatim (no contamination).
    assert by["gso"]["ticket_status"] == "UNKNOWN"
    assert by["gso"]["ticket_price"] == "￥380/280/180/80"
    # each member's identity retained.
    assert by["gso"]["event_id"] == g["event_id"]
    assert by["xinghai"]["event_id"] == x["event_id"]


# --------------------------------------------------------------------------- #
# Special cases through the integration chain
# --------------------------------------------------------------------------- #

def test_mixed_partner_outside_csv_is_not_folded(tmp_path):
    # Xinghai partner is MIXED -> not recommendable -> absent from CSV; GSO stays
    # single; no eligibility change via integration.
    g = base_row(source="gso", event_id="f-0314", latest_obs_id="g0314",
                 event_name="乐季会场 10", city="广州", venue="星海音乐厅",
                 music_scope="CLASSICAL", ticket_status="UNKNOWN")
    root = write_delivery(tmp_path, [g], sidecar=[
        _match("gso", "g0314", "xinghai", "x0314"),
        _match("gso", "g0314", "xinghai", "x0314b")])
    res = rwd.read_current_display(root)
    assert len(res["rows"]) == 1
    assert res["rows"][0]["display_merged"] == "False"
    assert res["rows"][0]["music_scope"] == "CLASSICAL"


def test_exact_fid_folded_single_row_not_double_counted(tmp_path):
    # 01-01 already collapsed to ONE CSV row; sidecar SAME_EVENT pair's gso side
    # has no CSV row -> stays single, not double counted.
    rows = [base_row(source="xinghai", event_id="f-0101", latest_obs_id="x1",
                     event_name="2027广州新年音乐会", city="广州",
                     venue="星海音乐厅", ticket_status="ON_SALE",
                     ticket_saleable="True", ticket_label="来源报告可售")]
    root = write_delivery(tmp_path, rows, sidecar=[
        _match("gso", "g1", "xinghai", "x1", match_status="SAME_EVENT")])
    res = rwd.read_current_display(root)
    assert len(res["rows"]) == 1
    assert res["rows"][0]["display_merged"] == "False"
    assert res["cross_source_dedup"]["merge_groups"] == 0


def test_shenzhen_rows_pass_through_unchanged(tmp_path):
    # A single-source Shenzhen event plus a GSO×Xinghai pair: the fold touches
    # ONLY the pair; the Shenzhen row passes through untouched.
    sz = base_row(source="szso", event_id="f-sz", latest_obs_id="szobs",
                  event_name="深圳交响音乐会", city="深圳", venue="深圳音乐厅",
                  ticket_status="ON_SALE", ticket_saleable="True",
                  ticket_label="来源报告可售", program="贝多芬第五")
    g, x = _gso_xh_pair("2026-12-18", "g0", "x0", "主题")
    rows = [sz, g, x]
    root = write_delivery(tmp_path, rows, sidecar=[
        _match("gso", "g0", "xinghai", "x0")])
    res = rwd.read_current_display(root)
    assert len(res["rows"]) == 2                 # sz + 1 folded pair
    assert res["cross_source_dedup"]["merge_groups"] == 1
    merged = [r for r in res["rows"] if r["display_merged"] == "True"]
    assert len(merged) == 1 and merged[0]["source"] == "xinghai"
    sz_disp = [r for r in res["rows"] if r["source"] == "szso"][0]
    assert sz_disp["display_merged"] == "False"
    assert sz_disp["event_id"] == "f-sz"


# --------------------------------------------------------------------------- #
# Existing consumer compatibility: the frozen read is never modified
# --------------------------------------------------------------------------- #

def test_frozen_consumer_untouched_and_compatible(tmp_path):
    # The wrapper calls the frozen read internally; the frozen consumer path
    # itself still returns the authoritative 2 rows (no display columns).
    g, x = _gso_xh_pair("2026-12-18", "g0", "x0", "主题")
    root = write_delivery(tmp_path, [g, x], sidecar=[
        _match("gso", "g0", "xinghai", "x0")])
    # frozen consumer (unchanged) -> 2 authoritative rows, original columns only.
    frozen = read_current(root)
    assert frozen["status"] == "OK"
    assert len(frozen["rows"]) == 2
    assert "display_merged" not in frozen["rows"][0]
    # wrapper view additionally folds to 1.
    wrapped = rwd.read_current_display(root)
    assert len(wrapped["rows"]) == 1


def test_cli_exits_zero(tmp_path, capsys):
    root = write_delivery(tmp_path, [base_row()])
    import contextlib
    import io
    import runpy  # reuse main() directly to avoid subprocess encoding issues
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = rwd.main(["--root", str(root)])
    assert code == 0
    out = buf.getvalue()
    import json as _j
    parsed = _j.loads(out)
    assert parsed["status"] == "OK"


# --------------------------------------------------------------------------- #
# M7 post-implementation review — Task 1: sidecar ↔ delivery binding
# --------------------------------------------------------------------------- #

def test_default_sidecar_path_is_bound_to_current_delivery_id(tmp_path):
    """The sidecar is resolved at the CURRENT delivery's archive path, so a
    sidecar placed under ANOTHER delivery_id is never consumed by default.

    ``write_delivery`` writes the sidecar at ``M4_S3_RUNS/<delivery_id>/``.
    Here the current delivery is ``d1`` (empty — no sidecar), while a stale
    delivery ``d0`` carries a valid sidecar. Default resolution must look only
    at ``d1`` -> sidecar not found -> passthrough (no cross-delivery leak)."""
    g, x = _gso_xh_pair("2026-12-18", "g0", "x0", "主题")
    # current delivery d1: rows present, NO sidecar written.
    root = write_delivery(tmp_path, [g, x], sidecar=None, delivery_id="d1")
    # stale delivery d0: write its own archive dir with a valid sidecar edge.
    stale_archive = root / "M4_S3_RUNS" / "d0"
    stale_archive.mkdir(parents=True, exist_ok=True)
    (stale_archive / "cross_source_matches.json").write_text(
        json.dumps({"schema": "cross_source_matches",
                    "rule_version": "1.1.0-provisional",
                    "matches": [_match("gso", "g0", "xinghai", "x0")]},
                   ensure_ascii=False), encoding="utf-8")
    # delivery_id d1 -> default sidecar path is d1 = absent -> passthrough.
    res = rwd.read_current_display(root)
    assert res["delivery_id"] == "d1"
    assert res["status"] == "OK"
    assert res["cross_source_dedup"]["applied"] is False
    assert len(res["rows"]) == 2               # original rows, no mis-fold


def test_stale_sidecar_members_absent_from_csv_are_complete_passthrough(tmp_path):
    """Post-implementation review Task 1 item 5: a sidecar whose match members
    are NOT present in the current recommendation CSV (e.g. built from another
    delivery's runs) must degrade to a full passthrough — never mis-fold.

    The fold's ``(source, obs_id)`` membership self-guard is the semantic
    binding: stale run-scoped obs_ids are not keys of the current CSV, so no
    edge forms; ``rows`` stay identical to the authoritative projection."""
    g0, x0 = _gso_xh_pair("2026-12-18", "g-cur0", "x-cur0", "主题")
    # sidecar references DIFFERENT obs_ids (a different/stale delivery).
    stale = [_match("gso", "stale-g-1", "xinghai", "stale-x-1")]
    root = write_delivery(tmp_path, [g0, x0], sidecar=stale)
    res = rwd.read_current_display(root)
    assert res["status"] == "OK"
    d = res["cross_source_dedup"]
    # sidecar is schema-valid so it is "applied", but no member matches -> no fold.
    assert d["applied"] is True
    assert d["rows_before"] == 2
    assert d["rows_after"] == 2
    assert d["merge_groups"] == 0
    assert d["used_matches"] == 0
    assert len(res["rows"]) == 2
    assert all(r["display_merged"] == "False" for r in res["rows"])
    # no F-id/identity change; both original rows survive intact.
    assert {r["event_id"] for r in res["rows"]} == {
        g0["event_id"], x0["event_id"]}


def test_explicit_sidecar_wrong_delivery_degrades_safely_not_misfolds(tmp_path):
    """Post-implementation review Task 1 item 2/3: an explicit --sidecar that
    does not correspond to the current delivery is accepted only insofar as the
    fold's membership self-guard keeps it safe — members that are absent from
    the current CSV never fold, so a wrong/stale sidecar cannot corrupt the
    display view."""
    # current CSV rows use obs "g-new"/"x-new".
    g, x = _gso_xh_pair("2026-12-18", "g-new", "x-new", "主题",
                        xh_status="ON_SALE")
    root = write_delivery(tmp_path, [g, x], sidecar=None)  # no archive sidecar
    # explicit sidecar from a DIFFERENT delivery (obs ids not in CSV).
    explicit = tmp_path / "stale_sidecar.json"
    explicit.write_text(json.dumps({
        "schema": "cross_source_matches", "rule_version": "1.1.0-provisional",
        "matches": [_match("gso", "g-other", "xinghai", "x-other")]},
        ensure_ascii=False), encoding="utf-8")
    res = rwd.read_current_display(root, sidecar=explicit)
    assert res["status"] == "OK"
    assert res["cross_source_dedup"]["applied"] is True
    assert res["cross_source_dedup"]["rows_after"] == 2
    assert len(res["rows"]) == 2
    assert all(r["display_merged"] == "False" for r in res["rows"])
