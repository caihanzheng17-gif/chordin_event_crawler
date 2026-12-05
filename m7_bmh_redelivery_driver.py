"""M7-BMH-FORMAL-INCREMENTAL-REDELIVERY one-time driver (READ ONLY until publish).

Controlled formal re-delivery of the BMH recapture batch `c165c5a8` on top of
the current formal baseline `20261204-161151-474484`.

Merge strategy (required by task authority):
  * KEEP all current-baseline inputs (including the old BMH batch f8893688),
  * ADD the recapture batch c165c5a8 as an extra 北京音乐厅 input,
  * same-Event resolution = latest-wins (recapture wins where event_id matches),
  * both old-only historical events (5afc121c 11-28, f0593a0a 11-22) are retained.

This driver ONLY calls the frozen `publish_m4_s3_current.publish(...)` seam.
It does NOT modify NDJSON, Frozen Core, Event Schema, recommendation logic,
music_scope, the recommendation gate, or Event identity rules)Skip.
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path.home() / "Documents" / "Chordins" / "chordin_event_crawler" / "scripts"))
import publish_m4_s3_current as pub

ROOT = Path.home() / "Documents" / "Chordins" / "chordin_event_crawler"

# ---- the 12 current-baseline inputs (from its own manifest) -----------------
M = json.load(open(ROOT / "M4_S3_RUNS/20261204-161151-474484/m4_s3_manifest.json",
                   encoding="utf-8"))
baseline = [(Path(i["path"]), i["source"], i["evidence_level"])
            for i in M["inputs"]]

# ---- the recapture batch (NEW BMH input) ------------------------------------
RECAP = ROOT / "._m7_bmh_recapture_prep/recapture_audit/_____-c165c5a8fee54bd994b124ecbfc04d65.ndjson"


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


# The task authority names BMH as 北京音乐厅; confirm against header.
recap_src = header_source(RECAP)
assert recap_src == "北京音乐厅", f"recap header source != 北京音乐厅: {recap_src!r}"
print(f"[preflight] recapture header source = {recap_src!r} (expected 北京音乐厅)")

# ---- build the 13-input re-delivery set: ALL baseline inputs + recapture -----
inputs = list(baseline)
inputs.append((RECAP, recap_src, "REAL_RUNTIME"))

# ---- pre-publish self-checks -------------------------------------------------
# (a) every input file exists
for p, s, _lvl in inputs:
    if not p.is_file():
        raise SystemExit(f"INPUT MISSING: {s} {p}")
# (b) every baseline input's header-source matches its manifest label
for p, s, _lvl in baseline:
    derived = header_source(p)
    if derived != s:
        raise SystemExit(f"header/source mismatch for {p.name}: {s!r} vs {derived!r}")
# (c) exactly 13 inputs; exactly 2 北京音乐厅 inputs (old f889 + recapture)
assert len(inputs) == 13, f"expected 13 inputs, got {len(inputs)}"
bmh_inputs = [p for p, s, _l in inputs if s == "北京音乐厅"]
assert len(bmh_inputs) == 2, f"expected 2 北京音乐厅 inputs, got {len(bmh_inputs)}"
f889 = [p for p in bmh_inputs if "f8893688" in p.name]
c165 = [p for p in bmh_inputs if "c165c5a8" in p.name]
assert len(f889) == 1 and len(c165) == 1, "must have exactly one f889 and one c165 BMH input"

print("[preflight] inputs =", len(inputs))
for p, s, lvl in inputs:
    print(f"  {s:16s} {lvl} {p.name}")

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="build projection into a tmp dir WITHOUT updating pointer")
    ap.add_argument("--today", default="2026-12-04")
    args = ap.parse_args()

    today = date.fromisoformat(args.today)
    if args.dry_run:
        import run_m4_s3_recommendations as rm
        import tempfile
        out = Path(tempfile.mkdtemp(prefix="bmh-redelivery-dryrun-"))
        man = rm.run(inputs, out, today)
        print("[dry-run] manifest:")
        print(json.dumps({k: man[k] for k in
                          ["counts", "status_counts", "on_sale_subset_count",
                           "run_id_conflicts", "cross_source_fid_groups"]},
                         ensure_ascii=False, indent=2))
        print("[dry-run] archive dir (NOT the official M4_S3_RUNS):", out)
    else:
        ptr = pub.publish(inputs, root=ROOT, today=today)
        print("DELIVERY_ID =", ptr["delivery_id"])
        print("POINTER =", ptr)
