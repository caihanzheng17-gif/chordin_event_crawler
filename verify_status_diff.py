"""M7 status-transition prep: field-level diff verification (read-only).

Compares a derived copy against its original baseline NDJSON, row by row,
and asserts that the ONLY changes are the three target events' two promoted
fields (music_scope, data_status). Everything else must be byte-identical.

Usage:
  python verify_status_diff.py <original_dir> <derived_dir> <workdir>

Writes a per-file report to <workdir>/field_diff_report.txt. Never writes to
any formal data; purely a verification aid.
"""
import json
import sys
from pathlib import Path

TARGETS = {"0657d77ad1d46068", "81e69f3fcae92663", "4b72d73821e58a51"}
PROMOTED = {"music_scope", "data_status"}


def read_rows(path):
    rows = []
    with Path(path).open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def verify(orig_dir, derived_dir, out_path):
    out = open(out_path, "w", encoding="utf-8")
    problems = []
    for op in sorted(Path(orig_dir).glob("*.ndjson")):
        dp = Path(derived_dir) / op.name
        if not dp.exists():
            problems.append(f"{op.name}: derived copy MISSING")
            continue
        orows = read_rows(op)
        drows = read_rows(dp)
        if len(orows) != len(drows):
            problems.append(f"{op.name}: row count {len(orows)}->{len(drows)}")
            continue
        changed_rows = 0
        for i, (a, b) in enumerate(zip(orows, drows)):
            if a == b:
                continue
            changed_rows += 1
            if a.get("type") != "event" or not isinstance(a.get("event_json"), dict):
                problems.append(f"{op.name}:{i} non-event row changed")
                continue
            fid = a["event_json"].get("event_id")
            ae, be = a["event_json"], b["event_json"]
            if fid not in TARGETS:
                problems.append(f"{op.name}:{i} NON-TARGET event changed {fid}")
                continue
            # Compare every key in the event_json; only promoted fields may differ.
            allkeys = set(ae) | set(be)
            changed_fields = [k for k in allkeys if ae.get(k) != be.get(k)]
            not_allowed = [k for k in changed_fields if k not in PROMOTED]
            if not_allowed:
                problems.append(f"{op.name}:{i} {fid} changed non-promoted fields: {not_allowed}")
            if ae.get("music_scope") != None or ae.get("data_status") != "NEEDS_CHECK":
                problems.append(f"{op.name}:{i} {fid} pre-state not None/NEEDS_CHECK: "
                                f"{ae.get('music_scope')}/{ae.get('data_status')}")
            if be.get("music_scope") != "CLASSICAL" or be.get("data_status") != "VERIFIED":
                problems.append(f"{op.name}:{i} {fid} post-state wrong: "
                                f"{be.get('music_scope')}/{be.get('data_status')}")
        print(f"{op.name}: {changed_rows} changed row(s)", file=out)
    print("\n=== RESULT ===", file=out)
    if problems:
        print("PROBLEMS FOUND:", file=out)
        for p in problems:
            print("  -", p, file=out)
        print("FINAL: FAIL", file=out)
    else:
        print("FINAL: PASS — only the 3 target events' music_scope/data_status changed", file=out)
    out.close()
    return not problems


if __name__ == "__main__":
    orig_dir, derived_dir, workdir = sys.argv[1], sys.argv[2], sys.argv[3]
    Path(workdir).mkdir(parents=True, exist_ok=True)
    ok = verify(orig_dir, derived_dir, Path(workdir) / "field_diff_report.txt")
    print("verify_status_diff:", "PASS" if ok else "FAIL")
    raise SystemExit(0 if ok else 1)
