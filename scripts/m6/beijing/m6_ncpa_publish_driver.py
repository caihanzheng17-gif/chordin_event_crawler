"""M6-NCPA one-time driver (FIXED): controlled re-publish of the 8-source set.

This is the corrected version of ``m6_ncpa_publish_driver.py``. The prior run
mislabeled source inputs for 上海音乐厅 (-> literal filename prefix '_____')
because of fragile ``startswith`` filename matching, which produced 4 CSV rows
with evidence_level=UNKNOWN and wrongly-labelled manifest inputs[].source.

Fix: derive EACH input's ``source`` from its NDJSON ``run_header``/``run_meta``
``source`` field (authoritative — identical to the ``observations.source`` the
recommendation chain itself trusts). This guarantees every passed source label
== the source recorded in the data, so ``evidence_level`` is REAL_RUNTIME for
all 8 sources)Skip. evidence_level stays REAL_RUNTIME for all (authorized).

NOT business code. Only calls the frozen ``publish_m4_s3_current.publish(
inputs, root=<formal_root>, today=...)`` seam. Does not touch NDJSON, Frozen
Core, Event Schema, recommendation logic, Renderer, or the publish core.
Writes nothing outside <formal_root> and only through frozen publish().
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path.home() / "Documents" / "Chordins" / "chordin_event_crawler" / "scripts"))
import publish_m4_s3_current as pub

FORMAL = Path.home() / "Documents" / "Chordins" / "chordin_event_crawler" / "m4_s5_s1_root_sIVxcE"
DELIV = FORMAL / "M4_S3_RUNS" / "20261122-200653-154955" / "inputs"
NCPA = Path.home() / "Documents" / "Chordins" / "chordin_event_crawler" / ".m6_ncpa_real_run_20261123_212322" / "audit" / "NCPA-4825e694b8d54bed827e82fc448a9230.ndjson"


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


# 8 inputs: 7 current formal-delivery NDJSON (source derived from header) + NCPA.
inputs = [(p, header_source(p), "REAL_RUNTIME")
          for p in sorted(DELIV.glob("*.ndjson"))]
inputs.append((NCPA, header_source(NCPA), "REAL_RUNTIME"))

# Pre-publish self-check: all files exist + every source matches a header value.
for p, s, _lvl in inputs:
    if not p.is_file():
        raise SystemExit(f"INPUT MISSING: {s} {p}")
    derived = header_source(p)
    if derived != s:
        raise SystemExit(f"source mismatch: {s} vs header {derived} for {p.name}")

expected = {"上海音乐厅", "北京音乐厅", "meet-in-shanghai", "szbo", "szso",
            "NCPA"}
actual = {s for s, _lvl in [ (s, l) for _p, s, l in inputs]}
szyyt_count = sum(1 for _p, s, _l in inputs if s == "szyyt")
if expected - actual:
    raise SystemExit(f"unexpected sources missing: {expected - actual}")
if szyyt_count != 2:
    raise SystemExit(f"expected 2 szyyt inputs, got {szyyt_count}")
if len(inputs) != 8:
    raise SystemExit(f"expected 8 inputs, got {len(inputs)}")

print("INPUTS (source derived from NDJSON header):")
for p, s, lvl in inputs:
    print(f"  {s:16s} {lvl} {p.name}")
print("FORMAL_ROOT =", FORMAL)

ptr = pub.publish(inputs, root=FORMAL, today=date(2026, 11, 23))
print("DELIVERY_ID =", ptr["delivery_id"])
print("POINTER =", ptr)
