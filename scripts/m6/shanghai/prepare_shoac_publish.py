#!/usr/bin/env python3
"""M7-SHOAC integration — offline publish-prep driver for the existing 75 real
SHOAC records (Task A).

Goal
----
Bring the already-collected SHOAC real run
(``.m7_shoac_real_run_20261126_1346/audit/SHOAC-<run_id>.ndjson``, 75 events)
into the FORMAL recommendation / publish-preparation read path, WITHOUT:
  * re-crawling / re-collecting (``--real`` is never invoked),
  * publishing (``current_run.json`` / any ``M4_S3_RUNS`` delivery is never
    touched),
  * modifying any frozen object (Event Schema, identity, dedup, classifier,
    ``recommendation_filter``, ``sqlite_store``, ``audit_log`` are all reused
    verbatim).

Why a derived copy is needed
----------------------------
The publish chain is source-agnostic: it has NO source registry, and a SHOAC
NDJSON already feeds it (rebuild PASS, no run_id conflict). The ONLY blocker is
a city-literal mismatch: the SHOAC detail API returns ``cityName="上海市"``,
but the frozen product filter (``recommendation_filter.CITY_TZ``) and every
other Shanghai source use the exact literal ``上海``, so all 75 SHOAC events
land ``recommendation_status=NEEDS_REVIEW ("未知城市")`` instead of ``INCLUDED``.

``pipeline.dedup.make_event_id`` already canonicalizes the city via
``normalize_city`` (D1/P1.1), so ``上海市`` and ``上海`` fingerprint to the SAME
event_id. Therefore normalizing the stored ``event_json.city`` to ``上海`` does
NOT change any event_id — it only fixes the display field the filter reads.

This script derives, from the immutable real-run NDJSON, a normalized copy in a
persistent work dir (``.m7_shoac_integrate_run_<ts>/inputs/...``) where every
event observation's ``event_json.city`` is set to ``上海`` and the row
``snapshot_hash`` is recomputed with the frozen ``audit_log._snapshot_hash``
(the hash covers the full event_json and must match, else rebuild flags
corruption). event_id / obs_id / run_id / source / source_url / seq / date /
venue / price / ticket_status are all preserved. The original NDJSON is never
modified.

It then runs the FROZEN recommendation read-path
(``run_m4_s3_recommendations.run``) OFFLINE in an isolated output dir, twice:
  1. SHOAC alone  -> exact SHOAC candidate / recommendable / INCLUDED numbers;
  2. SHOAC + the current 8 delivery inputs -> integration (rebuild PASS,
     no run_id conflict, cross-source consolidation).
Both runs write to a temp output dir only; nothing under ``m4_s5_s1_root_sIVxcE``
or ``M4_S3_CURRENT`` is written.

No publish: this driver deliberately does NOT call
``publish_m4_s3_current.publish()`` (task: "不做真实采集，不发布，不更新
current_run.json 或 delivery"). Actual publishing is separately authorized.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

# --- resolve the package / scripts roots relative to THIS file --------------
SCRIPTS = Path(__file__).resolve().parents[2]
ROOT = SCRIPTS.parent
PKG = ROOT
for d in (str(PKG), str(SCRIPTS)):
    if d not in sys.path:
        sys.path.insert(0, d)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import recommendation_filter as rf  # noqa: E402
import run_m4_s3_recommendations as rm  # noqa: E402

# The SHOAC real run captured 2026-11-26 (immutable audit evidence).
SHOAC_REAL_NDJSON = (
    ROOT / ".m7_shoac_real_run_20261126_1346" / "audit"
    / "SHOAC-d1aefda7f15d4d4bb3a4088bbf496f58.ndjson")

# Current formal delivery inputs (the 8 sources in the latest delivery) are
# resolved from that delivery's inputs dir, so integration test is faithful.
FORMAL_ROOT = ROOT / "m4_s5_s1_root_sIVxcE"
LATEST_DELIVERY = "20261124-113544-948074"
DELIV_INPUTS = FORMAL_ROOT / "M4_S3_RUNS" / LATEST_DELIVERY / "inputs"

# Persistent work dir (kept for audit, like the other .mN_*_run_* dirs).
WORK = ROOT / (".m7_shoac_integrate_run_" + datetime.now().strftime("%Y%m%d_%H%M%S"))


class _Work:
    """Holds the derived SHOAC NDJSON path and the SHOAC-only read-path output."""

    def __init__(self, work: Path, shoac_ndjson_name: str):
        self.inputs_dir = work / "inputs"
        self.inputs_dir.mkdir(parents=True, exist_ok=True)
        self.shoac_derived = self.inputs_dir / shoac_ndjson_name
        self.shoac_only_out = work / "shoac_only_read_path"
        self.integrated_out = work / "integrated_read_path"


def _snapshot_hash(event_json: dict) -> str:
    """Recompute a row snapshot_hash with the frozen algorithm (same params as
    ``audit_log._snapshot_hash`` / ``sqlite_store``)."""
    payload = json.dumps(event_json, ensure_ascii=False, separators=(",", ":"),
                         sort_keys=True).encode("utf-8")
    import hashlib
    return "sha256-" + hashlib.sha256(payload).hexdigest()


def derive_normalized_shoac(work: _Work, src_path: Path | None = None) -> tuple[int, int]:
    """Write a city-normalized copy of the real SHOAC NDJSON.

    ``src_path`` defaults to the real-run NDJSON constant; it is a parameter so
    tests can feed a tiny synthetic stream. Every event observation's
    ``event_json.city`` becomes ``上海`` (from ``上海市``) and the row
    ``snapshot_hash`` is recomputed. event_id is left UNCHANGED because
    ``make_event_id``/``normalize_city`` already canonicalize the city, so
    ``上海市`` and ``上海`` share the same fingerprint. Returns
    (total_rows, city_fixed_rows).
    """
    src_path = src_path or SHOAC_REAL_NDJSON
    total = 0
    fixed = 0
    with src_path.open(encoding="utf-8") as src, \
         work.shoac_derived.open("w", encoding="utf-8") as out:
        for line in src:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            total += 1
            if rec.get("type") == "event":
                ev = rec.get("event_json")
                if isinstance(ev, dict) and ev.get("city") == "上海市":
                    ev["city"] = "上海"
                    rec["snapshot_hash"] = _snapshot_hash(ev)
                    fixed += 1
            out.write(json.dumps(rec, ensure_ascii=False))
            out.write("\n")
    return total, fixed


def _header_source(path: Path) -> str:
    """Source from the run_header/run_meta of an NDJSON."""
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("type") in ("run_header", "run_meta"):
                if rec.get("source"):
                    return rec["source"]
    raise SystemExit(f"no header source in {path}")


def _read_path_report(ndjson_inputs: list, out_dir: Path, today) -> dict:
    """Run the FROZEN recommendation read-path offline in ``out_dir`` and return
    a compact SHOAC-focused summary."""
    man = rm.run(ndjson_inputs, out_dir, today)
    csv_path = out_dir / "m4_s3_recommendations.csv"
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8-sig"))) \
        if csv_path.is_file() else []
    shoac_rows = [r for r in rows if r["source"] == "SHOAC"]
    result = {
        "rebuild": man.get("rebuild"),
        "run_id_conflicts": man.get("run_id_conflicts"),
        "counts": man.get("counts"),
        "status_counts": man.get("status_counts"),
        "shoac_recommendable": len(shoac_rows),
        "shoac_status": dict(Counter(r["recommendation_status"] for r in shoac_rows)),
        "shoac_rows": [],
    }
    for r in shoac_rows:
        result["shoac_rows"].append({
            "event_date": r["event_date"], "event_time": r["event_time"],
            "venue": r["venue"], "event_name": r["event_name"],
            "music_scope": r["music_scope"], "data_status": r["data_status"],
            "ticket_status": r["ticket_status"], "status": r["recommendation_status"],
            "reason": r["review_reason"], "is_recommendable": r["is_recommendable"],
        })
    return result


def _analyze_elimination(ndjson_path: Path) -> dict:
    """Read the derived SHOAC NDJSON and build the 75 -> candidate -> publish-prep
    ladder with the elimination reason for every non-recommendable event.

    ``is_recommendable`` is recomputed with the frozen formula
    ``data_status == VERIFIED AND music_scope == CLASSICAL``
    (``pipeline.recommend.is_recommendable``). Window in/out is decided later by
    ``recommendation_filter``; here we report the full data_status/music_scope
    cross-tab so the "淘汰原因" for the 57 non-recommendable is explicit
    (NEEDS_CHECK because music_scope is not CLASSICAL; NON_CLASSICAL/MIXED;
    etc.), exactly as the source adapter honestly exposes (no program/performers,
    so no music_scope promotion is possible for those).
    """
    total = 0
    recommendable = 0
    cross = Counter()
    reasons = Counter()
    for line in ndjson_path.open(encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        if rec.get("type") != "event":
            continue
        total += 1
        ev = rec["event_json"]
        ds = ev.get("data_status")
        ms = ev.get("music_scope")
        key = (ds, ms)
        cross[key] += 1
        rec_ok = (ds == "VERIFIED") and (ms == "CLASSICAL")
        if rec_ok:
            recommendable += 1
        else:
            if ms != "CLASSICAL":
                reasons["music_scope!=CLASSICAL"] += 1
            elif ds != "VERIFIED":
                reasons["data_status!=VERIFIED"] += 1
            else:
                reasons["other"] += 1
    return {
        "total_events": total,
        "recommendable_verified_classical": recommendable,
        "cross_tab": {f"{ds}|{ms}": c for (ds, ms), c in sorted(cross.items())},
        "elimination_reasons": dict(reasons),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--today", default=None,
                    help="YYYY-MM-DD baseline; default = Shanghai local date")
    ap.add_argument("--work-dir", default=str(WORK),
                    help="persistent derivation + analysis work dir")
    args = ap.parse_args(argv)

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    if not SHOAC_REAL_NDJSON.is_file():
        raise SystemExit(f"SHOAC real-run NDJSON not found: {SHOAC_REAL_NDJSON}")
    work = _Work(Path(args.work_dir), SHOAC_REAL_NDJSON.name)
    today = rf.local_today("上海") if not args.today else \
        datetime.strptime(args.today, "%Y-%m-%d").date()

    # --- 1) derive the normalized SHOAC copy -------------------------------
    total, fixed = derive_normalized_shoac(work)
    assert _header_source(work.shoac_derived) == "SHOAC"
    print(f"[derive] {work.shoac_derived.name}: {total} rows, {fixed} city "
          f"normalized (上海市 -> 上海)")

    # --- 2) elimination ladder over the 75 real records (offline) ----------
    elim = _analyze_elimination(work.shoac_derived)
    print("\n=== SHOAC elimination ladder (75 real records) ===")
    print(f"  total events          = {elim['total_events']}")
    print(f"  recommendable         = {elim['recommendable_verified_classical']}")
    print(f"  cross (status|scope)  = {elim['cross_tab']}")
    print(f"  elimination reasons   = {elim['elimination_reasons']}")

    # --- 3) SHOAC-only read-path (isolate exact numbers) -------------------
    shoac_only = [(work.shoac_derived, "SHOAC", "REAL_RUNTIME")]
    r1 = _read_path_report(shoac_only, work.shoac_only_out, today)
    print("\n=== SHOAC-ONLY read-path ===")
    print(f"  rebuild              = {r1['rebuild']}")
    print(f"  recommendable (VERIFIED+CLASSICAL) = {r1['shoac_recommendable']}")
    print(f"  status split         = {r1['shoac_status']}")

    # --- 3) integrated read-path with current delivery inputs ---------------
    man_latest = json.loads(
        (FORMAL_ROOT / "M4_S3_RUNS" / LATEST_DELIVERY / "m4_s3_manifest.json")
        .read_text(encoding="utf-8"))
    lvl = {i["source"]: i["evidence_level"] for i in man_latest["inputs"]}
    delivery = []
    for f in sorted(DELIV_INPUTS.glob("*.ndjson")):
        if not f.is_file():
            continue
        src = _header_source(f)
        delivery.append((f, src, lvl.get(src, "REAL_RUNTIME")))
    integrated = delivery + [(work.shoac_derived, "SHOAC", "REAL_RUNTIME")]
    r2 = _read_path_report(integrated, work.integrated_out, today)
    print("\n=== INTEGRATED read-path (current delivery inputs + SHOAC) ===")
    print(f"  rebuild              = {r2['rebuild']}")
    print(f"  run_id_conflicts     = {r2['run_id_conflicts']}")
    print(f"  counts               = {r2['counts']}")
    print(f"  status_counts        = {r2['status_counts']}")
    print(f"  SHOAC recommendable  = {r2['shoac_recommendable']}")
    print(f"  SHOAC status split   = {r2['shoac_status']}")

    # --- 4) persist a compact JSON summary ---------------------------------
    summary = {
        "task": "M7-SHOAC-integration (offline publish-prep)",
        "today": str(today),
        "derived": {"rows": total, "city_normalized": fixed,
                    "derived_path": str(work.shoac_derived)},
        "elimination_ladder": elim,
        "shoac_only": r1,
        "integrated": r2,
        "no_publish": True,
        "note": "current_run.json / M4_S3_RUNS not touched; publishing separately authorized.",
    }
    summary_path = work.inputs_dir.parent / "shoac_integration_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                            encoding="utf-8")
    print(f"\nwork dir preserved for audit: {work.inputs_dir.parent}")
    print(f"summary: {summary_path}")
    print("(no publish performed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
