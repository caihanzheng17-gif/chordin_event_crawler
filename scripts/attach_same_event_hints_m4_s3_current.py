#!/usr/bin/env python3
"""M5-S2-S3 — READ-ONLY adapter: attach M5-S2-S1 same-event candidate hints to
INCLUDED recommendation entries and emit ONE supplementary Markdown doc.

Reads ONLY the M4-S3 archive (manifest / m4_s3_recommendations.csv /
inputs/*.ndjson).  Reuses the frozen hint generator's pure functions
(bridge_candidate.index_runs_with_bridge + _folded_candidates) verbatim — never
re-implements candidate generation/folding.

This script NEVER:
  - modifies / overwrites / deletes anything inside or outside the archive;
  - parses, rewrites or depends on the frozen renderer's `recommendations.md`;
  - copies the frozen renderer's ticket/program/price rendering logic;
  - merges candidates, changes any event_id, or re-adds OUTSIDE_WINDOW / NO_CSV
    endpoints to the recommendation body;
  - requires the optional M5-S1 columns (source_url / ticket_price / venue_hall);
    it works on the 19-column CSV contract.

Endpoint states are decided by an `(event_id, source)` JOINT match against the
CSV (never F-id alone):
  - INCLUDED        : a matching row with recommendation_status == INCLUDED
  - OUTSIDE_WINDOW  : a matching row with recommendation_status != INCLUDED
  - NO_CSV          : no matching row
OUTSIDE_WINDOW and NO_CSV are distinct and never inferred from one another.

Only INCLUDED endpoints enter the recommendation body.  Every hint keeps the
candidate semantics: "可能是同场", merged=false, confirmed=false, verbatim
observation evidence, and the S3/S6 version-disagreement annotation.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "chordin_event_crawler"
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

# Load the FROZEN hint generator as a module (reuse its pure functions).
_HINT_SCRIPT = ROOT / "scripts" / "hint_m4_s3_current.py"
_spec = importlib.util.spec_from_file_location("hint_m4_s3_current", _HINT_SCRIPT)
hint = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hint)

CSV_NAME = "m4_s3_recommendations.csv"
MANIFEST_NAME = "m4_s3_manifest.json"
INPUTS_DIR_NAME = "inputs"

# Minimal columns the adapter needs to anchor/output a recommendation row.
# All present in the 19-column contract; M5-S1 optional columns NOT required.
REQUIRED_COLUMNS = [
    "source", "event_id", "event_name", "event_date", "event_time",
    "venue", "recommendation_status",
]

_EXIT = {"OK": 0, "ARCHIVE_INVALID": 2, "CSV_INVALID": 3, "INPUTS_NOT_FOUND": 4,
         "OUTPUT_INSIDE_ARCHIVE": 5, "OUTPUT_UNWRITABLE": 6}


def _error(status: str, detail: str) -> dict:
    return {"status": status, "ok": False, "detail": detail}


def _val(v) -> str:
    if v is None:
        return "未提供"
    s = str(v).strip()
    return s if s else "未提供"


def _md(v) -> str:
    """Inline single-line Markdown-safe value (no headings/lists/newlines)."""
    if v is None:
        return ""
    s = str(v).replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    for ch in ("\\", "`", "*", "_", "#", ">", "[", "]", "~"):
        s = s.replace(ch, "\\" + ch)
    return s


def _reason_label(reason: str) -> str:
    return hint._REASON_LABEL.get(reason, reason)


# --------------------------------------------------------------------------- #
# Read helpers -----------------------------------------------------------------
# --------------------------------------------------------------------------- #

def _read_manifest(archive: Path, delivery_id: str) -> Tuple[dict, Optional[dict]]:
    mp = archive / MANIFEST_NAME
    if not mp.is_file():
        return {}, _error("ARCHIVE_INVALID", f"manifest not found: {mp}")
    try:
        manifest = json.loads(mp.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeError) as exc:
        return {}, _error("ARCHIVE_INVALID", f"manifest unreadable: {exc}")
    if not isinstance(manifest, dict):
        return {}, _error("ARCHIVE_INVALID", "manifest is not an object")
    if manifest.get("rebuild") != "PASS":
        return {}, _error("ARCHIVE_INVALID",
                          f"rebuild={manifest.get('rebuild')!r} != PASS")
    counts = manifest.get("counts")
    if not isinstance(counts, dict) or not isinstance(counts.get("observations"), int):
        return {}, _error("ARCHIVE_INVALID",
                          "manifest.counts.observations missing/not an int")
    if "delivery_id" in manifest and manifest["delivery_id"] != delivery_id:
        return {}, _error("ARCHIVE_INVALID",
                          f"manifest delivery_id={manifest['delivery_id']!r} "
                          f"!= dir {delivery_id!r}")
    return manifest, None


def _read_csv(archive: Path) -> Tuple[List[dict], Optional[dict]]:
    cp = archive / CSV_NAME
    if not cp.is_file():
        return [], _error("CSV_INVALID", f"CSV not found: {cp}")
    try:
        with cp.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            fieldnames = list(reader.fieldnames or [])
            rows = list(reader)
    except (csv.Error, OSError, UnicodeError) as exc:
        return [], _error("CSV_INVALID", f"CSV unreadable: {exc}")
    missing = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
    if missing:
        return [], _error("CSV_INVALID",
                          f"CSV missing required columns: {missing}")
    return rows, None


def _ndjson_paths(archive: Path) -> Tuple[List[Path], Optional[dict]]:
    inputs_dir = archive / INPUTS_DIR_NAME
    if not inputs_dir.is_dir():
        return [], _error("INPUTS_NOT_FOUND",
                          f"inputs dir not found: {inputs_dir}")
    files = sorted(inputs_dir.glob("*.ndjson"))
    if not files:
        return [], _error("INPUTS_NOT_FOUND", f"no *.ndjson under {inputs_dir}")
    return files, None


# --------------------------------------------------------------------------- #
# Endpoint / hint modelling -----------------------------------------------------
# --------------------------------------------------------------------------- #

def _endpoint_state(fid: Optional[str], source: str,
                    rows_by_es: Dict[Tuple[str, str], dict]
                    ) -> Tuple[str, Optional[dict]]:
    """Decide an endpoint's state by (event_id, source) joint match."""
    if not fid:
        return "NO_CSV", None
    row = rows_by_es.get((fid, source))
    if row is None:
        return "NO_CSV", None
    if row.get("recommendation_status") == "INCLUDED":
        return "INCLUDED", row
    return "OUTSIDE_WINDOW", row


def _other_endpoint(entry: dict, fid: str, source: str) -> Tuple[str, str]:
    """Return the (fid, source) of the endpoint NOT matching (fid, source)."""
    if entry["fid_a"] == fid and entry["source_a"] == source:
        return entry["fid_b"], entry["source_b"]
    return entry["fid_a"], entry["source_a"]


def _event_by(entry: dict, fid: str, source: str) -> Optional[dict]:
    """Return the candidate evidence event matching (fid, source); matches BOTH
    event_id and source (M5-S2-S1-S1 R2-A / R3 semantics), never fid alone."""
    for c in entry["candidates"]:
        if (c["ev_a"].get("event_id") == fid
                and c["ev_a"].get("source") == source):
            return c["ev_a"]
        if (c["ev_b"].get("event_id") == fid
                and c["ev_b"].get("source") == source):
            return c["ev_b"]
    return None


# --------------------------------------------------------------------------- #
# Rendering --------------------------------------------------------------------
# --------------------------------------------------------------------------- #

def _render_hint_block(entry: dict, other_es: Tuple[str, str],
                       other_state: str, other_row: Optional[dict],
                       pos_by_es: Dict[Tuple[str, str], int]) -> List[str]:
    lines: List[str] = []
    o_fid, o_src = other_es
    oev = _event_by(entry, o_fid, o_src) or {}
    lines.append(
        f"- 🔗 可能是同场：`{_md(o_src)}` 的「{_md(_val(oev.get('event_name')))}」"
        f"（{_md(_val(oev.get('event_date')))} "
        f"{_md(_val(oev.get('start_time')))} · "
        f"{_md(_val(oev.get('venue')))}）")
    lines.append("  - 状态：**候选（非确认）** · merged=false · confirmed=false")
    if other_state == "INCLUDED":
        pos = pos_by_es.get((o_fid, o_src))
        if pos is not None:
            lines.append(f"  - 另一侧演出同样在推荐清单中（见第 {pos} 条）。")
        else:
            lines.append("  - 另一侧演出同样在推荐清单中。")
    elif other_state == "OUTSIDE_WINDOW":
        lines.append("  - 另一侧演出不在推荐清单主体（状态 OUTSIDE_WINDOW；此处仅作"
                     "人工核验提示对象，不会被当作另一条推荐展示）。")
    else:  # NO_CSV
        lines.append("  - 该另一端点没有当前归档的推荐记录（NO_CSV）。")
    reasons = sorted({_md(_reason_label(c["reason"]))
                      for c in entry["candidates"]})
    lines.append(f"  - 提示类型: {', '.join(reasons)}")
    for c in entry["candidates"]:
        lines.append(f"  - 观测证据: {_md(c['obs_a'])}（{_md(c['source_a'])}） ↔ "
                     f"{_md(c['obs_b'])}（{_md(c['source_b'])}）")
    if entry.get("version_disagreement"):
        lines.append("  - ⚠️ 不同观测版本的候选判定存在差异：同 F-id 对有观测版本"
                     "未被判为候选（如 program 冲突导致 UNIQUE）。该差异不删除已有"
                     "候选，也不表示确证不同。")
    return lines


def _render_row(row: dict) -> List[str]:
    lines = [
        f"### {_md(_val(row.get('event_name')))}"
        f"（`{_md(_val(row.get('source')))}` · 状态 "
        f"{_md(_val(row.get('recommendation_status')))}）",
        f"- event_id: `{_md(_val(row.get('event_id')))}`",
        f"- 来源: `{_md(_val(row.get('source')))}`",
        f"- 演出日期: {_md(_val(row.get('event_date')))} · "
        f"演出时间: {_md(_val(row.get('event_time')))}",
        f"- 场馆: {_md(_val(row.get('venue')))}",
    ]
    return lines


def build_markdown(rows: List[dict], folded: List[dict], manifest: dict,
                   delivery_id: str, archive: Path) -> str:
    rows_by_es: Dict[Tuple[str, str], dict] = {}
    for r in rows:
        eid = r.get("event_id")
        src = r.get("source")
        if eid and src:
            rows_by_es.setdefault((eid, src), r)

    # Recommendation body = INCLUDED rows, in CSV order.
    included = [r for r in rows if r.get("recommendation_status") == "INCLUDED"]
    pos_by_es: Dict[Tuple[str, str], int] = {}
    for i, r in enumerate(included, start=1):
        eid, src = r.get("event_id"), r.get("source")
        if eid and src:
            pos_by_es[(eid, src)] = i

    # Index hints by each INCLUDED endpoint's (event_id, source).
    hints_by_es: Dict[Tuple[str, str], List[dict]] = {}

    # Entries with NO INCLUDED endpoint -> preserved as a reference section.
    unanchored: List[dict] = []

    for entry in folded:
        states = []
        for fid_key, src_key in (("fid_a", "source_a"), ("fid_b", "source_b")):
            st, _ = _endpoint_state(entry[fid_key], entry[src_key], rows_by_es)
            states.append((st, entry[fid_key], entry[src_key]))
        included_ends = [(st, fid_, src_) for (st, fid_, src_) in states
                         if st == "INCLUDED"]
        if not included_ends:
            unanchored.append(entry)
            continue
        for st, fid_, src_ in included_ends:
            hints_by_es.setdefault((fid_, src_), []).append(entry)

    out: List[str] = []
    out.append("# 演出推荐（附同场候选提示）\n")
    out.append(f"- **交付归档**: `{_md(delivery_id)}`")
    out.append(f"- **归档目录**: `{_md(str(archive))}`")
    out.append("- 本报告为**只读补充展示**：仅列出 INCLUDED 推荐条目，并在其旁附"
               "跨来源“可能是同场”候选提示。提示**不等于确认**（merged=false、"
               "confirmed=false），不改变任何 event_id / 推荐状态。")
    out.append("- 权威完整推荐清单见冻结渲染器的 `recommendations.md`；本报告为带"
               "同场提示的叠层视图。\n")

    out.append(f"共 {len(included)} 条 INCLUDED 推荐：\n")
    for r in included:
        eid, src = r.get("event_id"), r.get("source")
        out.extend(_render_row(r))
        blocks = hints_by_es.get((eid, src), []) if (eid and src) else []
        if blocks:
            out.append("- **同场候选提示**（候选，非确认）：")
            for bi, entry in enumerate(blocks, start=1):
                o_fid, o_src = _other_endpoint(entry, eid, src)
                o_state, o_row = _endpoint_state(o_fid, o_src, rows_by_es)
                out.extend(_render_hint_block(entry, (o_fid, o_src), o_state,
                                              o_row, pos_by_es))
        out.append("")

    if unanchored:
        out.append("## 窗口外 / 无记录候选参考（不进入推荐主体）\n")
        out.append("以下候选两侧均非 INCLUDED（OUTSIDE_WINDOW 或 NO_CSV），按设计"
                   "**不进入推荐清单主体**；仅保留候选与 observation 证据，供人工"
                   "核验，不构成推荐。\n")
        for entry in unanchored:
            heads = []
            for fid_key, src_key in (("fid_a", "source_a"), ("fid_b", "source_b")):
                fid_, src_ = entry[fid_key], entry[src_key]
                st, _ = _endpoint_state(fid_, src_, rows_by_es)
                oev = _event_by(entry, fid_, src_)
                heads.append(f"`{_md(src_)}#{_md(str(fid_)[:8])}`"
                             f"（{_md(_val((oev or {}).get('event_name')))} · 状态 {st}）")
            out.append(f"- 候选（非确认，merged=false · confirmed=false）："
                       f"{heads[0]} ↔ {heads[1]}")
            reasons = sorted({_md(_reason_label(c["reason"]))
                              for c in entry["candidates"]})
            out.append(f"  - 提示类型: {', '.join(reasons)}")
            for c in entry["candidates"]:
                out.append(f"  - 观测证据: {_md(c['obs_a'])}（{_md(c['source_a'])}） ↔ "
                           f"{_md(c['obs_b'])}（{_md(c['source_b'])}）")
            out.append("")

    return "\n".join(out) + "\n"


def run(archive_dir: str | Path) -> dict:
    archive = Path(archive_dir)
    if not archive.is_dir():
        return _error("ARCHIVE_INVALID", f"archive not a directory: {archive}")
    delivery_id = archive.name
    if not delivery_id:
        return _error("ARCHIVE_INVALID", "cannot determine delivery_id from dir name")
    manifest, err = _read_manifest(archive, delivery_id)
    if err:
        return err
    rows, err = _read_csv(archive)
    if err:
        return err
    ndjson, err = _ndjson_paths(archive)
    if err:
        return err
    try:
        bridged = hint.bridge_candidate.index_runs_with_bridge(*ndjson)
    except Exception as exc:
        return _error("ARCHIVE_INVALID", f"candidate computation failed: {exc}")
    folded = hint._folded_candidates(bridged)
    text = build_markdown(rows, folded, manifest, delivery_id, archive)
    return {"status": "OK", "ok": True, "delivery_id": delivery_id, "text": text}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="READ-ONLY: attach M5-S2-S1 same-event candidate hints to "
                    "INCLUDED recommendation entries of one M4-S3 archive "
                    "(candidates are not confirmations).")
    parser.add_argument("--archive", required=True,
                        help="delivery archive directory (dir name = delivery_id)")
    parser.add_argument("--out", required=True,
                        help="output dir (files written OUTSIDE the archive)")
    args = parser.parse_args(argv)

    result = run(args.archive)
    if not result.get("ok"):
        print(f"[{result['status']}] {result['detail']}", file=sys.stderr)
        return _EXIT.get(result["status"], 1)

    out_dir = Path(args.out)
    try:
        resolved_out = out_dir.resolve()
        resolved_archive = Path(args.archive).resolve()
    except OSError as exc:
        print(f"[OUTPUT_UNWRITABLE] cannot resolve output: {exc}", file=sys.stderr)
        return _EXIT["OUTPUT_UNWRITABLE"]
    if (resolved_out == resolved_archive
            or resolved_out.is_relative_to(resolved_archive)):
        print(f"[OUTPUT_INSIDE_ARCHIVE] output dir {resolved_out} resolves inside "
              f"or to the archive {resolved_archive}; refusing to write into the "
              f"read-only archive", file=sys.stderr)
        return _EXIT["OUTPUT_INSIDE_ARCHIVE"]
    try:
        resolved_out.mkdir(parents=True, exist_ok=True)
        out_file = resolved_out / "recommendations_with_hints.md"
        out_file.write_text(result["text"], encoding="utf-8")
    except OSError as exc:
        print(f"[OUTPUT_UNWRITABLE] cannot write {out_file}: {exc}", file=sys.stderr)
        return _EXIT["OUTPUT_UNWRITABLE"]

    print(f"OK: recommendations_with_hints.md ({result['delivery_id']}) -> {out_file}")
    return _EXIT["OK"]


if __name__ == "__main__":
    sys.exit(main())
