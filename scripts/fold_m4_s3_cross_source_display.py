#!/usr/bin/env python3
"""M7_GZ — READ-ONLY display dedup of M4-S3 recommendations via the M7
cross-source matching sidecar.

Purpose
-------
The M4 recommendation projection (
``scripts/run_m4_s3_recommendations.py`` -> ``m4_s3_recommendations.csv``) is
keyed by F-id and emits **one row per recommendable (source, event)**. When two
sources (GSO vs 星海音乐厅) describe the same physical performance under
different names, the projection emits two rows for one recommendation. The M7
cross-source matching layer (
``scripts/build_cross_source_matches.py`` -> ``cross_source_matches.json``)
already classifies those pairs as POSSIBLE_MATCH / SAME_EVENT with 16/16 recall.

This script is the **display-layer consumer**: it folds POSSIBLE_MATCH /
SAME_EVENT pairs that BOTH appear in the recommendation CSV into a single
display recommendation, so the same concert is shown once instead of twice.

Hard guarantees (task M7_GUANGZHOU_M4_CROSS_SOURCE_DISPLAY_DEDUP §五):
  * NEVER modifies Frozone / ``models/event.py`` / ``pipeline/dedup.py`` /
    identity / event lifecycle / F-id / P-id / classifier / recommendation
    eligibility / ticket semantics / any adapter.
  * NEVER merges or deletes an Event / Observation.
  * NEVER touches ``current_run.json`` or publishes a formal delivery.
  * Display dedup is done ONLY through the sidecar relationships — it never
    weakens matching thresholds or alters the matcher rules.
  * If the sidecar is absent / unreadable / not the ``cross_source_matches``
    schema, the script **falls back to passthrough** (one display row per CSV
    row) and never guesses a match relationship. Original recommendation
    results are never affected in any path (we only READ the CSV + sidecar and
    write a *new* isolated display artifact under ``--out``).

Join + grouping
---------------
* A CSV row is keyed by ``(source, latest_obs_id)``.
* A sidecar endpoint is keyed by ``(source, obs_id)`` (same id format).
* A sidecar match creates a display-merge **edge** only when BOTH endpoints map
  to DISTINCT CSV rows. If one endpoint has no CSV row (not recommendable, e.g.
  a MIXED partner, or already collapsed by exact F-id fold), no edge is made —
  so the recommendable side stays its own single recommendation and nothing is
  double counted or gains eligibility.
* Edges are unioned (connected components) so a transitive chain A~B~C folds to
  one display row.
* Preferred representative per group (task §二-5): VERIFIED over NEEDS_CHECK,
  then source-reported ON_SALE over UNKNOWN, then greater information
  completeness, then a deterministic (source, obs_id) tie-break. Every member's
  own data_status / ticket_status / recommendation_status is preserved verbatim
  in the group's ``cross_source_evidence``.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]

# The display layer consumes the sidecar only when its matching-rule version is
# an EXPLICITLY recognised value — the single source of truth is the frozen
# matcher's MATCHING_RULE_VERSION (read-only import; never modified). Any other
# / missing / unknown version is treated as non-authoritative and the sidecar is
# rejected (the caller falls back to passthrough, never guessing a match).
_PKG = ROOT / "chordin_event_crawler"
if str(_PKG) not in sys.path:
    sys.path.insert(0, str(_PKG))

from pipeline.cross_source_matching import MATCHING_RULE_VERSION  # noqa: E402

_EXIT = {"OK": 0, "CSV_INVALID": 2, "CSV_EMPTY": 3, "CSV_UNWRITABLE": 4,
         "OUTPUT_INSIDE_ARCHIVE": 5, "SIDECAR_INVALID": 6}

# Columns appended to the representative row in the display artifact.
_NEW_COLS = ["display_group_id", "display_merged", "cross_source_evidence"]

# Fields each member's evidence entry preserves (source + ticket + identity +
# eligibility, all verbatim).
_EVIDENCE_FIELDS = [
    "source", "event_id", "latest_obs_id", "event_name", "event_date",
    "event_time", "venue", "venue_hall", "music_scope", "data_status",
    "ticket_status", "ticket_label", "recommendation_status", "source_url",
    # Each member's OWN price string, so no price is ever propagated from the
    # representative to another source (M7 integration note: 不传播票价).
    "ticket_price",
]

_SIDECAR_SCHEMA = "cross_source_matches"

# Detail fields used to measure "information completeness" for tie-breaking.
_DETAIL_FIELDS = ["program", "performers", "source_url", "venue_hall",
                  "ticket_price", "event_name"]


class _UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1


def _error(status: str, detail: str) -> dict:
    return {"status": status, "ok": False, "detail": detail}


def _present(v) -> bool:
    return v is not None and str(v).strip() != ""


def read_csv(path: Path) -> Tuple[List[dict], Optional[dict]]:
    if not path.is_file():
        return [], _error("CSV_INVALID", f"CSV not found: {path}")
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except (csv.Error, OSError, UnicodeError) as exc:
        return [], _error("CSV_INVALID", f"CSV unreadable: {exc}")
    if not rows:
        return [], _error("CSV_EMPTY", f"CSV has no rows: {path}")
    return rows, None


def read_sidecar(path: Path) -> Tuple[Optional[dict], Optional[dict]]:
    """Read + validate the sidecar. ``None`` sidecar means passthrough.

    Version gate (strict — the post-implementation-review fix): the document
    must be a JSON object whose ``schema == "cross_source_matches"`` AND whose
    ``rule_version`` EXACTLY equals the one authoritative matching-rule version
    (``MATCHING_RULE_VERSION``). A missing / unknown / non-string / future
    ``rule_version`` is NOT accepted — the sidecar is rejected and the caller
    falls back to passthrough (never fold on a version we do not explicitly
    recognise, never guess a relationship). A ``matches`` list is also required.
    Anything else -> a non-fatal validation error treated as *passthrough*."""
    if path is None:
        return None, None  # not requested -> passthrough
    if not path.is_file():
        return None, _error("SIDECAR_INVALID", f"sidecar not found: {path}")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return None, _error("SIDECAR_INVALID", f"sidecar unreadable: {exc}")
    if not isinstance(doc, dict):
        return None, _error("SIDECAR_INVALID", "sidecar is not a JSON object")
    if doc.get("schema") != _SIDECAR_SCHEMA:
        return None, _error("SIDECAR_INVALID",
                            f"sidecar schema != {_SIDECAR_SCHEMA!r}")
    if doc.get("rule_version") != MATCHING_RULE_VERSION:
        return None, _error(
            "SIDECAR_INVALID",
            f"sidecar rule_version {doc.get('rule_version')!r} is not the "
            f"recognised {MATCHING_RULE_VERSION!r} (missing/unknown/illegal "
            f"version -> passthrough, never fold)")
    if not isinstance(doc.get("matches"), list):
        return None, _error("SIDECAR_INVALID", "sidecar missing matches list")
    return doc, None


def _rep_priority(row: dict) -> Tuple:
    """Deterministic sort key; HIGHER is preferred (max wins).

    Order follows task §二-5: VERIFIED over NEEDS_CHECK (data_status), then
    source-reported ON_SALE over UNKNOWN (ticket_status), then information
    completeness, then a stable (source, latest_obs_id) tie-break."""
    data_rank = 2 if row.get("data_status") == "VERIFIED" else 1
    ticket_rank = 2 if row.get("ticket_status") == "ON_SALE" else 1
    complete = sum(1 for f in _DETAIL_FIELDS if _present(row.get(f)))
    return (data_rank, ticket_rank, complete, row.get("source") or "",
            row.get("latest_obs_id") or "")


def _evidence_for(member: dict) -> dict:
    return {f: member.get(f) for f in _EVIDENCE_FIELDS}


def fold(rows: List[dict], sidecar: Optional[dict],
         sidecar_err: Optional[dict]) -> dict:
    """Build the display-dedup result (pure; writes nothing).

    ``rows``      — M4 recommendation CSV rows (ut-most original).
    ``sidecar``   — validated sidecar dict, or None for passthrough.
    Returns a structured dict with ``dedup_applied``, ``groups`` and the final
    display rows (representative rows + evidence). Does NOT mutate ``rows``."""
    if sidecar is None:
        # Passthrough: every CSV row is its own display recommendation.
        out = [_passthrough_row(i, r) for i, r in enumerate(rows)]
        return {
            "ok": True, "dedup_applied": False,
            "sidecar_detail": (sidecar_err or {}).get("detail"),
            "rule_version": None,
            "row_count_before": len(rows),
            "display_count": len(out),
            "rows_before": len(rows),
            "rows_after": len(out),
            "merge_groups": 0,
            "merged_duplicates": 0,
            "used_matches": 0,
            "rows": out,
            "groups": [],
        }

    row_by_key: Dict[Tuple[str, str], int] = {}
    for i, r in enumerate(rows):
        src = r.get("source")
        oid = r.get("latest_obs_id")
        if src is not None and oid is not None:
            row_by_key[(src, oid)] = i

    uf = _UnionFind(len(rows))
    # Edges are collected first, then assigned to FINAL component roots after
    # union-by-rank settles (a root can change during a later union).
    raw_edges: List[Tuple[int, int, dict]] = []
    match_seen: set = set()
    used_matches: int = 0

    for m in sidecar.get("matches", []):
        if not isinstance(m, dict):
            continue
        left = m.get("left") or {}
        right = m.get("right") or {}
        lk = (left.get("source"), left.get("obs_id"))
        rk = (right.get("source"), right.get("obs_id"))
        li_idx = row_by_key.get(lk)
        ri_idx = row_by_key.get(rk)
        if li_idx is None or ri_idx is None:
            continue  # one/both partners not a recommendable display row
        if rows[li_idx]["event_id"] == rows[ri_idx]["event_id"]:
            continue  # already a single F-id row (exact fold); never double count
        if li_idx == ri_idx:
            continue
        uf.union(li_idx, ri_idx)
        used_matches += 1
        mid = m.get("match_id")
        if mid not in match_seen:
            match_seen.add(mid)
            raw_edges.append((li_idx, ri_idx, {
                "match_id": mid,
                "match_status": m.get("match_status"),
                "rule_version": sidecar.get("rule_version"),
            }))

    # Build components (roots -> member row indices).
    comps: Dict[int, List[int]] = {}
    for i in range(len(rows)):
        comps.setdefault(uf.find(i), []).append(i)

    # Assign each edge to the final root its two members now resolve to.
    edges: Dict[int, List[dict]] = {}
    for li_idx, ri_idx, info in raw_edges:
        root = uf.find(li_idx)
        edges.setdefault(root, []).append(info)

    groups: List[dict] = []
    out: List[dict] = []
    merged_duplicates = 0
    group_no = 0

    for root in sorted(comps):
        members = sorted(comps[root])
        if len(members) == 1:
            out.append(_passthrough_row(len(out), rows[members[0]]))
            continue
        # A genuine display-merge group.
        group_no += 1
        gid = f"cs-group-{group_no:04d}"
        member_rows = [rows[i] for i in members]
        rep = max(member_rows, key=_rep_priority)
        evidence = [_evidence_for(m) for m in member_rows]
        evidence = sorted(evidence,
                          key=lambda e: (e["source"], e["latest_obs_id"]))
        row = dict(rep)
        row["display_group_id"] = gid
        row["display_merged"] = "True"
        row["cross_source_evidence"] = json.dumps(
            evidence, ensure_ascii=False)
        out.append(row)
        merged_duplicates += len(members) - 1
        groups.append({
            "display_group_id": gid,
            "representative_source": rep.get("source"),
            "representative_obs_id": rep.get("latest_obs_id"),
            "match_status": sorted({e["match_status"] for e in
                                    edges.get(root, [])}),
            "member_sources": sorted({e["source"] for e in evidence}),
            "member_count": len(members),
            "evidence": evidence,
        })

    return {
        "ok": True, "dedup_applied": True, "sidecar_detail": None,
        "rule_version": sidecar.get("rule_version"),
        "row_count_before": len(rows),
        "display_count": len(out),
        "rows_before": len(rows),
        "rows_after": len(out),
        "merge_groups": len(groups),
        "merged_duplicates": merged_duplicates,
        "used_matches": used_matches,
        "rows": out,
        "groups": groups,
    }


def _passthrough_row(index: int, row: dict) -> dict:
    r = dict(row)
    r["display_group_id"] = ""
    r["display_merged"] = "False"
    r["cross_source_evidence"] = ""
    return r


def write_display(out_dir: Path, result: dict, csv_path: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = result["rows"]
    if rows:
        fieldnames = list(rows[0].keys())
    else:
        fieldnames = list(csv_path)
    with (out_dir / "m4_s3_cross_source_display.csv").open(
            "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)
    manifest = {
        "dedup_applied": result["dedup_applied"],
        "sidecar_detail": result.get("sidecar_detail"),
        "rule_version": result.get("rule_version"),
        "rows_before": result["rows_before"],
        "rows_after": result["rows_after"],
        "merge_groups": result["merge_groups"],
        "merged_duplicates": result["merged_duplicates"],
        "used_matches": result.get("used_matches"),
        "groups": result["groups"],
    }
    (out_dir / "m4_s3_cross_source_display_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def run(csv_path: Path, sidecar_path: Optional[Path], out_dir: Path) -> dict:
    rows, err = read_csv(csv_path)
    if err:
        return err
    sidecar, serr = read_sidecar(sidecar_path)
    # A sidecar validation error is NON-fatal: still produce the passthrough
    # display rather than failing the display layer (never guess matches).
    result = fold(rows, sidecar, serr)
    write_display(out_dir, result, csv_path)
    result["out_dir"] = str(out_dir)
    result["status"] = "OK"
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="READ-ONLY display dedup of M4-S3 recommendations via the "
                    "M7 cross-source matching sidecar (writes a NEW isolated "
                    "display artifact; never touches current_run/deliveries).")
    ap.add_argument("--csv", required=True, type=Path,
                    help="M4 recommendation CSV (m4_s3_recommendations.csv)")
    ap.add_argument("--sidecar", required=False, type=Path, default=None,
                    help="M7 cross-source sidecar (cross_source_matches.json); "
                         "omit to passthrough")
    ap.add_argument("--out", required=True, type=Path,
                    help="isolated output directory (never inside M4_S3_RUNS / "
                         "M4_S3_CURRENT)")
    args = ap.parse_args(argv)

    # Isolation: never write into the run archive.
    try:
        resolved_out = args.out.resolve()
    except OSError as exc:
        print(f"[OUTPUT_INSIDE_ARCHIVE] cannot resolve output: {exc}", file=sys.stderr)
        return _EXIT["OUTPUT_INSIDE_ARCHIVE"]
    for guarded in ("M4_S3_RUNS", "M4_S3_CURRENT"):
        marker = (ROOT / guarded).resolve()
        if resolved_out == marker or resolved_out.is_relative_to(marker):
            print(f"[OUTPUT_INSIDE_ARCHIVE] refusing to write display artifact "
                  f"inside {guarded}: {args.out}", file=sys.stderr)
            return _EXIT["OUTPUT_INSIDE_ARCHIVE"]

    result = run(args.csv, args.sidecar, args.out)
    if not result.get("ok"):
        print(f"[{result['status']}] {result['detail']}", file=sys.stderr)
        return _EXIT.get(result["status"], 1)
    print(json.dumps(
        {k: result[k] for k in
         ("status", "dedup_applied", "rows_before", "rows_after",
          "merge_groups", "merged_duplicates", "used_matches", "rule_version",
          "sidecar_detail", "out_dir")},
        ensure_ascii=False, indent=2))
    return _EXIT["OK"]


if __name__ == "__main__":
    sys.exit(main())
