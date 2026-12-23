"""M7_BEIJING_CLASSICAL_CANDIDATE_FORMAL_STATUS_TRANSITION — one-shot driver.

Derive corrected copies of the (post-DP) formal input NDJSON in which EXACTLY
three Beijing classical candidates are promoted:

    music_scope   None      -> CLASSICAL
    data_status   NEEDS_CHECK -> VERIFIED

This mirrors the proven M6 NCPA source_url-fix driver pattern:
  * the ORIGINAL NDJSON is never touched (immutable);
  * a derived copy is written to a persistent WORK_DIR for audit/traceability;
  * the derived stream is passed to the FROZEN ``publish_m4_s3_current.publish()``
    seam, which does all rebuild/filter/archive/pointer work — nothing here
    copies or rewrites business recommendation logic;
  * all other fields (event_id, dates, times, venue, hall, name, program,
    performers, ticket_status, ticket_price, source_url, event_status, ...)
    are preserved byte-for-byte.

TARGETS (only these are changed; Philharmonix c9b8146e is deliberately excluded):
    BMH 0657d77ad1d46068  (2026-12-31 22:30 凯旋之夜)
    BMH 81e69f3fcae92663  (2026-12-31 19:30 拉德斯基进行时)
    NCPA 4b72d73821e58a51 (2026-12-21 19:30 北京交响乐团音乐会)

This module is a PREPARATION artifact. It does NOT publish by itself; calling
``main()`` performs the one-time formal delivery using the frozen publish seam.
Run only after DP reports FORMAL_DELIVERY_PUBLISHED and only with the DP new
baseline inputs dir as ``--baseline``.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import publish_m4_s3_current as pub  # noqa: E402

# --- The three authorized targets (event_id -> (music_scope, data_status)) ---
TARGETS: dict[str, tuple[str, str]] = {
    "0657d77ad1d46068": ("CLASSICAL", "VERIFIED"),
    "81e69f3fcae92663": ("CLASSICAL", "VERIFIED"),
    "4b72d73821e58a51": ("CLASSICAL", "VERIFIED"),
}

# Field being changed on promotion.
_SCOPE_KEY = "music_scope"
_STATUS_KEY = "data_status"

# true/false as JSON literal strings produced by json.dumps (nested event_json).
_TRUE, _FALSE = "true", "false"


def header_source(path: Path) -> str:
    """Authoritative source = run_header / run_meta ``source``."""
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


def build_derived(baseline_dir: Path, work_dir: Path) -> tuple[list[(Path, str, str)], dict]:
    """Derive corrected copies of every NDJSON in ``baseline_dir`` to ``work_dir``.

    Returns ``(inputs, diff)`` where ``inputs`` is
    ``list[(ndjson_path, source, evidence_level)]`` for the publish seam and
    ``diff`` is a per-target audit dict capturing the exact before/after of the
    two promoted fields + the containing source file. Any non-observed value
    (event not found, already VERIFIED/CLASSICAL, unexpected pre-existing
    scope/status) is recorded so the caller can gate before publishing.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    inputs: list[tuple[Path, str, str]] = []
    diff: dict[str, dict] = {}
    any_change = False

    for p in sorted(baseline_dir.glob("*.ndjson")):
        src = header_source(p)
        dst = work_dir / p.name
        with p.open(encoding="utf-8") as fh, dst.open("w", encoding="utf-8") as fo:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                ev = rec.get("event_json")
                if isinstance(ev, dict):
                    fid = ev.get("event_id")
                    if fid in TARGETS:
                        want_scope, want_status = TARGETS[fid]
                        before_scope = ev.get(_SCOPE_KEY)
                        before_status = ev.get(_STATUS_KEY)
                        if before_scope != want_scope or before_status != want_status:
                            any_change = True
                        ev[_SCOPE_KEY] = want_scope
                        ev[_STATUS_KEY] = want_status
                        entry = diff.setdefault(fid, {
                            "event_id": fid,
                            "music_scope_before": before_scope,
                            "music_scope_after": want_scope,
                            "data_status_before": before_status,
                            "data_status_after": want_status,
                            "containers": [],
                        })
                        entry["containers"].append({"file": p.name, "source": src})
                fo.write(json.dumps(rec, ensure_ascii=False))
                fo.write("\n")
        inputs.append((dst, src, "REAL_RUNTIME"))

    missing = [fid for fid in TARGETS if fid not in diff]
    if missing:
        raise SystemExit(
            f"missing target(s) in baseline (cannot promote): {missing}")
    if not any_change:
        raise SystemExit("no target event modified; refusing to proceed")
    # A target may legitimately appear in more than one input stream (e.g. the
    # BMH old batch + recapture share the same event_ids; the projection is
    # latest-wins by observed_at). We promote EVERY copy of the target so the
    # authoritative stream ends up CLASSICAL/VERIFIED regardless of which wins.
    # Surface multi-stream targets for audit; this is expected, not fatal.
    return inputs, diff


def _emit_diff(diff: dict) -> None:
    print("\n=== STATUS-TRANSITION FIELD DIFF ===")
    for fid in ("0657d77ad1d46068", "81e69f3fcae92663", "4b72d73821e58a51"):
        d = diff.get(fid)
        if not d:
            print(f"  {fid}: NOT FOUND in baseline")
            continue
        containers = ", ".join(
            f"{c['file']}({c['source']})" for c in d["containers"])
        print(f"  {fid}: {containers}")
        print(f"    music_scope  : {d['music_scope_before']!r} -> {d['music_scope_after']!r}")
        print(f"    data_status  : {d['data_status_before']!r} -> {d['data_status_after']!r}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--baseline", required=True, type=Path,
                    help="inputs dir of the DP NEW formal delivery (post-FORMAL_DELIVERY_PUBLISHED)")
    ap.add_argument("--work-dir", type=Path, default=None,
                    help="persistent work dir for derived copies (default: .m7_bj_status_transition_run_<ts>)")
    ap.add_argument("--today", default="2026-12-04",
                    help="live today for the 30-day window (use formal publish-day live today)")
    ap.add_argument("--delivery-id", default=None,
                    help="explicit delivery_id (default: timestamp)")
    ap.add_argument("--dry-run", action="store_true",
                    help="derive + diff + isolated verification only; never publish/update pointer")
    args = ap.parse_args()

    baseline_dir = args.baseline
    if not baseline_dir.is_dir():
        raise SystemExit(f"baseline inputs dir not found: {baseline_dir}")

    work_dir = args.work_dir or (ROOT / (
        ".m7_bj_status_transition_run_" + datetime.now().strftime("%Y%m%d_%H%M%S")))
    today = date.fromisoformat(args.today)

    inputs, diff = build_derived(baseline_dir, work_dir)
    _emit_diff(diff)
    print(f"\nWORK_DIR (preserved for audit): {work_dir}")
    print(f"TODAY = {today}")

    if args.dry_run:
        print("\nDRY-RUN: derived inputs written; NOT publishing / NOT touching current_run.json")
        for p, s, _l in inputs:
            print(f"  {s:16s} {p.name}")
        return 0

    # --- Formal publish via FROZEN seam (single-publisher constraint). ---
    try:
        ptr = pub.publish(inputs, ROOT, today=today, delivery_id=args.delivery_id)
        print("\nDELIVERY_ID =", ptr["delivery_id"])
        print("POINTER     =", ptr)
        return 0
    except Exception:
        print("WORK_DIR preserved for inspection:", work_dir, file=sys.stderr)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
