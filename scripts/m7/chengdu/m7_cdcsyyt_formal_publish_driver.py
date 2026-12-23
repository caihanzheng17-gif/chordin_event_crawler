"""M7-CDC-H formal publish driver: carry forward the current 29-source formal
baseline + add the cdcsyyt (成都城市音乐厅) real input (30 sources), then (unless
--dry-run) run the frozen publish seam and flip the current_run pointer.

Owner (2026-12-21) authorized formal cdcsyyt M4 integration & production publish.

Background (M7-CDC-H, 成都来源专项):
  * cdcsyyt.com is Chengdu 城市音乐厅's first-party official site (ICP 蜀ICP备
    2021025108号, Nuxt 3 SSR on 番知云 fanzhi.cn). The adapter `sources/cdcsyyt.py`
    resolves the FULL paginated active listing (43 projects / 4 pages), enriches
    each project via the per-project simpleInfo detail API, builds ONE Event per
    project anchored at its concrete first-session datetime (multi-day projects
    like 卡门 are NOT fabricated across intermediate days), splits the Chengdu
    venue into standard venue + hall via the Chengdu whitelist, sets ticket_status
    ONLY from first-party evidence (processBtnName 立即选座 -> ON_SALE, etc.), and
    builds production source_url from the rendered href (cdcsyyt.com/detail/ticket
    ?projectId=...), never the test-domain JSON-LD/og url.
  * The FROZEN classifier remains the authoritative music_scope decision.

Merge strategy (mirrors m7_njsjy_formal_publish_driver.py):
  * CARRY FORWARD the authoritative 29-source NDJSON set from the CURRENT pointer
    delivery 20261220-083045-579264 (its immutable `inputs/` audit copies).
  * ADD cdcsyyt (fresh REAL run on 2026-12-21, run_id f48687474e7a4694998924af4273385f)
    as one extra input.
  * 30 inputs total; evidence_level = REAL_RUNTIME (consistent with the 29).

Isolated M4 validation (already run, zero regression):
  * Same-today (2026-12-21) 29-source vs 30-source: 0 status changes among all 29
    baseline events; cdcsyyt net-add = +9 INCLUDED, +9 on_sale, +0 NEEDS_REVIEW.
  * All +9 INCLUDED are in 成都 (城市音乐厅).

This driver ONLY calls the frozen `publish_m4_s3_current.publish(...)` seam. It
does NOT modify NDJSON, Frozen Core, Event schema, recommendation logic,
music_scope, the recommendation gate, or Event identity rules.
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import publish_m4_s3_current as pub  # noqa: E402

BASE_DELIVERY = "20261220-083045-579264"
CDC_NDJSON = next((ROOT / "_m7_cdcsyyt_isolated_20261221" / "audit").glob("cdcsyyt-*.ndjson"))


def header_source(path: Path) -> str:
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
    manifest = json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                              "m4_s3_manifest.json", encoding="utf-8"))
    inputs = []
    for i in manifest["inputs"]:
        fname = Path(i["path"]).name
        p = ROOT / "M4_S3_RUNS" / BASE_DELIVERY / "inputs" / fname
        inputs.append((p, i["source"], i["evidence_level"]))
    inputs.append((CDC_NDJSON, header_source(CDC_NDJSON), "REAL_RUNTIME"))
    return inputs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="build projection into a tmp dir WITHOUT updating pointer")
    ap.add_argument("--today", default="2026-12-21", help="YYYY-MM-DD local today")
    args = ap.parse_args()
    today = date.fromisoformat(args.today)

    inputs = build_inputs()
    for p, s, _lvl in inputs:
        if not p.is_file():
            raise SystemExit(f"INPUT MISSING: {s} {p}")
    assert len(inputs) == 30, f"expected 30 inputs, got {len(inputs)}"
    srcs = sorted(s for _p, s, _l in inputs)
    assert "cdcsyyt" in srcs, "missing cdcsyyt source"
    base_srcs = {i["source"] for i in
                 json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                                "m4_s3_manifest.json", encoding="utf-8"))["inputs"]}
    assert "cdcsyyt" not in base_srcs, "cdcsyyt already present in baseline"

    print("[preflight] inputs =", len(inputs))
    for p, s, lvl in inputs:
        print(f"  {s:16s} {lvl} {p.name}")

    if args.dry_run:
        import tempfile
        import run_m4_s3_recommendations as rm
        out = Path(tempfile.mkdtemp(prefix="cdcsyyt-publish-dryrun-"))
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
