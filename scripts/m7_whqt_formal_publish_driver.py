"""M7-WH-R formal publish driver: carry forward the current 25-source formal
baseline (delivery 20261219-232234-462537, includes njsjy) + add the freshly
captured whqt (武汉琴台) real input, then (unless --dry-run) run the frozen
publish seam and atomically flip the current_run pointer.

Owner (2026-12-20) authorized formal whqt M4 integration & production publish.

Background (M7-WH-R, 2026-12-20):
  * Historical R1-C dated the Wuhan Qintai source as 'code 1038 = channel-auth
    needs reverse-engineering -> DEFER'. Re-test disproved: 1038 fires only when
    the public HTTP header `Channel` is missing; the official public JS bundle
    `app.e0613ec1.js` carries it as the plaintext constant `theatre_pc`. With it
    (+ Flagship-Store + City-Code:420100) `floor-bill-board` returns real Qintai
    in-sale shows and `good/shows/{pid}` returns per-session showTime (date +
    wall-clock start time). Wuhan Qintai is the SAME Poly platform-backend as
    Wuxi wxdjy, so the adapter reuses the verified wxdjy contract.
  * sources/whqt.py + run_whqt.py implemented and isolation-verified (commit
    2d69aa0): real run 17 sessions; isolated M4 (26 src, 12-19 ref) net-add
    +17 obs / +2 recommendable / +2 INCLUDED, zero regression on non-Wuhan.

Merge strategy (mirrors m7_njsjy_formal_publish_driver.py):
  * CARRY FORWARD the authoritative 25-source NDJSON set from the CURRENT pointer
    delivery 20261219-232234-462537 (its immutable `inputs/` audit copies).
  * ADD whqt (fresh REAL run on 2026-12-20, run_id 39cab83fab1b4b059b44b112f41205e7)
    as one extra input.
  * 26 inputs total; evidence_level = REAL_RUNTIME (consistent with the 25).

This driver ONLY calls the frozen `publish_m4_s3_current.publish(...)` seam. It
does NOT modify NDJSON, Frozen Core, Event schema, recommendation logic,
music_scope, the recommendation gate, or Event identity rules.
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
BASE_DELIVERY = "20261219-232234-462537"

# Freshly captured whqt real run (2026-12-20).
WHQT_NDJSON = (ROOT / "_m7_whqt_formal_20261220/audit/"
               "whqt-39cab83fab1b4b059b44b112f41205e7.ndjson")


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
    # 1) carry-forward the 25 baseline sources from immutable inputs/ copy.
    manifest = json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                              "m4_s3_manifest.json", encoding="utf-8"))
    inputs = []
    for i in manifest["inputs"]:
        fname = Path(i["path"]).name
        p = ROOT / "M4_S3_RUNS" / BASE_DELIVERY / "inputs" / fname
        inputs.append((p, i["source"], i["evidence_level"]))
    # 2) add the fresh whqt source (header source is authoritative).
    inputs.append((WHQT_NDJSON, header_source(WHQT_NDJSON), "REAL_RUNTIME"))
    return inputs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="build projection into a tmp dir WITHOUT updating pointer")
    ap.add_argument("--today", default="2026-12-20", help="YYYY-MM-DD local today")
    args = ap.parse_args()
    today = date.fromisoformat(args.today)

    inputs = build_inputs()

    # pre-publish self-checks
    for p, s, _lvl in inputs:
        if not p.is_file():
            raise SystemExit(f"INPUT MISSING: {s} {p}")
    assert len(inputs) == 26, f"expected 26 inputs, got {len(inputs)}"
    srcs = sorted(s for _p, s, _l in inputs)
    assert "whqt" in srcs, "missing whqt source"
    # whqt must be a net add, not already in baseline.
    base_srcs = {i["source"] for i in
                 json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                                "m4_s3_manifest.json", encoding="utf-8"))["inputs"]}
    assert "whqt" not in base_srcs, "whqt already present in baseline"

    print("[preflight] inputs =", len(inputs))
    for p, s, lvl in inputs:
        print(f"  {s:16s} {lvl} {p.name}")

    if args.dry_run:
        import tempfile
        import run_m4_s3_recommendations as rm
        out = Path(tempfile.mkdtemp(prefix="whqt-publish-dryrun-"))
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
