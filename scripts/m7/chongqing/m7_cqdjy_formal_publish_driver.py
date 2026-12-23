"""M7-CQD-R formal publish driver: carry forward the current 26-source formal
baseline (delivery 20261220-010631-408865, includes whqt+njsjy) + add the freshly
captured cqdjy (重庆大剧院) real input, then (unless --dry-run) run the frozen
publish seam and atomically flip the current_run pointer.

Owner (2026-12-20, M7 连续任务授权) authorized formal cqdjy M4 integration &
production publish once the reviewed source passes the publish gates.

Background (M7-CQD-R, 2026-12-20):
  * Historical survey (CHONGQING_SOURCE_SURVEY, 2026-12-16) judged 重庆大剧院 as
    'schedules via WeChat + Damai; cqdjy = suspected parked page; no structured
    standalone site' -> Chongqing held as DEFER. Re-investigation disproves this:
    cqdjy.polyt.cn is a LIVE Poly thpc-web site, structurally identical to Wuxi
    wxdjy and Wuhan whqt. The bare HTML is an empty `#app` Vue shell (the root
    cause of the historical false negative). With the public `Channel: theatre_pc`
    header (plaintext constant in official JS app.e0613ec1.js) + City-Code:500100,
    `floor-bill-board` returns the real in-sale billboard and `good/shows/{pid}`
    returns per-session showTime (full date + wall-clock start time).
  * sources/cqdjy.py + run_cqdjy.py implemented and isolation-verified:
    real run 21 sessions; isolated M4 (27 src, 12-20 ref, baseline 26) net-add
    +21 obs / +2 recommendable / +1 INCLUDED (克莱德曼《爱·永恒》12-28, crossover-flagged),
    zero regression on the 211 non-Chongqing rows.
  * Honest note: the only frozen-classified-CLASSICAL in-window rows are the two
    crossover pianists (克莱德曼 / 马克西姆). 克莱德曼 12-28 -> INCLUDED with review
    flag '艺人单独命中，待人工复核' (rule 7). The genuine symphony (维也纳之声 01-01)
    stays NEEDS_CHECK (frozen classifier coverage gap, not fixable this round).

Merge strategy (mirrors m7_whqt_formal_publish_driver.py):
  * CARRY FORWARD the authoritative 26-source NDJSON set from the CURRENT pointer
    delivery 20261220-010631-408865 (its immutable `inputs/` audit copies).
  * ADD cqdjy (fresh REAL run on 2026-12-20, run_id 48a1ab48dff840018c7f85d11f13e265)
    as one extra input.
  * 27 inputs total; evidence_level = REAL_RUNTIME (consistent with the 26).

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

# Current pointer delivery whose inputs/ is the carry-forward source.
BASE_DELIVERY = "20261220-010631-408865"

# Freshly captured cqdjy real run (2026-12-20).
CQDJY_NDJSON = (ROOT / "_cqdjy_isolated_real/audit/"
                "cqdjy-48a1ab48dff840018c7f85d11f13e265.ndjson")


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
    # 1) carry-forward the 26 baseline sources from immutable inputs/ copy.
    manifest = json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                              "m4_s3_manifest.json", encoding="utf-8"))
    inputs = []
    for i in manifest["inputs"]:
        fname = Path(i["path"]).name
        p = ROOT / "M4_S3_RUNS" / BASE_DELIVERY / "inputs" / fname
        inputs.append((p, i["source"], i["evidence_level"]))
    # 2) add the fresh cqdjy source (header source is authoritative).
    inputs.append((CQDJY_NDJSON, header_source(CQDJY_NDJSON), "REAL_RUNTIME"))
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
    assert len(inputs) == 27, f"expected 27 inputs, got {len(inputs)}"
    srcs = sorted(s for _p, s, _l in inputs)
    assert "cqdjy" in srcs, "missing cqdjy source"
    # cqdjy must be a net add, not already in baseline.
    base_srcs = {i["source"] for i in
                 json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                                "m4_s3_manifest.json", encoding="utf-8"))["inputs"]}
    assert "cqdjy" not in base_srcs, "cqdjy already present in baseline"

    print("[preflight] inputs =", len(inputs))
    for p, s, lvl in inputs:
        print(f"  {s:16s} {lvl} {p.name}")

    if args.dry_run:
        import tempfile
        import run_m4_s3_recommendations as rm
        out = Path(tempfile.mkdtemp(prefix="cqdjy-publish-dryrun-"))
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
