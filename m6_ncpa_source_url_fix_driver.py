"""M6 — NCPA source_url column-level degradation fix (one-time driver).

Root cause (see M6_NCPA_SOURCE_URL_REPAIR_PREFLIGHT.md): the 29 NCPA `source_url`
values were built by putting `product_id` into the `ycxm` detail path slot, giving
HTTP 404 on every row. The correct per-event ycxm detail id is not obtainable from
any reachable (non-wticket) source, so per-event repair is impossible. The safe,
reachable, official alternative is the column-level source link
``https://www.chncpa.org/ycgp_220/`` (演出购票栏目页, verified 200, non-wticket).

This driver performs a ONE-TIME input-processing degradation:
  * reads the immutable original NCPA NDJSON (unchanged on disk);
  * writes a derived fixed copy to a fresh temp working dir in which every
    observation row's ``event_json.source_url`` is replaced with the official
    column link (nothing else touched — program/performers/ticket_status/event_id
    and all other fields are preserved byte-for-byte);
  * passes that fixed copy as the NCPA input to the FROZEN
    ``publish_m4_s3_current.publish()`` seam, with the same 7 other inputs and
    today=2026-11-23, so the new delivery differs from the baseline 20261123-225315-700822
    ONLY in the NCPA source_url column.

NOT business code. It does NOT modify Frozen Core, Event Schema, recommendation
logic, Renderer, publish core, or any historical NDJSON. It does NOT re-crawl, does
NOT call wticket, does NOT generate/guess per-event detail URLs. It writes nothing
inside the formal root except through the frozen publish() seam.

Persistent one-time work dir (preserved like other .m6_*_run_* dirs, for audit):
  .m6_ncpa_urlfix_run_<ts>/inputs/NCPA-<hash>.ndjson   (the fixed NCPA stream)
The manifest's inputs[].path for the NCPA entry points to this persistent copy.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path.home() / "Documents" / "Chordins" / "chordin_event_crawler" / "scripts"))
import publish_m4_s3_current as pub

# Baseline used for the pure link-fix comparison (the metadata-fixed delivery).
FORMAL = Path.home() / "Documents" / "Chordins" / "chordin_event_crawler" / "m4_s5_s1_root_sIVxcE"
DELIV = FORMAL / "M4_S3_RUNS" / "20261122-200653-154955" / "inputs"
NCPA_ORIG = (Path.home() / "Documents" / "Chordins" / "chordin_event_crawler"
             / ".m6_ncpa_real_run_20261123_212322" / "audit"
             / "NCPA-4825e694b8d54bed827e82fc448a9230.ndjson")

COLUMN_URL = "https://www.chncpa.org/ycgp_220/"
TODAY = date(2026, 11, 23)
# Persistent one-time work dir, like other .m6_*_run_* dirs (kept for audit).
WORK = (Path.home() / "Documents" / "Chordins" / "chordin_event_crawler") / (
    ".m6_ncpa_urlfix_run_" + datetime.now().strftime("%Y%m%d_%H%M%S"))


def header_source(path: Path) -> str:
    """Authoritative source for an NDJSON = its run_header/run_meta source."""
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


def build_fixed_ncpa(dst: Path) -> tuple[int, int]:
    """Derive a fixed NCPA NDJSON at ``dst`` from the immutable original.

    Returns (total_rows, fixed_rows). Only the ``event_json.source_url`` of
    observation rows whose current source_url is a dead chncpa /ycxm/ link is
    replaced. All other JSON is preserved identically (json round-trip uses the
    same source string so field order is preserved).
    """
    total = 0
    fixed = 0
    with NCPA_ORIG.open(encoding="utf-8") as src, dst.open("w", encoding="utf-8") as out:
        for line in src:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            total += 1
            ev = rec.get("event_json")
            if isinstance(ev, dict):
                cur = ev.get("source_url")
                if isinstance(cur, str) and cur.startswith(
                        "https://www.chncpa.org/ycxm/"):
                    ev["source_url"] = COLUMN_URL
                    fixed += 1
            out.write(json.dumps(rec, ensure_ascii=False))
            out.write("\n")
    return total, fixed


def main() -> int:
    fixed_path = WORK / "inputs"
    fixed_path.mkdir(parents=True, exist_ok=True)
    ncpa_fixed = fixed_path / NCPA_ORIG.name
    total, fixed = build_fixed_ncpa(ncpa_fixed)

    # sanity: the fixed stream must still report source NCPA from its header
    assert header_source(ncpa_fixed) == "NCPA", "NCPA source lost in fixed stream"

    print(f"fixed NCPA stream: {total} rows, {fixed} source_url replaced")
    print(f"target column url: {COLUMN_URL}")
    print(f"work dir: {WORK}")

    try:

        # Pre-publish self-check: file exists + every source matches a header value.
        sources = []
        for p in sorted(DELIV.glob("*.ndjson")):
            s = header_source(p)
            sources.append((p, s, "REAL_RUNTIME"))
            if not p.is_file():
                raise SystemExit(f"INPUT MISSING: {s} {p}")
            if header_source(p) != s:
                raise SystemExit(f"source mismatch for {p.name}")

        inputs = sources + [(ncpa_fixed, "NCPA", "REAL_RUNTIME")]

        expected = {"上海音乐厅", "北京音乐厅", "meet-in-shanghai", "szbo", "szso",
                    "NCPA"}
        actual = {s for _p, s, _l in inputs}
        szyyt_count = sum(1 for _p, s, _l in inputs if s == "szyyt")
        if expected - actual:
            raise SystemExit(f"unexpected sources missing: {expected - actual}")
        if szyyt_count != 2:
            raise SystemExit(f"expected 2 szyyt inputs, got {szyyt_count}")
        if len(inputs) != 8:
            raise SystemExit(f"expected 8 inputs, got {len(inputs)}")

        print("\nINPUTS (7 formal + fixed NCPA):")
        for p, s, lvl in inputs:
            tag = " [FIXED-NCPA]" if p == ncpa_fixed else ""
            print(f"  {s:16s} {lvl} {p.name}{tag}")
        print("FORMAL_ROOT =", FORMAL)

        ptr = pub.publish(inputs, root=FORMAL, today=TODAY)
        print("\nDELIVERY_ID =", ptr["delivery_id"])
        print("POINTER    =", ptr)
        print("WORK_DIR preserved for audit:", WORK)
        return 0
    except Exception:
        # on failure, keep the work dir for inspection and re-raise
        print("WORK_DIR preserved for inspection:", WORK, file=sys.stderr)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
