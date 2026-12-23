"""M7-HPO-formal-publish one-time driver: carry forward the current 23-source
formal baseline (20261219-072603-148193) + add the HPO (杭州爱乐) poster-verified
input, then (unless --dry-run) run the frozen publish seam and flip current_run.

Background (2026-12-19, owner-authorized formal publish):
  * HPO 官网乐季页只给「标题+完整绝对日期」；2026-12-19 独立 Codex 海报视觉核验
    确认三场（93 金笛之夜 01-15 / 96 宁峰莫扎特小协 I 01-23 / 97 宁峰莫扎特小协
    II 01-24）的 start_time=19:30 + venue=杭州大剧院·音乐厅，经既有 P1-P6
    Evidence Claim/Fact Assessment 形式接入。
  * 本 input 是其首条真实进入 M4 的 HPO 运行（``scripts/m7/hangzhou/run_hpo.py --verify-json``，
    today=2026-12-19），三场 VERIFIED；92（余隆 03-27）/95（帕格尼尼 04-11）保持
    UNKNOWN -> NEEDS_CHECK（不推断）。

Merge strategy (mirrors m7_mndxy_formal_publish_driver.py):
  * CARRY FORWARD the authoritative 23-source NDJSON set from the CURRENT pointer
    delivery 20261219-072603-148193 (its immutable ``inputs/`` audit copies).
  * ADD ``hpo`` (fresh REAL run on 2026-12-19) as one extra input.
  * 24 inputs total; evidence_level = REAL_RUNTIME (consistent with the 23).

This driver ONLY calls the frozen ``publish_m4_s3_current.publish(...)`` seam. It
does NOT modify NDJSON, Frozen Core, Event schema, recommendation logic,
music_scope, the recommendation gate, or Event identity rules.

Post-publish expected (confirmed in isolation):
  * observations 899 -> 904; recommendable 197 -> 200 (HPO 93/96/97 VERIFIED+CLASSICAL).
  * INCLUDED +1 -> 76 (金笛之夜 01-15 in 30-day window);
    OUTSIDE_WINDOW +2 -> 114 (宁峰 I/II 01-23/24 VERIFIED but beyond window);
  * 92/95 stay NEEDS_CHECK -> not recommendable.
  * Zero regression on other cities.
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import publish_m4_s3_current as pub  # noqa: E402

# Current pointer delivery whose inputs/ is the carry-forward source.
BASE_DELIVERY = "20261219-072603-148193"

# Fresh HPO poster-verified run (2026-12-19).
HPO_NDJSON = (ROOT / "_hpo_m4_formal_20261219/audit/"
              "hpo-a9940266cd0d4fe484e2fa33efd4cfb5.ndjson")


def header_source(path: Path) -> str:
    """Authoritative source = the NDJSON run_header source field."""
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
    # 1) carry-forward the 23 baseline sources from immutable inputs/ copy.
    manifest = json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                              "m4_s3_manifest.json", encoding="utf-8"))
    inputs = []
    for i in manifest["inputs"]:
        fname = Path(i["path"]).name
        p = ROOT / "M4_S3_RUNS" / BASE_DELIVERY / "inputs" / fname
        inputs.append((p, i["source"], i["evidence_level"]))
    # 2) add the fresh HPO source (header source is authoritative).
    inputs.append((HPO_NDJSON, header_source(HPO_NDJSON), "REAL_RUNTIME"))
    return inputs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="build projection into a tmp dir WITHOUT updating pointer")
    ap.add_argument("--today", default="2026-12-19", help="YYYY-MM-DD local today")
    args = ap.parse_args()
    today = date.fromisoformat(args.today)

    inputs = build_inputs()

    for p, s, _lvl in inputs:
        if not p.is_file():
            raise SystemExit(f"INPUT MISSING: {s} {p}")
    assert len(inputs) == 24, f"expected 24 inputs, got {len(inputs)}"
    srcs = sorted(s for _p, s, _l in inputs)
    assert "hpo" in srcs, "missing HPO source"
    base_srcs = {i["source"] for i in
                 json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                                "m4_s3_manifest.json", encoding="utf-8"))["inputs"]}
    assert "hpo" not in base_srcs, "HPO already present in baseline"

    print("[preflight] inputs =", len(inputs))
    for p, s, lvl in inputs:
        print(f"  {s:16s} {lvl} {p.name}")

    if args.dry_run:
        import tempfile
        import run_m4_s3_recommendations as rm
        out = Path(tempfile.mkdtemp(prefix="hpo-publish-dryrun-"))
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
