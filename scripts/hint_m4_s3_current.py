#!/usr/bin/env python3
"""M5-S2-S1-S1 — independent READ-ONLY "可能是同场" (possibly same event) hint report.

Turns the read-only cross-source *candidate* signals (EXACT_MATCH /
PROBABLE_DUPLICATE / BRIDGE_ARTIST_ALIAS) already produced by the frozen
candidate layer into a separate, human-readable Markdown hint report for ONE
published M4-S3 delivery archive.

Data sources (all READ-ONLY, inside the archive dir only):
    m4_s3_manifest.json
    m4_s3_recommendations.csv        (the 22-column recommendation artifact)
    inputs/*.ndjson                  (the authoritative observation NDJSON copies)

This script NEVER:
  - modifies / overwrites / deletes anything inside or outside the archive;
  - imports or invokes the frozen consumer (read_m4_s3_current), the frozen
    renderer (render_m4_s3_current), the publisher, or recommendation filter;
  - recomputes recommendation eligibility, ticket semantics or identity;
  - merges, confirms or changes any event_id / F-id / P-id / recommendation row;
  - introduces a new identity / data / abstraction layer.

Candidate discovery reuses the existing read-only layer verbatim:
    bridge_candidate.index_runs_with_bridge(*inputs)     (no re-implementation)
plus ``candidate_export``'s deterministic presentation ideas.

Mapping rule (design M5-S2-S1-S0 §2.2): candidates are keyed by *observation*
(obs_id), but a recommendation row is keyed by *event_id* (canonical F-id) and
its ``latest_obs_id`` may point at a different observation than the one that
produced the candidate (e.g. the same F-id has both an S3 and an S6
observation).  We therefore fold candidates by the F-id pair (event_id_a,
event_id_b) and map to recommendation CSV rows by the CSV ``event_id`` column
— never by matching candidate obs_id to ``latest_obs_id``.

S3/S6 version sensitivity (design §3.3): all archive observations participate
in candidate computation; a hint is emitted as long as SOME cross-source
observation pair for the folded F-id pair is a candidate; an observation
version that is NOT a candidate (e.g. UNIQUE due to a program conflict) never
deletes an existing candidate and is never read as "confirmed different".  If
one observation version of the same F-id pair is a candidate and another is
not, the hint is annotated "不同观测版本的候选判定存在差异".

Hints are candidates, never confirmations: `merged=false`, `confirmed=false`.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

# --- Paths relative to THIS file (stable, CWD-independent). -----------------
ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "chordin_event_crawler"
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

from pipeline import bridge_candidate  # noqa: E402

CSV_NAME = "m4_s3_recommendations.csv"
MANIFEST_NAME = "m4_s3_manifest.json"
INPUTS_DIR_NAME = "inputs"

# Exit codes. 0 = OK.
_EXIT = {"OK": 0, "ARCHIVE_INVALID": 2, "CSV_INVALID": 3, "INPUTS_NOT_FOUND": 4,
         "OUTPUT_INSIDE_ARCHIVE": 5, "OUTPUT_UNWRITABLE": 6}

# Reason -> display heading / uncertainty wording (task §四).
_REASON_LABEL = {
    "PROBABLE_DUPLICATE": "可能是同场",
    "BRIDGE_ARTIST_ALIAS": "跨语言艺人别名候选，请人工核验",
    "EXACT_MATCH": "精确身份匹配",
}


# --------------------------------------------------------------------------- #
# Read helpers ---------------------------------------------------------------- #
# --------------------------------------------------------------------------- #

def _error(status: str, detail: str) -> dict:
    return {"status": status, "ok": False, "detail": detail}


def _resolve_archive(archive_dir: str | Path) -> Tuple[Path, str, Optional[dict]]:
    archive = Path(archive_dir)
    if not archive.is_dir():
        return archive, "", _error("ARCHIVE_INVALID", f"archive is not a directory: {archive}")
    delivery_id = archive.name
    if not delivery_id:
        return archive, "", _error("ARCHIVE_INVALID", f"cannot determine delivery_id from dir name: {archive}")
    return archive, delivery_id, None


def _read_csv(archive: Path) -> Tuple[List[dict], Optional[dict]]:
    """Read recommendation CSV rows (utf-8-sig); build list of row dicts."""
    csv_path = archive / CSV_NAME
    if not csv_path.is_file():
        return [], _error("CSV_INVALID", f"CSV not found: {csv_path}")
    try:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except (csv.Error, OSError, UnicodeError) as exc:
        return [], _error("CSV_INVALID", f"CSV unreadable: {exc}")
    if not rows:
        return [], _error("CSV_INVALID", "CSV has no rows")
    return rows, None


def _ndjson_paths(archive: Path) -> Tuple[List[Path], Optional[dict]]:
    inputs_dir = archive / INPUTS_DIR_NAME
    if not inputs_dir.is_dir():
        return [], _error("INPUTS_NOT_FOUND", f"inputs dir not found: {inputs_dir}")
    files = sorted(inputs_dir.glob("*.ndjson"))
    if not files:
        return [], _error("INPUTS_NOT_FOUND", f"no *.ndjson under {inputs_dir}")
    return files, None


# --------------------------------------------------------------------------- #
# Candidate -> recommendation mapping ----------------------------------------- #
# --------------------------------------------------------------------------- #

def _folded_candidates(bridged) -> List[dict]:
    """Fold all candidate pairs into per-cross-source-F-id-pair entries.

    Returns a list of folded dicts, each:
      {
        fid_a, fid_b, source_a, source_b,
        candidates: [ {obs_a, obs_b, reason, ev_a, ev_b, bridge_evidence} ... ],
        version_disagreement: bool,
      }
    Only cross-source pairs (source_a != source_b) with distinct F-ids are kept;
    same-source and same-F-id (cross-source EXACT collapsing onto one row) pairs
    are excluded from the cross-source two-record hint.
    """
    obs_by_id = {o.obs_id: o for o in bridged.observations}

    # Candidate pair-set (canonical frozenset key) for version-disagreement check.
    candidate_pairs: set = set()
    folded: Dict[tuple, dict] = {}

    def _fid(o) -> Optional[str]:
        return (o.event or {}).get("event_id")

    for pair in bridged.candidates:
        cand_key = frozenset((pair.obs_a, pair.obs_b))
        candidate_pairs.add(cand_key)
        oa = obs_by_id.get(pair.obs_a)
        ob = obs_by_id.get(pair.obs_b)
        if oa is None or ob is None:
            continue
        if oa.source == ob.source:
            continue  # same-source: not a cross-source hint
        fid_a, fid_b = _fid(oa), _fid(ob)
        if not fid_a or not fid_b:
            continue
        if fid_a == fid_b:
            # Cross-source EXACT sharing one F-id collapses onto one row; not a
            # two-record cross-source hint (no such case in current data).
            continue
        # Fold key = BOTH endpoints as whole units, each endpoint being the
        # (fid, source) pair kept together (never sorted piece-wise). Different
        # source combinations of the same F-id pair therefore fold separately,
        # while a reversed candidate direction yields the same canonical key.
        ea, eb = (fid_a, oa.source), (fid_b, ob.source)
        if ea <= eb:
            key = (ea, eb)
            ep = {"fid_a": fid_a, "fid_b": fid_b,
                  "source_a": oa.source, "source_b": ob.source}
        else:
            key = (eb, ea)
            ep = {"fid_a": fid_b, "fid_b": fid_a,
                  "source_a": ob.source, "source_b": oa.source}
        entry = folded.setdefault(key, {
            **ep,
            "candidates": [],
            "version_disagreement": False,
        })
        # Keep the actual candidate evidence (observations + reason + bridge).
        ev = bridged.bridge_evidence.get((pair.obs_a, pair.obs_b))
        entry["candidates"].append({
            "obs_a": pair.obs_a, "obs_b": pair.obs_b,
            "reason": pair.reason,
            "ev_a": oa.event, "ev_b": ob.event,
            "source_a": oa.source, "source_b": ob.source,
            "bridge_evidence": ev,
        })

    # Version-disagreement / de-dup: a folded F-id pair may be backed by several
    # observation pairs (S3/S6). If any same-F-id cross-source obs pair is NOT a
    # candidate while another is, mark version_disagreement = True. This never
    # deletes a candidate and never reads UNIQUE as "confirmed different".
    for key, entry in folded.items():
        flag = False
        obs_a_group = [o for o in bridged.observations
                       if o.source == entry["source_a"] and _fid(o) == entry["fid_a"]]
        obs_b_group = [o for o in bridged.observations
                       if o.source == entry["source_b"] and _fid(o) == entry["fid_b"]]
        any_cand = any_uncand = False
        for oa in obs_a_group:
            for ob in obs_b_group:
                if frozenset((oa.obs_id, ob.obs_id)) in candidate_pairs:
                    any_cand = True
                else:
                    any_uncand = True
        flag = any_cand and any_uncand
        entry["version_disagreement"] = flag
        # Deterministic evidence order.
        entry["candidates"].sort(key=lambda c: (c["obs_a"], c["obs_b"]))

    return sorted(folded.values(),
                  key=lambda e: (e["source_a"], e["fid_a"], e["source_b"], e["fid_b"]))


def _row_for(rows_by_fid: Dict[str, dict], fid: str) -> Optional[dict]:
    return rows_by_fid.get(fid)


# --------------------------------------------------------------------------- #
# Markdown rendering ---------------------------------------------------------- #
# --------------------------------------------------------------------------- #

def _val(v) -> str:
    if v is None:
        return "未提供"
    s = str(v).strip()
    return s if s else "未提供"


def _fence(text: str) -> str:
    # Keep multi-line bridge evidence readable inside a code fence.
    longest = 0
    run = 0
    for ch in text:
        if ch == "`":
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    guard = "`" * max(longest + 1, 3)
    return f"{guard}\n{text}\n{guard}"


def _render_hint(entry: dict, rows_by_fid: Dict[str, dict]) -> List[str]:
    """Render one folded cross-source candidate into Markdown lines."""
    lines: List[str] = []
    row_a = rows_by_fid.get(entry["fid_a"])
    row_b = rows_by_fid.get(entry["fid_b"])
    in_a = row_a is not None
    in_b = row_b is not None

    if not in_a and not in_b:
        return lines  # both sides not in recommendation -> skip

    # Deterministic heading keyed on the two F-ids and sources.
    lines.append("### 可能同场："
                 f"{entry['source_a']}#{entry['fid_a'][:8]} ↔ "
                 f"{entry['source_b']}#{entry['fid_b'][:8]}")

    reasons = sorted({c["reason"] for c in entry["candidates"]})
    lines.append(f"- 提示类型: {', '.join(_REASON_LABEL.get(r, r) for r in reasons)}")
    lines.append("- 状态: **候选（非确认）** · merged=false · confirmed=false")

    # Two-record case.
    if in_a and in_b:
        for label, row in (("A", row_a), ("B", row_b)):
            lines.append(f"- {label}: {_val(row.get('event_name'))}"
                         f"（{_val(row.get('source'))} · {_val(row.get('event_date'))} "
                         f"{_val(row.get('event_time'))} · {_val(row.get('venue'))} · "
                         f"推荐状态 {_val(row.get('recommendation_status'))}）")
    else:
        # Single-side recommendation: the recommended side is whichever canonical
        # endpoint has a CSV row (in_a -> canonical A recommended; in_b -> B).
        # Resolve the OTHER side's name by matching the canonical event_id against
        # the actual candidate evidence — never by assuming candidate ev_a/ev_b
        # order equals canonical A/B order (a reversed candidate direction makes
        # that assumption wrong).
        side = row_a if in_a else row_b
        other_fid = entry["fid_b"] if in_a else entry["fid_a"]
        other_src = entry["source_b"] if in_a else entry["source_a"]
        other_name = None
        for c in entry["candidates"]:
            # Match BOTH event_id and source: the canonical endpoint is determined
            # by (F-id, source) together, so a same-F-id evidence item from a
            # different source must not be selected as the other side's name.
            if (c["ev_a"].get("event_id") == other_fid
                    and c["ev_a"].get("source") == other_src):
                other_name = c["ev_a"].get("event_name")
                break
            if (c["ev_b"].get("event_id") == other_fid
                    and c["ev_b"].get("source") == other_src):
                other_name = c["ev_b"].get("event_name")
                break
        lines.append(f"- 当前推荐记录: {_val(side.get('event_name'))}"
                     f"（{_val(side.get('source'))} · {_val(side.get('event_date'))} "
                     f"{_val(side.get('event_time'))} · {_val(side.get('venue'))} · "
                     f"推荐状态 {_val(side.get('recommendation_status'))}）")
        lines.append(f"- 另一侧来源 {other_src} 的记录"
                     f"（{_val(other_name)}）不在当前推荐列表中。")

    # Slot evidence from the first candidate's observations.
    c0 = entry["candidates"][0]
    ea, eb = c0["ev_a"], c0["ev_b"]
    lines.append(f"- 日期: {_val(ea.get('event_date'))} · 时间: {_val(ea.get('start_time'))} · "
                 f"城市: {_val(ea.get('city'))} · 场馆: {_val(ea.get('venue'))}")
    lines.append(f"- 观测证据: {c0['obs_a']}（{c0['source_a']}） ↔ "
                 f"{c0['obs_b']}（{c0['source_b']}）")

    # Bridge evidence (kept verbatim; never presented as confirmed same-event).
    bridge_lines = []
    for c in entry["candidates"]:
        if c.get("bridge_evidence"):
            bridge_lines.append(json.dumps(c["bridge_evidence"],
                                           ensure_ascii=False, indent=2))
    if bridge_lines:
        lines.append("- 跨语言艺人别名证据（候选，非确认）：")
        lines.append(_fence("\n".join(bridge_lines)))

    # S3/S6 version disagreement annotation.
    if entry.get("version_disagreement"):
        lines.append("- ⚠️ 不同观测版本的候选判定存在差异：同 F-id 对有观测版本未被判为候选"
                     "（如 program 冲突导致 UNIQUE）。该差异不删除已有候选，也不表示确证不同。")

    return lines


def render_hints(folded: List[dict], rows_by_fid: Dict[str, dict],
                 delivery_id: str, archive: Path) -> str:
    lines: List[str] = []
    lines.append("# 可能是同场（跨来源候选提示）\n")
    lines.append(f"- **交付归档**: `{delivery_id}`")
    lines.append(f"- **归档目录**: `{archive}`")
    lines.append("- 本报告为**只读候选提示**：候选不等于确认，"
                 "`merged=false`、`confirmed=false`；不改变任何 event_id / 推荐结果。")
    lines.append("")
    matching = [e for e in folded
                if _row_for(rows_by_fid, e["fid_a"]) or _row_for(rows_by_fid, e["fid_b"])]
    if not matching:
        lines.append("未发现可映射到当前推荐列表的跨来源同场候选。")
        return "\n".join(lines) + "\n"
    lines.append(f"共 {len(matching)} 个跨来源候选涉及当前推荐记录：\n")
    for entry in matching:
        lines.extend(_render_hint(entry, rows_by_fid))
        lines.append("")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- #
# Top-level ------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #

def run(archive_dir: str | Path) -> dict:
    """Compute the hint report for one archive; return {status, ok, ...}.

    Pure computation: returns the rendered Markdown text on success; never
    writes to disk (the CLI writes the caller-supplied output path)."""
    archive, delivery_id, err = _resolve_archive(archive_dir)
    if err:
        return err
    rows, err = _read_csv(archive)
    if err:
        return err
    ndjson, err = _ndjson_paths(archive)
    if err:
        return err
    try:
        bridged = bridge_candidate.index_runs_with_bridge(*ndjson)
    except Exception as exc:
        return _error("ARCHIVE_INVALID", f"candidate computation failed: {exc}")

    rows_by_fid = {}
    for r in rows:
        fid = r.get("event_id")
        if fid:
            rows_by_fid.setdefault(fid, r)
    folded = _folded_candidates(bridged)
    text = render_hints(folded, rows_by_fid, delivery_id, archive)
    return {"status": "OK", "ok": True, "delivery_id": delivery_id,
            "text": text}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Independent READ-ONLY 'possibly same event' hint report for "
                    "one M4-S3 delivery archive (candidates are not confirmations).")
    parser.add_argument("--archive", required=True,
                        help="delivery archive directory (dir name = delivery_id)")
    parser.add_argument("--out", required=True,
                        help="output path for same_event_hints.md (outside the archive)")
    args = parser.parse_args(argv)

    result = run(args.archive)
    if not result.get("ok"):
        print(f"[{result['status']}] {result['detail']}", file=sys.stderr)
        return _EXIT.get(result["status"], 1)

    # Isolation: never write the report inside the archive.
    out = Path(args.out)
    try:
        resolved_out = out.resolve()
        resolved_archive = Path(args.archive).resolve()
    except OSError as exc:
        print(f"[OUTPUT_UNWRITABLE] cannot resolve output: {exc}", file=sys.stderr)
        return _EXIT["OUTPUT_UNWRITABLE"]
    if resolved_out == resolved_archive or resolved_out.is_relative_to(resolved_archive):
        print(f"[OUTPUT_INSIDE_ARCHIVE] output {out} resolves inside archive "
              f"{resolved_archive}; refusing to write into the read-only archive",
              file=sys.stderr)
        return _EXIT["OUTPUT_INSIDE_ARCHIVE"]
    try:
        resolved_out.parent.mkdir(parents=True, exist_ok=True)
        resolved_out.write_text(result["text"], encoding="utf-8")
    except OSError as exc:
        print(f"[OUTPUT_UNWRITABLE] cannot write {out}: {exc}", file=sys.stderr)
        return _EXIT["OUTPUT_UNWRITABLE"]

    print(f"OK: hints ({result['delivery_id']}, delivery {result['delivery_id']}) "
          f"-> {out}")
    return _EXIT["OK"]


if __name__ == "__main__":
    sys.exit(main())
