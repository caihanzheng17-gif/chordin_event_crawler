"""M7-NJSJY-formal-publish one-time driver: carry forward the current 24-source
formal baseline + add the NJSJY (江苏大剧院/南京) real input, then (unless
--dry-run) run the frozen publish seam and flip the current_run pointer.

Owner (2026-12-19) authorized formal NJSJY M4 integration & production publish.

Background (M7-P1-A / M7-P1-A-R, 2026-12-19):
  * NJSJY is Nanjing's first-party discovery source (江苏大剧院). Per-Owner
    "先发现，后完善" principle, the adapter `sources/njsjy.py` promotes a
    confirmed CLASSICAL single-day concert-hall event to VERIFIED + recommendable
    even though start_time stays None (the per-scene wall-clock lives on the
    signature-gated ticketing API, deliberately not reversed) and
    program/performers/ticket stay UNKNOWN/None. A missing supplementable field
    is not an authenticity gap. `ticket_status` is never upgraded; MIXED /
    unconfirmed-scope events never auto-become CLASSICAL.

Merge strategy (mirrors m7_mndxy_formal_publish_driver.py):
  * CARRY FORWARD the authoritative 24-source NDJSON set from the CURRENT pointer
    delivery 20261219-123041-396730 (its immutable `inputs/` audit copies).
  * ADD njsjy (fresh REAL run on 2026-12-19, run_id 5deebc617ce742dbbb68c88166a49428)
    as one extra input.
  * 25 inputs total; evidence_level = REAL_RUNTIME (consistent with the 24).

This driver ONLY calls the frozen `publish_m4_s3_current.publish(...)` seam. It
does NOT modify NDJSON, Frozen Core, Event schema, recommendation logic,
music_scope, the recommendation gate, or Event identity rules.

Post-publish expected (confirmed in isolation M7-P1-A-R):
  * NJSJY net-add: 16 events; 9 CLASSICAL+VERIFIED recommendable
    (3 INCLUDED + 6 OUTSIDE_WINDOW); 1 MIXED VERIFIED but NOT recommendable;
    6 unconfirmed-scope NEEDS_CHECK NOT recommendable; ticket all UNKNOWN.
  * Other cities: zero regression (INCLUDED/OUTSIDE_WINDOW/NEEDS_REVIEW unchanged
    aside from the NJSJY addition).
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import publish_m4_s3_current as pub  # noqa: E402

# Current pointer delivery whose inputs/ is the carry-forward source.
BASE_DELIVERY = "20261219-123041-396730"

# Freshly captured NJSJY real run (2026-12-19, run_id 5deebc617ce742dbbb68c88166a49428).
NJSJY_NDJSON = (ROOT / "_m7_njsjy_formal_20261219/audit/"
                "njsjy-5deebc617ce742dbbb68c88166a49428.ndjson")


def header_source(path: Path) -> str:
    """Authoritative source = the NDJSON run_header/run_meta source field."""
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
                src = rec.get("source")
                if src:
                    return src
    raise SystemExit(f"no header source found in {path}")


def build_inputs() -> list:
    # 1) carry-forward the 24 baseline sources from immutable inputs/ copy.
    manifest = json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                              "m4_s3_manifest.json", encoding="utf-8"))
    inputs = []
    for i in manifest["inputs"]:
        fname = Path(i["path"]).name
        p = ROOT / "M4_S3_RUNS" / BASE_DELIVERY / "inputs" / fname
        inputs.append((p, i["source"], i["evidence_level"]))
    # 2) add the fresh NJSJY source (header source is authoritative).
    inputs.append((NJSJY_NDJSON, header_source(NJSJY_NDJSON), "REAL_RUNTIME"))
    return inputs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="build projection into a tmp dir WITHOUT updating pointer")
    ap.add_argument("--today", default="2026-12-19", help="YYYY-MM-DD local today")
    args = ap.parse_args()
    today = date.fromisoformat(args.today)

    inputs = build_inputs()

    # pre-publish self-checks
    for p, s, _lvl in inputs:
        if not p.is_file():
            raise SystemExit(f"INPUT MISSING: {s} {p}")
    assert len(inputs) == 25, f"expected 25 inputs, got {len(inputs)}"
    srcs = sorted(s for _p, s, _l in inputs)
    assert "njsjy" in srcs, "missing NJSJY source"
    # NJSJY must be a net add, not already in baseline.
    base_srcs = {i["source"] for i in
                 json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                                "m4_s3_manifest.json", encoding="utf-8"))["inputs"]}
    assert "njsjy" not in base_srcs, "NJSJY already present in baseline"

    print("[preflight] inputs =", len(inputs))
    for p, s, lvl in inputs:
        print(f"  {s:16s} {lvl} {p.name}")

    if args.dry_run:
        import tempfile
        import run_m4_s3_recommendations as rm
        out = Path(tempfile.mkdtemp(prefix="njsjy-publish-dryrun-"))
        man = rm.run(inputs, out, today)
        print("[dry-run] manifest summary:")
        print(json.dumps({k: man[k] for k in
                          ["counts", "status_counts", "on_sale_subset_count",
                           "run_id_conflicts", "cross_source_fid_groups"]},
                         ensure_ascii=False, indent=2))
        print("[dry-run] archive dir (NOT the official M4_S3_RUNS):", out)
        return 0

    ptr = pub.publish(inputs, root=ROOT, today=today)
    print("DELIVERY_ID =", ptr["delivery_id"])
    print("POINTER =", ptr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
