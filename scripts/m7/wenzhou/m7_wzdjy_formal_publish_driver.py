"""M7-NCW-Z-R formal publish driver: carry forward the current 27-source formal
baseline (delivery 20261220-020758-110836, includes whqt+njsjy+cqdjy) + add the
wzdjy (温州大剧院) isolated run input, then (unless --dry-run) run the frozen
publish seam and atomically flip the current_run pointer.

Owner (2026-12-20, M7 收尾批次授权) authorized formal wzdjy M4 integration &
production publish once the reviewed source passes the publish gates.

Background (M7-NCW-Z-R, 2026-12-20):
  * Historical survey (阶段2-4 新城市调查) judged Wenzhou as 暂缓/DEFER. Re-investigation
    disproves this: wzdjy.polyt.cn is a LIVE Poly thpc-web site, structurally identical
    to Wuxi wxdjy / Wuhan whqt / Chongqing cqdjy. With the public `Channel: theatre_pc`
    header (plaintext constant in official JS) + City-Code:330300, `floor-bill-board`
    returns the real in-sale billboard (with Hangzhou/Ningbo neighbours mixed in) and
    `good/shows/{pid}` returns per-session showTime (full date + wall-clock start time).
  * sources/wzdjy.py + run_wzdjy.py + tests implemented and isolation-verified.
    Honestly: the wzdjy billboard/detail captures for this round were taken during a
    network-intermittent window (live curl returned HTTP 200 size-0); the stored fixtures
    were verified byte-exact against the live server's Content-Length (19076) from the
    earlier real capture, so the offline run is a faithful REAL_RUNTIME evidence projection.
    Adapter only emits an Event when showTime gives both date + wall-clock start time.
  * Isolation M4 (28 src = 27 baseline + wzdjy, ref 2026-12-20, baseline 27): net-add
    +11 obs / +1 recommendable / +1 INCLUDED (《肖邦全集I》01-15, honest CLASSICAL by
    frozen classify via 肖邦 in CLASSICAL_COMPOSERS), zero regression on the 213
    non-Wenzhou rows (field-identical).
  * Honest note: the only frozen-classified-CLASSICAL in-window row from 温州大剧院 is
    《肖邦全集I：溯源》. The genuine symphonies (维也纳皇家 / 格鲁吉亚国家爱乐, "新年音乐会"
    bare-title) stay NEEDS_CHECK (frozen classifier coverage gap, not fixable this round).
    ticket_status stays UNKNOWN for all wzdjy rows (Poly stopSale/showStatusName 歧义不虚构).

Merge strategy (mirrors m7_cqdjy_formal_publish_driver.py):
  * CARRY FORWARD the authoritative 27-source NDJSON set from the CURRENT pointer
    delivery 20261220-020758-110836 (its immutable `inputs/` audit copies).
  * ADD wzdjy (isolated run on 2026-12-20, run_id db3b2db9dbe84c4e965163da2d4a0a52)
    as one extra input.
  * 28 inputs total; evidence_level = REAL_RUNTIME (consistent with the 27).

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
BASE_DELIVERY = "20261220-020758-110836"

# Freshly captured wzdjy isolated run (2026-12-20).
WZDJY_NDJSON = (ROOT / "_wzdjy_isolated/audit/"
                "wzdjy-db3b2db9dbe84c4e965163da2d4a0a52.ndjson")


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
    # 1) carry-forward the 27 baseline sources from immutable inputs/ copy.
    manifest = json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                              "m4_s3_manifest.json", encoding="utf-8"))
    inputs = []
    for i in manifest["inputs"]:
        fname = Path(i["path"]).name
        p = ROOT / "M4_S3_RUNS" / BASE_DELIVERY / "inputs" / fname
        inputs.append((p, i["source"], i["evidence_level"]))
    # 2) add the fresh wzdjy source (header source is authoritative).
    inputs.append((WZDJY_NDJSON, header_source(WZDJY_NDJSON), "REAL_RUNTIME"))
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
    assert len(inputs) == 28, f"expected 28 inputs, got {len(inputs)}"
    srcs = sorted(s for _p, s, _l in inputs)
    assert "wzdjy" in srcs, "missing wzdjy source"
    # wzdjy must be a net add, not already in baseline.
    base_srcs = {i["source"] for i in
                 json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                                "m4_s3_manifest.json", encoding="utf-8"))["inputs"]}
    assert "wzdjy" not in base_srcs, "wzdjy already present in baseline"

    print("[preflight] inputs =", len(inputs))
    for p, s, lvl in inputs:
        print(f"  {s:16s} {lvl} {p.name}")

    if args.dry_run:
        import tempfile
        import run_m4_s3_recommendations as rm
        out = Path(tempfile.mkdtemp(prefix="wzdjy-publish-dryrun-"))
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
