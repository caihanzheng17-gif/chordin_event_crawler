#!/usr/bin/env python3
"""M7-F pointer switch (Owner-authorized): point M4_S3_CURRENT/current_run.json
at the already-built, already-reviewed delivery 20261213-090118-704470.

This ONLY performs the publisher's pointer step (mirror of
publish_m4_s3_current step 8-9: build pointer dict + atomic os.replace).
It does NOT:
  * re-run M4 / rebuild / filter (forbidden in this task),
  * modify any delivery archive / input / CSV / manifest,
  * touch code/config/recommendation logic,
  * clean any file, or touch git.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CURRENT = ROOT / "M4_S3_CURRENT"
POINTER = CURRENT / "current_run.json"
NEW_ID = "20261213-090118-704470"
OLD_ID = "20261210-145414-247553"


def main() -> int:
    # --- Guard: pointer must still be the old one. ---------------------------
    if not POINTER.exists():
        print("FATAL: pointer missing; not switching."); return 2
    ptr = json.loads(POINTER.read_text(encoding="utf-8"))
    print("pre-check pointer delivery_id:", ptr.get("delivery_id"))
    if ptr.get("delivery_id") != OLD_ID:
        print(f"FATAL: pointer is {ptr.get('delivery_id')!r}, expected {OLD_ID!r}; "
              "not switching, reporting actual state."); return 2

    # --- Target archive must exist and be complete. --------------------------
    archive = ROOT / "M4_S3_RUNS" / NEW_ID
    csv = archive / "m4_s3_recommendations.csv"
    mf = archive / "m4_s3_manifest.json"
    inp = archive / "inputs"
    if not (archive.exists() and csv.is_file() and mf.is_file() and inp.is_dir()):
        print("FATAL: target archive incomplete; not switching."); return 3

    # --- Build the new pointer (schema identical to publisher's). ------------
    rel = lambda *parts: str(Path(*parts).as_posix())
    new_ptr = {
        "delivery_id": NEW_ID,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "local_today": "2026-12-13",
        "window_days": 30,
        "csv_path": rel("M4_S3_RUNS", NEW_ID, "m4_s3_recommendations.csv"),
        "manifest_path": rel("M4_S3_RUNS", NEW_ID, "m4_s3_manifest.json"),
        "inputs_dir": rel("M4_S3_RUNS", NEW_ID, "inputs"),
    }

    # --- Atomic single-file pointer update (publisher step 9). ---------------
    CURRENT.mkdir(parents=True, exist_ok=True)
    tmp = CURRENT / "current_run.json.tmp"
    tmp.write_text(json.dumps(new_ptr, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, POINTER)

    print("SWITCHED pointer ->", NEW_ID)
    # --- Verify. --------------------------------------------------------------
    after = json.loads(POINTER.read_text(encoding="utf-8"))
    assert after.get("delivery_id") == NEW_ID
    assert csv.is_file() and mf.is_file()
    print("verified pointer delivery_id:", after.get("delivery_id"))
    print("verified csv exists:", csv.is_file())
    print("verified manifest exists:", mf.is_file())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
