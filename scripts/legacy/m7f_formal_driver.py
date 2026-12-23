#!/usr/bin/env python3
"""M7-F transient release driver (authorized): build a NEW formal M4 delivery
archive WITHOUT switching current_run.

Scope (Owner-authorized):
  * 18 existing formal source inputs (carried forward UNCHANGED) + the M7-E
    accepted NEW anticket input.
  * today = 2026-12-13 (actual execution date; not backdated).
  * Calls the frozen run_m4_s3_recommendations.run() VERBATIM to build the
    archive under M4_S3_RUNS/<new_delivery_id>/ (CSV + manifest).
  * Copies all input NDJSON into <archive>/inputs/ as immutable audit evidence
    (mirrors publish_m4_s3_current step-7 copy logic).

Forbidden (must NOT happen here):
  * Do NOT touch M4_S3_CURRENT/current_run.json (pointer stays 20261210-...).
  * Do NOT overwrite any historical delivery.
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import run_m4_s3_recommendations as rm  # noqa: E402

RUNS_DIR = ROOT / "M4_S3_RUNS"
CURRENT_POINTER = ROOT / "M4_S3_CURRENT" / "current_run.json"
OLD_DELIVERY = "20261210-145414-247553"
NEW_ANTICKET = "._m7e_anticket_recapture_20261213/inputs/anticket-c8123a4102a945f0957133c19d523be9.ndjson"
TODAY = "2026-12-13"


def main() -> int:
    # --- Guard: pointer must still be the old delivery before we start. -------
    if not CURRENT_POINTER.exists():
        print("FATAL: current_run.json missing; aborting."); return 2
    ptr = json.loads(CURRENT_POINTER.read_text(encoding="utf-8"))
    if ptr.get("delivery_id") != OLD_DELIVERY:
        print(f"FATAL: pointer is {ptr.get('delivery_id')!r}, expected {OLD_DELIVERY!r}; aborting.")
        return 2

    # --- Build the 19 inputs: 18 carry-forward + 1 new anticket. --------------
    old_manifest_path = RUNS_DIR / OLD_DELIVERY / "m4_s3_manifest.json"
    old_manifest = json.loads(old_manifest_path.read_text(encoding="utf-8"))
    carry = []
    for item in old_manifest["inputs"]:
        path = Path(item["path"].replace("\\", "/"))
        if path.name.startswith("anticket-"):
            continue  # replace the old anticket input
        if not path.exists():
            print(f"FATAL: carry-forward input missing: {path}"); return 2
        carry.append((path, item["source"], item["evidence_level"]))

    new_ant = Path(NEW_ANTICKET)
    if not new_ant.exists():
        print(f"FATAL: new anticket input missing: {new_ant}"); return 2
    inputs = carry + [(new_ant, "REAL_RUNTIME", "REAL_RUNTIME")]

    # Sanity: old anticket must NOT remain in the list, new one must be present.
    names = [p.name for p, _s, _e in inputs]
    assert not any(n.startswith("anticket-") and "c8123a41" not in n for n in names)
    assert any("c8123a41" in n for n in names), "new anticket not in inputs"
    print("carry-forward inputs:", len(carry))
    print("new anticket input: ", new_ant.name)

    # --- delivery_id (local timestamp, matching publish._delivery_id). --------
    delivery_id = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S-%f")
    archive = RUNS_DIR / delivery_id
    if archive.exists():
        print(f"FATAL: archive already exists: {archive}"); return 3

    # --- Call the frozen run() verbatim (no current_run write). ---------------
    manifest = rm.run(inputs, archive, today=__import__("datetime").date(2026, 12, 13))

    if manifest.get("rebuild") != "PASS":
        print(f"FATAL: rebuild={manifest.get('rebuild')!r}; not a complete delivery.")
        return 4

    # --- Copy input NDJSON into <archive>/inputs/ (audit evidence, publish-style).
    inputs_dir = archive / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    names = set()
    for p, src, _lvl in inputs:
        name = p.name
        if name.casefold() in names:
            name = f"{src}_{name}"
        names.add(name.casefold())
        shutil.copyfile(p, inputs_dir / name)

    print("DELIVERY_BUILT delivery_id=", delivery_id)
    print("  archive: ", archive)
    print("  csv:     ", archive / "m4_s3_recommendations.csv")
    print("  manifest:", archive / "m4_s3_manifest.json")
    print("  inputs:  ", inputs_dir)
    print("  counts:  ", manifest.get("counts"))
    print("  status:  ", manifest.get("status_counts"))
    print("  on_sale: ", manifest.get("on_sale_subset_count"))
    print("  local_today:", manifest.get("local_today"))
    print("  cross_source_fid_groups:", manifest.get("cross_source_fid_groups"))
    print("  warnings:", manifest.get("warnings"))
    # Confirm pointer was NOT touched.
    ptr_after = json.loads(CURRENT_POINTER.read_text(encoding="utf-8"))
    assert ptr_after.get("delivery_id") == OLD_DELIVERY, "POINTER WAS CHANGED!"
    print("  POINTER UNCHANGED:", ptr_after.get("delivery_id"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
