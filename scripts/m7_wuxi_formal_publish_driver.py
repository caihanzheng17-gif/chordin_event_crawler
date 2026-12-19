"""M7-Wuxi-formal-publish one-time driver: carry forward the current 20-source
formal baseline + add the two Wuxi sources (wxdjy / wuxisymphony), then (unless
--dry-run) run the frozen publish seam and flip the current_run pointer.

Merge strategy (mirrors m7_bmh_redelivery_driver.py):
  * CARRY FORWARD the authoritative 20-source NDJSON set from the CURRENT pointer
    delivery 20261217-072857-595905 (its immutable `inputs/` audit copies).
  * ADD wxdjy + wuxisymphony (fresh REAL runs on 2026-12-19) as two extra inputs.
  * 22 inputs total; evidence_level = REAL_RUNTIME (consistent with the 20).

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
BASE_DELIVERY = "20261217-072857-595905"

# Freshly captured Wuxi sources (REAL runs, 2026-12-19).
WXDJY = ROOT / "._wuxi_formal_20261219/wxdjy/audit/wxdjy-944663315a85474ca656b3e78eaa0907.ndjson"
WUXISYMPHONY = (ROOT / "._wuxi_formal_20261219/wuxisymphony/audit/"
                "wuxisymphony-006b6850d5e9452fa4f6e75ec9d5b2b8.ndjson")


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
    # 1) carry-forward the 20 baseline sources from the immutable inputs/ copy.
    manifest = json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                              "m4_s3_manifest.json", encoding="utf-8"))
    inputs = []
    for i in manifest["inputs"]:
        fname = Path(i["path"]).name
        p = ROOT / "M4_S3_RUNS" / BASE_DELIVERY / "inputs" / fname
        inputs.append((p, i["source"], i["evidence_level"]))
    # 2) add the two fresh Wuxi sources (header source is authoritative).
    inputs.append((WXDJY, header_source(WXDJY), "REAL_RUNTIME"))
    inputs.append((WUXISYMPHONY, header_source(WUXISYMPHONY), "REAL_RUNTIME"))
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
    assert len(inputs) == 22, f"expected 22 inputs, got {len(inputs)}"
    srcs = sorted(s for _p, s, _l in inputs)
    assert "wxdjy" in srcs and "wuxisymphony" in srcs, "missing Wuxi source"

    print("[preflight] inputs =", len(inputs))
    for p, s, lvl in inputs:
        print(f"  {s:16s} {lvl} {p.name}")

    if args.dry_run:
        import tempfile
        import run_m4_s3_recommendations as rm
        out = Path(tempfile.mkdtemp(prefix="wuxi-publish-dryrun-"))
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
