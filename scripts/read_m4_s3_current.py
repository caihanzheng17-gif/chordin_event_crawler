#!/usr/bin/env python3
"""M4-S4-S2-S2 — minimal read-only consumer of the current M4-S3 recommendations.

Reads the pointer published by ``publish_m4_s3_current.py`` (M4-S4-S1) and the
archived manifest + CSV it points to, returning a structured result.

READ-ONLY: this script never writes files, never calls ``run()`` / rebuild /
recommendation filter, never touches SQLite.

This consumer does NOT re-run the recommendation pipeline and does NOT recompute
recommendation eligibility. It only:
  1. reads ``<root>/M4_S3_CURRENT/current_run.json``;
  2. validates the pointer's relative paths stay inside ``<root>/M4_S3_RUNS/
     <delivery_id>/`` (rejecting absolute / ``..`` / cross-delivery / symlink
     escapes);
  3. reads the archived manifest and CSV;
  4. applies the strict three-step consistency check defined in the accepted
     design (field consistency -> row count -> INCLUDED&saleable subset).

Error states and exit codes follow M4_S4_S2_S1_READ_CONSUMPTION_DESIGN.md §五.

Design authority: M4-S4-S2-S1 (ACCEPTED) + task M4-S4-S2-S2. Frozen objects
are not modified.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

# --- Paths relative to THIS file (stable, CWD-independent). -----------------
# This script lives at <project_root>/scripts/, so parents[1] == project root.
ROOT = Path(__file__).resolve().parents[1]

CURRENT_DIR_NAME = "M4_S3_CURRENT"
RUNS_DIR_NAME = "M4_S3_RUNS"
POINTER_NAME = "current_run.json"
CSV_NAME = "m4_s3_recommendations.csv"
MANIFEST_NAME = "m4_s3_manifest.json"

# The 19 columns the recommendation CSV is guaranteed to carry (design §7.1).
REQUIRED_COLUMNS = [
    "source", "evidence_level", "event_id", "event_date", "event_time", "city",
    "venue", "event_name", "music_scope", "data_status", "ticket_status",
    "program", "performers", "is_recommendable", "latest_obs_id",
    "recommendation_status", "review_reason", "ticket_label", "ticket_saleable",
]

# Strict string -> bool map for CSV `ticket_saleable` (design §6.1(a)).
# bool(string) is deliberately NOT used (bool("False") == True is a bug).
_TICKET_BOOL = {"True": True, "False": False}

# Exit codes by status (design §五). 0 = OK.
_EXIT_CODES = {
    "OK": 0,
    "ERROR_POINTER_MISSING": 2,
    "ERROR_POINTER_INVALID_JSON": 3,
    "ERROR_POINTER_ESCAPE": 4,
    "ERROR_MANIFEST_MISSING": 5,
    "ERROR_MANIFEST_NOT_PASS": 6,
    "ERROR_MANIFEST_INVALID": 7,
    "ERROR_CSV_MISSING": 8,
    "ERROR_CSV_INVALID": 9,
    "ERROR_INCONSISTENT": 10,
}


class _Escape(Exception):
    """Internal signal: a pointer path violated the path-safety rules."""


def _fail(status: str, root: Path, detail: str) -> dict:
    """Build a structured error result (never carries a false-normal body)."""
    return {"status": status, "root": str(root), "detail": detail}


def _is_absolute(text: str) -> bool:
    """True for POSIX (/) or Windows (drive / UNC) absolute paths."""
    if not text:
        return False
    return os.path.isabs(text) or Path(text).is_absolute()


def _arch_expect_segments(root: Path, pointer: dict, key: str):
    """Return resolved target of pointer[key], enforcing all §四 rules.

    Raises _Escape on any violation so the caller maps it to
    ERROR_POINTER_ESCAPE without reading the target.
    """
    raw = pointer.get(key)
    if not isinstance(raw, str) or not raw:
        raise _Escape(f"{key} missing/empty in pointer")
    # §四 rule 0: must be a relative path.
    if _is_absolute(raw):
        raise _Escape(f"{key} is an absolute path: {raw!r}")
    parts = Path(raw).parts
    # Second segment must be M4_S3_RUNS; third must equal delivery_id.
    # Normalized shape: M4_S3_RUNS/<delivery_id>/<rest...>
    if len(parts) < 3 or parts[0] != RUNS_DIR_NAME:
        raise _Escape(f"{key} outside {RUNS_DIR_NAME}: {raw!r}")
    if parts[1] != pointer.get("delivery_id"):
        raise _Escape(f"{key} second segment {parts[1]!r} != delivery_id "
                      f"{pointer.get('delivery_id')!r}")

    # resolve() normalises `..` AND follows symlinks to their real target, so a
    # symlink pointing outside the archive is caught here as an escape.
    root_p = Path(root)
    scope = (root_p / RUNS_DIR_NAME).resolve()
    allowed = (root_p / RUNS_DIR_NAME / parts[1]).resolve()
    target = (root_p / raw).resolve()
    if not (target.is_relative_to(scope) and target.is_relative_to(allowed)):
        raise _Escape(f"{key} resolves outside archive dir: {target}")
    return target


def _check_manifest_keys(manifest: dict) -> str | None:
    """Return an ERROR_* status if manifest lacks required fields, else None."""
    if not isinstance(manifest, dict):
        return "ERROR_MANIFEST_INVALID"
    for key in ("rebuild", "local_today", "counts", "status_counts",
                "on_sale_subset_count"):
        if key not in manifest:
            return "ERROR_MANIFEST_INVALID"
    counts = manifest["counts"]
    if not isinstance(counts, dict) or "recommendable_rows" not in counts:
        return "ERROR_MANIFEST_INVALID"
    for val in (manifest["on_sale_subset_count"], counts["recommendable_rows"]):
        if not isinstance(val, int):
            return "ERROR_MANIFEST_INVALID"
    if not isinstance(manifest["status_counts"], dict):
        return "ERROR_MANIFEST_INVALID"
    return None


def read_current(root: Path | None = None) -> dict:
    """Read the current M4-S3 recommendations delivery and return a dict.

    Args:
        root: project root (defaults to the module's project ROOT). Overridable
            so tests can point at an isolated tmp root.

    Returns:
        A structured dict (design §三). On success ``status == "OK"`` and the
        ``rows`` list is complete; otherwise an error status and never a
        false-normal body.
    """
    root = Path(root) if root is not None else ROOT
    pointer_path = root / CURRENT_DIR_NAME / POINTER_NAME

    # --- Step: pointer existence. ------------------------------------------
    if not pointer_path.is_file():
        return _fail("ERROR_POINTER_MISSING", root,
                     f"pointer not found: {pointer_path}")

    # --- Step: pointer JSON validity. --------------------------------------
    try:
        pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return _fail("ERROR_POINTER_INVALID_JSON", root,
                     f"pointer unreadable/invalid JSON: {exc}")
    if not isinstance(pointer, dict):
        return _fail("ERROR_POINTER_INVALID_JSON", root, "pointer is not an object")
    for key in ("delivery_id", "csv_path", "manifest_path"):
        if key not in pointer:
            return _fail("ERROR_POINTER_INVALID_JSON", root,
                         f"pointer missing required field: {key}")
    delivery_id = pointer["delivery_id"]

    # --- Step: path safety (design §四). ------------------------------------
    try:
        manifest_target = _arch_expect_segments(root, pointer, "manifest_path")
        csv_target = _arch_expect_segments(root, pointer, "csv_path")
        # inputs_dir: existence + in-scope check only; contents never read.
        if pointer.get("inputs_dir"):
            _arch_expect_segments(root, pointer, "inputs_dir")
    except _Escape as exc:
        return _fail("ERROR_POINTER_ESCAPE", root, str(exc))

    # --- Step: manifest existence. ------------------------------------------
    if not manifest_target.is_file():
        return _fail("ERROR_MANIFEST_MISSING", root,
                     f"manifest not found: {manifest_target}")

    # --- Step: manifest JSON + key fields (before rebuild gate). ------------
    try:
        manifest = json.loads(manifest_target.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return _fail("ERROR_MANIFEST_INVALID", root,
                     f"manifest unreadable/invalid JSON: {exc}")
    key_err = _check_manifest_keys(manifest)
    if key_err:
        return _fail(key_err, root, "manifest missing required key fields")

    # --- Step: rebuild == PASS gate. -----------------------------------------
    if manifest["rebuild"] != "PASS":
        return _fail("ERROR_MANIFEST_NOT_PASS", root,
                     f"rebuild={manifest['rebuild']!r} != PASS; not consuming")

    # --- Step: CSV existence. -----------------------------------------------
    if not csv_target.is_file():
        return _fail("ERROR_CSV_MISSING", root, f"CSV not found: {csv_target}")

    # --- Step: CSV parse (utf-8-sig) + header/columns. ----------------------
    try:
        with csv_target.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            fieldnames = reader.fieldnames or []
            rows = list(reader)
    except (csv.Error, OSError, UnicodeError) as exc:
        return _fail("ERROR_CSV_INVALID", root, f"CSV unreadable: {exc}")

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
    if not fieldnames:
        return _fail("ERROR_CSV_INVALID", root, "CSV has empty header")
    if missing_cols:
        return _fail("ERROR_CSV_INVALID", root,
                     f"CSV missing required columns: {missing_cols}")

    # --- Step 0: field consistency (ticket_saleable strict parse + relation).-
    issues = []
    parsed_saleable = []
    for idx, row in enumerate(rows):
        raw = row.get("ticket_saleable")
        if raw not in _TICKET_BOOL:
            issues.append(f"row {idx}: invalid ticket_saleable value {raw!r}")
            continue
        saleable = _TICKET_BOOL[raw]
        parsed_saleable.append(saleable)
        expect = row.get("ticket_status") == "ON_SALE"
        if saleable != expect:
            issues.append(
                f"row {idx}: ticket_saleable={raw!r} contradicts "
                f"ticket_status={row.get('ticket_status')!r}")
    if issues:
        # Step 0 failed: do NOT proceed to steps 1/2 nor report success.
        return {
            "status": "ERROR_INCONSISTENT",
            "root": str(root),
            "detail": "ticket status field inconsistency (step 0)",
            "issues": issues,
        }

    on_sale_observed = sum(
        1 for r, s in zip(rows, parsed_saleable)
        if r.get("recommendation_status") == "INCLUDED" and s)

    # --- Step 1: row count vs manifest. ---------------------------------------
    if len(rows) != manifest["counts"]["recommendable_rows"]:
        return _fail("ERROR_INCONSISTENT", root,
                     f"CSV rows={len(rows)} != manifest recommendable_rows="
                     f"{manifest['counts']['recommendable_rows']}")

    # --- Step 2: INCLUDED & saleable subset vs manifest. ----------------------
    if on_sale_observed != manifest["on_sale_subset_count"]:
        return _fail("ERROR_INCONSISTENT", root,
                     f"INCLUDED&saleable rows={on_sale_observed} != manifest "
                     f"on_sale_subset_count={manifest['on_sale_subset_count']}")

    # --- Success. -------------------------------------------------------------
    return {
        "status": "OK",
        "root": str(root),
        "delivery_id": delivery_id,
        "pointer": pointer,
        "manifest": manifest,
        "counts": {
            "rows": len(rows),
            "recommendable_rows": manifest["counts"]["recommendable_rows"],
            "manifest_status_sum": sum(manifest["status_counts"].values()),
            "on_sale_observed": on_sale_observed,
            "pipeline_on_sale": manifest["on_sale_subset_count"],
        },
        "rows": rows,
        "issues": issues,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only consumer: return the current M4-S3 "
                    "recommendations delivery as a structured JSON result.")
    parser.add_argument("--root", default=str(ROOT),
                        help="project root (default: this script's project root)")
    args = parser.parse_args(argv)
    result = read_current(Path(args.root))
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return _EXIT_CODES.get(result["status"], 1)


if __name__ == "__main__":
    raise SystemExit(main())
