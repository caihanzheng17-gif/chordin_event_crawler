"""M7-NCW-E-2 formal publish driver: carry forward the current 28-source formal
baseline (delivery 20261220-050042-884857) + add the cpo (中国爱乐) isolated run
input, then (unless --dry-run) run the frozen publish seam and atomically flip the
current_run pointer.

Owner (2026-12-20, M7 收尾批次授权) authorized formal publication of a qualified
CPO 来源 once it passes the publish gates; this driver follows the same seam as
m7_wzdjy_formal_publish_driver.py.

Background (M7-NCW-E-2, 2026-12-20):
  * Real code-chain verification found 12 of the 2026-27 season-schedule cards are
    REAL, SPECIFIC concerts (exact single date + venue + title + full cast/programme)
    that only lack a wall-clock start_time. Per Owner "先发现，后完善" those must not
    be excluded from recommendation solely for a supplementable field.
  * sources/cpo.py now has a SOURCE-LOCAL `_confirm_verified` (mirrors
    sources/njsjy._confirm_verified): a card with every authenticity-bearing field
    (event_date/city/venue/event_name) + a classifier-confirmed CLASSICAL scope is
    promoted to VERIFIED. start_time stays None (never fabricated), ticket_status
    stays UNKNOWN (never upgraded), and scope-undetermined cards stay NEEDS_CHECK.
    Frozen Core / classify / recommend / ticket rules are untouched.
  * Live homepage probe (2026-12-20): `discover_program_links` returns 0 art_1701
    pages for the current season, so a clock time is genuinely not yet published —
    the gap is TEMPORARY (per-concert pages come later), not structural; the
    authoritative program-page path (`program_to_event`) later supplies the real
    start_time without fabrication.
  * Isolation M4 (29 src = 28 baseline + cpo, ref 2026-12-20, baseline 28):
    +13 obs / +11 recommendable / +2 INCLUDED (双峰的协奏 2026-12-20,
    名剧笛中笛 2027-01-17) / +9 OUTSIDE_WINDOW / ON_SALE unchanged (ticket UNKNOWN).
    Byte-diff: all 1199 non-CPO recommendation rows are byte-identical -> zero regression.
    Honest note: 2 future cards (成立27周年 2026-05-25 / 古典正青春 2026-06-05) stay
    NEEDS_CHECK (frozen classifier scope None, not a start_time gap).

Merge strategy (mirrors m7_cqdjy & m7_wzdjy formal drivers):
  * CARRY FORWARD the authoritative 28-source NDJSON set from the CURRENT pointer
    delivery 20261220-050042-884857 (its immutable `inputs/` audit copies).
  * ADD cpo (isolated run on 2026-12-20, run_id 93de92e014904ae8818bca4a8f412b4e).
  * 29 inputs total; evidence_level = REAL_RUNTIME (consistent with the 28).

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
BASE_DELIVERY = "20261220-050042-884857"

# Freshly captured cpo isolated run (2026-12-20).
CPO_NDJSON = (ROOT / "_cpo_e_isolated/audit/"
              "cpo-93de92e014904ae8818bca4a8f412b4e.ndjson")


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
    inputs.append((CPO_NDJSON, header_source(CPO_NDJSON), "REAL_RUNTIME"))
    return inputs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="build projection into a tmp dir WITHOUT updating pointer")
    ap.add_argument("--today", default="2026-12-20", help="YYYY-MM-DD local today")
    args = ap.parse_args()
    today = date.fromisoformat(args.today)

    inputs = build_inputs()

    for p, s, _lvl in inputs:
        if not p.is_file():
            raise SystemExit(f"INPUT MISSING: {s} {p}")
    assert len(inputs) == 29, f"expected 29 inputs, got {len(inputs)}"
    srcs = sorted(s for _p, s, _l in inputs)
    assert "cpo" in srcs, "missing cpo source"
    base_srcs = {i["source"] for i in
                 json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                                "m4_s3_manifest.json", encoding="utf-8"))["inputs"]}
    assert "cpo" not in base_srcs, "cpo already present in baseline"

    print("[preflight] inputs =", len(inputs))
    for p, s, lvl in inputs:
        print(f"  {s:16s} {lvl} {p.name}")

    if args.dry_run:
        import tempfile
        import run_m4_s3_recommendations as rm
        out = Path(tempfile.mkdtemp(prefix="cpo-publish-dryrun-"))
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
