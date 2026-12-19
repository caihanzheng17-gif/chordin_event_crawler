"""M7-MNDXY-formal-publish one-time driver: carry forward the current 22-source
formal baseline + add the freshly-fixed MNDXY (闽南大戏院) real input, then
(unless --dry-run) run the frozen publish seam and flip the current_run pointer.

Background / root cause fixed (2026-12-19):
  * mndxy.org HTTPS deployment broken — every https:// connection is force-closed
    by the origin (WinError 10054). Live collection now uses HTTP plaintext
    (http:// returns 200).
  * searchV5 required the full front-end contract (TicketParentId/TicketChildId/
    DateIndex/Key/PlaceId/DetailTime/SortBy/TicketStatusId) + 0-based PageIndex;
    the old minimal params returned total=N but rows=[].
  This input is the first real MNDXY run that successfully lands in M4.

Merge strategy (mirrors m7_wuxi_formal_publish_driver.py):
  * CARRY FORWARD the authoritative 22-source NDJSON set from the CURRENT pointer
    delivery 20261219-052837-025877 (its immutable `inputs/` audit copies).
  * ADD mndxy (fresh REAL run on 2026-12-19) as one extra input.
  * 23 inputs total; evidence_level = REAL_RUNTIME (consistent with the 22).

This driver ONLY calls the frozen `publish_m4_s3_current.publish(...)` seam. It
does NOT modify NDJSON, Frozen Core, Event schema, recommendation logic,
music_scope, the recommendation gate, or Event identity rules.

Post-publish expected (confirmed in isolation):
  * recommendations 196 -> 197; INCLUDED stays 75; NEEDS_REVIEW 9 -> 10
    (MNDXY 克莱德曼 12-23 is CLASSICAL+VERIFIED+recommendable but CROSSOVER ->
    NEEDS_REVIEW, never auto-INCLUDED; 维也纳皇家 12-27 is title-only -> None).
  * XMPO 俄罗斯的虹光 stays INCLUDED. Zero regression on other cities.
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
BASE_DELIVERY = "20261219-052837-025877"

# Freshly captured MNDXY real run (2026-12-19).
MNDXY_NDJSON = (ROOT / "_m7_mndxy_formal_20261219/audit/"
                "mndxy-10c336d06c0746878140b2bd762c0a3b.ndjson")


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
    # 1) carry-forward the 22 baseline sources from immutable inputs/ copy.
    manifest = json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                              "m4_s3_manifest.json", encoding="utf-8"))
    inputs = []
    for i in manifest["inputs"]:
        fname = Path(i["path"]).name
        p = ROOT / "M4_S3_RUNS" / BASE_DELIVERY / "inputs" / fname
        inputs.append((p, i["source"], i["evidence_level"]))
    # 2) add the fresh MNDXY source (header source is authoritative).
    inputs.append((MNDXY_NDJSON, header_source(MNDXY_NDJSON), "REAL_RUNTIME"))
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
    assert len(inputs) == 23, f"expected 23 inputs, got {len(inputs)}"
    srcs = sorted(s for _p, s, _l in inputs)
    assert "mndxy" in srcs, "missing MNDXY source"
    # MNDXY must be a net add, not already in baseline.
    base_srcs = {i["source"] for i in
                 json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                                "m4_s3_manifest.json", encoding="utf-8"))["inputs"]}
    assert "mndxy" not in base_srcs, "MNDXY already present in baseline"

    print("[preflight] inputs =", len(inputs))
    for p, s, lvl in inputs:
        print(f"  {s:16s} {lvl} {p.name}")

    if args.dry_run:
        import tempfile
        import run_m4_s3_recommendations as rm
        out = Path(tempfile.mkdtemp(prefix="mndxy-publish-dryrun-"))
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
