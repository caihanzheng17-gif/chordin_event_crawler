#!/usr/bin/env python3
"""M4-S5-S2 — independent READ-ONLY renderer of a single M4-S3 delivery archive.

Converts the recommended rows of one published archive into a human-readable
UTF-8 Markdown listing.  The ONLY data sources are, inside the archive dir::

    m4_s3_manifest.json
    m4_s3_recommendations.csv
    inputs/*.ndjson

This script NEVER:
  - modifies / overwrites / deletes anything inside the archive;
  - imports or calls publish / read / recommendation_filter / sqlite_store;
  - recomputes recommendation eligibility, ticket semantics or identity;
  - reaches for any historical SQLite or data outside the archive.

Matching is done strictly via the CSV ``latest_obs_id`` (format ``<run_id>:<seq>``):
CSV -> obs id -> the archive-NDJSON observation whose ``event_json.event_id``
equals the CSV ``event_id``.  The renderer never infers/selects "latest" itself.

Error handling is two-tiered (M4_S5_S2_S1_READ_ONLY_RENDERER_DESIGN.md §11):

  * Blocking (报错 + nonzero exit + no listing produced):
      invalid archive dir / unknown delivery_id / manifest missing or rebuild!=
      PASS / manifest delivery_id != dir name / CSV missing or not the 19-column
      contract / inputs missing / any outer NDJSON line unreadable, unparseable
      or with an undeterminable ``type`` / unable to complete the event count /
      event count != manifest ``counts.observations`` / **any duplicate obs_id**.

  * Rich-field degrade (keep CSV base fields, keep generating the listing):
      latest_obs_id not locatable / located obs event_id != CSV event_id /
      outer record valid but its event_json missing or unusable.  Such a row is
      explicitly marked "丰富字段不可用" with the specific reason; mismatched
      observations are never surfaced; no SQLite fallback.

Design authority: M4-S5-S2-S1 (ACCEPTED — READY_FOR_EXECUTION).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# This script lives at <project_root>/scripts/, so parents[1] == project root.
ROOT = Path(__file__).resolve().parents[1]

CSV_NAME = "m4_s3_recommendations.csv"
MANIFEST_NAME = "m4_s3_manifest.json"
INPUTS_DIR_NAME = "inputs"
DEFAULT_OUT_DIR_NAME = "M4_S5_S2_rendered"
DEFAULT_PROGRAM_LIMIT = 120

# The 19 columns the recommendation CSV is guaranteed to carry (design §2.1).
REQUIRED_COLUMNS = [
    "source", "evidence_level", "event_id", "event_date", "event_time", "city",
    "venue", "event_name", "music_scope", "data_status", "ticket_status",
    "program", "performers", "is_recommendable", "latest_obs_id",
    "recommendation_status", "review_reason", "ticket_label", "ticket_saleable",
]

# Rich fields read from the matched observation's event_json (design §7.2).
RICH_FIELDS = ["ticket_price", "venue_hall", "conductor", "soloists", "source_url"]

# Exit codes by error status. 0 = OK.
_EXIT_CODES = {
    "OK": 0,
    "ERROR_ARCHIVE_INVALID": 2,
    "ERROR_DELIVERY_ID_UNDETERMINABLE": 3,
    "ERROR_MANIFEST_MISSING": 4,
    "ERROR_MANIFEST_INVALID": 5,
    "ERROR_MANIFEST_NOT_PASS": 6,
    "ERROR_MANIFEST_DELIVERY_MISMATCH": 7,
    "ERROR_CSV_INVALID": 8,
    "ERROR_INPUTS_NOT_FOUND": 9,
    "ERROR_NDJSON_UNREADABLE": 10,
    "ERROR_NDJSON_UNPARSEABLE": 11,
    "ERROR_NDJSON_TYPE_UNDETERMINABLE": 12,
    "ERROR_COUNT_MISMATCH": 13,
    "ERROR_OBS_ID_DUPLICATE": 14,
}

_UNKNOWN_LABEL = "未提供"
_SOURCE_PAGE_LABEL = "来源页面"

# S12-C/S12-E S3 — confirmed cross-source same-event pairs (display-layer only).
# These are the ONLY two groups S12-B-S13 confirmed as the same live event across
# two sources.  Purely presentational: each member still keeps its own
# source / ticket_price / ticket_status / source_url; nothing is merged, no
# event_id / dedup / identity / recommendation pipeline is touched, and the
# adjacent independent M5-S2 candidate-hint mechanism is deliberately NOT
# integrated here (these are "confirmed", M5-S2 is "candidate/unconfirmed").
SAME_EVENT_CONFIRMED_GROUPS = [
    {"label": "海之交响", "members": {"d53fc68a183625bf", "da6012180f3dde8e"}},
    {"label": "布鲁克纳的浪漫", "members": {"f517d741741b5373", "7919650a9f634835"}},
]


def _same_event_group_label(event_id: Any) -> Optional[str]:
    """Return the confirmed same-event group label for an event, else None.

    Matches on the full 16-char event_id (and tolerates a bare 6-char prefix,
    matching the S12 confirmed-pair shorthand).  Display-only; never mutated.
    """
    eid = str(event_id or "").strip()
    if not eid:
        return None
    for group in SAME_EVENT_CONFIRMED_GROUPS:
        if eid in group["members"] or eid in {
            m[:6] for m in group["members"]
        }:
            return group["label"]
    return None


def _is_blank_str(value: Any) -> bool:
    """True for None / empty string / whitespace-only string (S1)."""
    return value is None or (isinstance(value, str) and value.strip() == "")


def _error(status: str, detail: str) -> dict:
    return {"status": status, "ok": False, "detail": detail}


def _is_blank(line: str) -> bool:
    return not line.strip()


def resolve_archive(archive_dir: str | Path) -> Tuple[Path, str, Optional[dict]]:
    """Resolve the archive path and delivery_id (dir name).

    Returns (archive_path, delivery_id, None) on success, or
    (Path(), "", error_dict) on a blocking error.
    """
    archive = Path(archive_dir)
    if not archive.is_dir():
        return archive, "", _error(
            "ERROR_ARCHIVE_INVALID", f"archive is not a directory: {archive}")
    delivery_id = archive.name
    if not delivery_id:
        return archive, "", _error(
            "ERROR_DELIVERY_ID_UNDETERMINABLE",
            f"cannot determine delivery_id from dir name: {archive}")
    return archive, delivery_id, None


def read_manifest(archive: Path, delivery_id: str) -> Tuple[dict, Optional[dict]]:
    """Read + validate the manifest; returns (manifest, None) or ({}, error)."""
    manifest_path = archive / MANIFEST_NAME
    if not manifest_path.is_file():
        return {}, _error("ERROR_MANIFEST_MISSING",
                          f"manifest not found: {manifest_path}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeError) as exc:
        return {}, _error("ERROR_MANIFEST_INVALID",
                          f"manifest unreadable/invalid JSON: {exc}")
    if not isinstance(manifest, dict):
        return {}, _error("ERROR_MANIFEST_INVALID", "manifest is not an object")
    if manifest.get("rebuild") != "PASS":
        return {}, _error("ERROR_MANIFEST_NOT_PASS",
                          f"rebuild={manifest.get('rebuild')!r} != PASS")
    counts = manifest.get("counts")
    if not isinstance(counts, dict) \
            or not isinstance(counts.get("observations"), int):
        return {}, _error("ERROR_MANIFEST_INVALID",
                          "manifest.counts.observations missing/not an int")
    # delivery_id binding: if the manifest carries a delivery_id field it MUST
    # match the archive dir name; if it does not, we do not add one (§10.3).
    if "delivery_id" in manifest and manifest["delivery_id"] != delivery_id:
        return {}, _error(
            "ERROR_MANIFEST_DELIVERY_MISMATCH",
            f"manifest delivery_id={manifest['delivery_id']!r} != "
            f"archive dir name {delivery_id!r}")
    return manifest, None


def read_csv(archive: Path) -> Tuple[List[dict], List[str], Optional[dict]]:
    """Read + validate the 19-column CSV.

    Returns (rows, fieldnames, None) on success or ([], [], error).
    """
    csv_path = archive / CSV_NAME
    if not csv_path.is_file():
        return [], [], _error("ERROR_CSV_INVALID", f"CSV not found: {csv_path}")
    try:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            fieldnames = list(reader.fieldnames or [])
            rows = list(reader)
    except (csv.Error, OSError, UnicodeError) as exc:
        return [], [], _error("ERROR_CSV_INVALID", f"CSV unreadable: {exc}")
    if not fieldnames:
        return [], [], _error("ERROR_CSV_INVALID", "CSV has empty header")
    missing = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
    if missing:
        return [], [], _error(
            "ERROR_CSV_INVALID",
            f"CSV missing required columns ({len(REQUIRED_COLUMNS)} contract): "
            f"{missing}")
    return rows, fieldnames, None


def read_observations(archive: Path, expected: int
                      ) -> Tuple[Dict[str, dict], Optional[dict]]:
    """Parse all `inputs/*.ndjson` and build the obs index.

    Blocking conditions (design §11.1/§11.3) are enforced here:
      - any file unreadable -> ERROR_NDJSON_UNREADABLE
      - any outer line unparseable (not valid JSON) -> ERROR_NDJSON_UNPARSEABLE
      - any outer line with an undeterminable `type` -> ..._TYPE_UNDETERMINABLE
      - unable to determine the event count / count != expected
        -> ERROR_COUNT_MISMATCH
      - any duplicate obs_id -> ERROR_OBS_ID_DUPLICATE

    Only `type == "event"` records count as observations.  `run_header`,
    `run_meta` and unknown types are never counted as events (unknown types are
    skipped, but a record with no / undeterminable `type` blocks).

    Returns (index, None) or ({}, error).
    """
    inputs_dir = archive / INPUTS_DIR_NAME
    if not inputs_dir.is_dir():
        return {}, _error("ERROR_INPUTS_NOT_FOUND",
                          f"inputs dir not found: {inputs_dir}")
    files = sorted(inputs_dir.glob("*.ndjson"))
    if not files:
        return {}, _error("ERROR_INPUTS_NOT_FOUND",
                          f"no *.ndjson files under {inputs_dir}")

    index: Dict[str, dict] = {}
    total = 0
    for f in files:
        try:
            fh = f.open("r", encoding="utf-8")
        except OSError as exc:
            return {}, _error("ERROR_NDJSON_UNREADABLE",
                              f"cannot read {f}: {exc}")
        with fh:
            try:
                for lineno, line in enumerate(fh, start=1):
                    if _is_blank(line):
                        continue
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError as exc:
                        return {}, _error(
                            "ERROR_NDJSON_UNPARSEABLE",
                            f"{f.name}:{lineno} not valid JSON: {exc}")
                    if not isinstance(record, dict):
                        return {}, _error(
                            "ERROR_NDJSON_TYPE_UNDETERMINABLE",
                            f"{f.name}:{lineno} outer record is not a JSON object")
                    rec_type = record.get("type")
                    if rec_type is None:
                        return {}, _error(
                            "ERROR_NDJSON_TYPE_UNDETERMINABLE",
                            f"{f.name}:{lineno} outer record has no `type` field")
                    if rec_type != "event":
                        # run_header / run_meta / any unknown type: never event.
                        continue
                    obs_id = record.get("obs_id")
                    if not isinstance(obs_id, str) or not obs_id:
                        return {}, _error(
                            "ERROR_NDJSON_TYPE_UNDETERMINABLE",
                            f"{f.name}:{lineno} event record has no usable obs_id")
                    if obs_id in index:
                        return {}, _error(
                            "ERROR_OBS_ID_DUPLICATE",
                            f"duplicate obs_id {obs_id!r} (blocking; no "
                            f"overwrite, no arbitrary pick, no listing)")
                    index[obs_id] = record
                    total += 1
            except (OSError, UnicodeError) as exc:
                # normalize any mid-iteration read/decode failure; never leak
                # an unhandled exception from the NDJSON reader.
                return {}, _error("ERROR_NDJSON_UNREADABLE",
                                  f"cannot read {f}: {exc}")

    if total != expected:
        return {}, _error(
            "ERROR_COUNT_MISMATCH",
            f"event observations={total} != manifest counts.observations="
            f"{expected}")
    return index, None


def _rich_fields(obs: dict) -> Tuple[dict, Optional[str]]:
    """Extract usable rich fields from a matched observation.

    If the outer record is valid but its `event_json` is missing / not a dict,
    returns ({}, reason) so the caller degrades that row.  Extracted fields are
    raw event_json values; None / empty strings are treated as "not provided"
    downstream.
    """
    ej = obs.get("event_json")
    if not isinstance(ej, dict):
        return {}, "event_json missing or not a dict in the matched observation"
    return {
        k: ej.get(k) for k in RICH_FIELDS
    }, None


def match_row(row: dict, index: Dict[str, dict]
              ) -> Tuple[Optional[dict], Optional[str]]:
    """Match one CSV row to an archive observation via `latest_obs_id`.

    Returns (rich_fields, None) on success, or (None, reason) on degrade.  A
    `latest_obs_id` not locatable, or a located obs whose event_id != CSV
    event_id, or event_json unusable -> degrade (never surface mismatched rich
    fields, never fall back to SQLite).
    """
    latest = row.get("latest_obs_id")
    if not latest:
        return None, "latest_obs_id empty"
    obs = index.get(latest)
    if obs is None:
        return None, f"latest_obs_id {latest!r} not locatable in archive"
    ej = obs.get("event_json")
    if not isinstance(ej, dict):
        return None, "matched observation has no usable event_json"
    if ej.get("event_id") != row.get("event_id"):
        return None, (f"matched obs event_id {ej.get('event_id')!r} != CSV "
                      f"event_id {row.get('event_id')!r}")
    rich, err = _rich_fields(obs)
    if err:
        return None, err
    return rich, None


# --------------------------------------------------------------------------- #
# Display helpers (design §7 / §8): presentation only, never edits source.
# --------------------------------------------------------------------------- #

def _val(value: Any) -> str:
    """Return a display string; empty/None -> 「未提供」."""
    if value is None:
        return _UNKNOWN_LABEL
    if isinstance(value, str):
        if value.strip() == "":
            return _UNKNOWN_LABEL
        return value
    s = str(value)
    return s if s.strip() != "" else _UNKNOWN_LABEL


def _ticket_display(row: dict) -> str:
    """Map CSV ticket_status to fixed display text (§8.1, tightened by S12).

    Only ``ticket_status == "ON_SALE"`` may display the saleable phrase, which
    now carries the S12-C boundary note 「以购票页为准」(source-reported, not a
    purchase-success promise).  `FREE_RESERVATION` keeps its existing 需预约
    semantics.  `UNKNOWN` and every unrecognised / other status map to the
    S12-C neutral wording 「票务状态暂未确认」.  **Judgement logic is unchanged**:
    never converts UNKNOWN -> saleable and never echoes `ticket_label` as a
    saleable basis.
    """
    status = row.get("ticket_status")
    if status == "ON_SALE":
        return "来源报告可售（以购票页为准）"
    if status == "FREE_RESERVATION":
        return "需预约"
    # UNKNOWN and every unrecognised / other status -> neutral unknown wording.
    return "票务状态暂未确认"


def _program_summary(program: str, limit: int) -> str:
    """Truncate the program for the listing摘要 (display-only, §7.4)."""
    if program is None:
        return _UNKNOWN_LABEL
    program = str(program)
    if len(program) <= limit:
        return program
    return program[:limit] + "…（完整节目见详细视图）"


# Single-line inline fields must never be able to inject structure.  We escape
# the characters that Markdown interprets to open headings/lists/emphasis/code
# and fold newlines/carriage returns into a space so a value cannot fabricate a
# new line, list item or heading (review finding #2 / #3).
_MD_CONTROL_ESCAPES = {
    "\\": "\\\\",
    "`": "\\`",
    "*": "\\*",
    "_": "\\_",
    "#": "\\#",
    ">": "\\>",
    "[": "\\[",
    "]": "\\]",
    "~": "\\~",
}


def _markdown_escape(text: Any) -> str:
    """Safely render a value as a single inline Markdown line.

    Never lets the value introduce a heading/line-break/list/blockquote/code
    span or a *raw HTML tag*: newlines fold to a space; `&`, `<`, `>`, `"` are
    HTML-entity-escaped FIRST (so values like ``<img ...>`` cannot form a raw
    HTML tag); Markdown control characters are then backslash escaped.  ``|``
    is escaped too (keeps tables safe if the output is ever wrapped).
    """
    if text is None:
        return ""
    s = str(text)
    s = s.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    # HTML-escape before Markdown escaping so the produced entities are not
    # themselves reinterpreted and raw HTML cannot leak through.
    s = (s.replace("&", "&amp;")
           .replace("<", "&lt;")
           .replace(">", "&gt;")
           .replace('"', "&quot;"))
    out = []
    for ch in s:
        out.append(_MD_CONTROL_ESCAPES.get(ch, ch))
    # ``|`` escaped last on the folded string.
    return "".join(out).replace("|", "\\|")


def _max_backtick_run(text: str) -> int:
    longest = 0
    run = 0
    for ch in text:
        if ch == "`":
            run += 1
            if run > longest:
                longest = run
        else:
            run = 0
    return longest


def _fence_block(text: str, info: str = "") -> str:
    """Wrap a multi-line body in a fenced code block whose fence cannot collide
    with any run of backticks inside the body (preserves full text verbatim and
    stops Markdown from interpreting it as headings/lists/etc)."""
    guard = max(_max_backtick_run(text) + 1, 3)
    fence = "`" * guard
    return f"{fence}{info}\n{text}\n{fence}"


def render_markdown(rows: List[dict], index: Dict[str, dict], manifest: dict,
                    delivery_id: str, archive: Path, program_limit: int
                    ) -> str:
    """Build the full UTF-8 Markdown listing string."""
    counts = manifest["counts"]
    lines: List[str] = []
    lines.append("# 演出推荐清单\n")
    lines.append(f"- **delivery_id**: `{delivery_id}`")
    lines.append(f"- **归档目录**: `{archive}`")
    lines.append(f"- **观测总数**: {counts.get('observations')}")
    lines.append(f"- **推荐行数**: {len(rows)}")
    lines.append(f"- **重建状态**: {manifest.get('rebuild')}")

    # Present manifest info that exists, verbatim; never invent window bounds.
    # Manifest metadata is UNTRUSTED input, so its values/keys are passed
    # through the same `_markdown_escape()` as every single-line field (fold
    # newlines; Markdown + HTML-entity escaping) to prevent raw-HTML/Markdown
    # injection from a malicious manifest.
    if "local_today" in manifest:
        lines.append(f"- **local_today**: {_markdown_escape(manifest['local_today'])}")
    sc = manifest.get("status_counts")
    if isinstance(sc, dict):
        rendered = "; ".join(
            f"{_markdown_escape(k)}={_markdown_escape(v)}" for k, v in sc.items())
        lines.append(f"- **状态统计**: {rendered}")
    lines.append("")

    lines.append("## 清单摘要\n")
    for i, row in enumerate(rows, start=1):
        lines.append(f"### {i}. {_markdown_escape(_val(row.get('event_name')))}")
        lines.append(f"- 演出日期：{_markdown_escape(_val(row.get('event_date')))}")
        lines.append(f"- 演出时间：{_markdown_escape(_val(row.get('event_time')))}")
        lines.append(f"- 城市：{_markdown_escape(_val(row.get('city')))}")
        lines.append(f"- 场馆：{_markdown_escape(_val(row.get('venue')))}")
        # S1: omit the performers module entirely when the field is absent
        # (None / empty / whitespace) — no placeholder, no fabricated content.
        if not _is_blank_str(row.get("performers")):
            lines.append(f"- 演出者：{_markdown_escape(row.get('performers'))}")
        # S1: omit the program module entirely when the field is absent.
        if not _is_blank_str(row.get("program")):
            lines.append(
                f"- 节目：{_markdown_escape(_program_summary(row.get('program'), program_limit))}")
        lines.append(f"- 票务状态：{_ticket_display(row)}")
        # S3: display-only confirmed same-event marker; each member stays its
        # own row with its own source/price/ticket/url (fields are never merged).
        same_event = _same_event_group_label(row.get("event_id"))
        if same_event is not None:
            lines.append(f"- **已确认同场**：{_markdown_escape(same_event)}"
                         f"（跨来源，见另一条同场记录）")
        lines.append(f"- 来源：`{_markdown_escape(_val(row.get('source')))}`"
                     f"（`{_markdown_escape(_val(row.get('data_status')))}`）")
        lines.append("")

        rich, reason = match_row(row, index)
        if rich is None:
            lines.append("- **丰富字段**：不可用"
                         f"（原因：{_markdown_escape(reason or 'unknown')}）")
        else:
            lines.append(f"- 票价：{_markdown_escape(_val(rich.get('ticket_price')))}")
            lines.append(f"- 场馆厅别：{_markdown_escape(_val(rich.get('venue_hall')))}")
            lines.append(f"- 指挥：{_markdown_escape(_val(rich.get('conductor')))}")
            lines.append(f"- 独奏者：{_markdown_escape(_val(rich.get('soloists')))}")
            url = rich.get("source_url")
            if url:
                lines.append(f"- {_SOURCE_PAGE_LABEL}：{_markdown_escape(url)}")
            else:
                lines.append(f"- {_SOURCE_PAGE_LABEL}：{_UNKNOWN_LABEL}")
        lines.append("")

    lines.append("## 详细视图\n")
    lines.append("本段展示每条推荐的完整节目原文（按归档节目文本原样展示，不改写）。")
    lines.append("")
    for i, row in enumerate(rows, start=1):
        lines.append(f"### {i}. {_markdown_escape(_val(row.get('event_name')))}")
        # S1: omit the full-program module entirely when program is absent
        # (None / empty / whitespace) — no placeholder, no fabricated content.
        if not _is_blank_str(row.get("program")):
            lines.append(f"- 节目（完整）：")
            lines.append("")
            # multi-line original program shown verbatim inside a safe fence so
            # its control characters cannot be interpreted as Markdown, while
            # the full original text is preserved.
            lines.append(_fence_block(str(row.get("program"))))
        lines.append("")

    return "\n".join(lines) + "\n"


def render(archive_dir: str | Path, out_dir: str | Path | None = None,
           program_limit: int = DEFAULT_PROGRAM_LIMIT) -> dict:
    """Render one archive to a UTF-8 Markdown file outside the archive.

    Returns a dict:
      ok=True  -> {status:"OK", output_path, delivery_id, rows, ...}
      ok=False -> {status: <ERROR_*>, detail}
    """
    if program_limit < 0:
        return _error("ERROR_ARCHIVE_INVALID",
                      f"program-limit must be >= 0, got {program_limit}")

    archive, delivery_id, err = resolve_archive(archive_dir)
    if err:
        return err
    manifest, err = read_manifest(archive, delivery_id)
    if err:
        return err
    rows, _, err = read_csv(archive)
    if err:
        return err
    index, err = read_observations(archive, manifest["counts"]["observations"])
    if err:
        return err

    text = render_markdown(rows, index, manifest, delivery_id, archive,
                           program_limit)

    if out_dir is None:
        out_dir = ROOT / DEFAULT_OUT_DIR_NAME / delivery_id
    out_dir = Path(out_dir)
    # --- Output/archive isolation (review finding): the resolved output dir
    # must never be equal to, or inside, the resolved archive directory.  We
    # resolve() both (following symlinks) so a --out that points at the archive
    # itself, an archive subdirectory, or a symlink into the archive is blocked.
    try:
        resolved_out = out_dir.resolve()
        resolved_archive = archive.resolve()
    except OSError as exc:
        return _error("ERROR_ARCHIVE_INVALID",
                      f"cannot resolve output/archive path: {exc}")
    if resolved_out == resolved_archive or resolved_out.is_relative_to(
            resolved_archive):
        return _error(
            "ERROR_ARCHIVE_INVALID",
            f"output dir {out_dir} resolves inside or to the archive "
            f"{archive}; refusing to write into the read-only archive")
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / "recommendations.md"
        # Final-output-file isolation (review finding): even when the output
        # *directory* is outside the archive, `recommendations.md` itself could
        # be a pre-existing symlink pointing into the archive; a plain write
        # would follow it and overwrite an archive file.  Resolve the final
        # file target (following any symlink) and refuse to write if it lands
        # inside / on the archive.  strict=False so a brand-new file resolves
        # to its own (as-yet uncreated) path harmlessly.
        resolved_file = out_file.resolve()
    except OSError as exc:
        return _error("ERROR_ARCHIVE_INVALID",
                      f"cannot prepare output {out_file}: {exc}")
    if resolved_file == resolved_archive or resolved_file.is_relative_to(
            resolved_archive):
        return _error(
            "ERROR_ARCHIVE_INVALID",
            f"output file {out_file} resolves inside or to the archive "
            f"{archive}; refusing to overwrite an archive file")
    try:
        out_file.write_text(text, encoding="utf-8")
    except OSError as exc:
        return _error("ERROR_ARCHIVE_INVALID",
                      f"cannot write output {out_file}: {exc}")

    return {
        "status": "OK",
        "ok": True,
        "delivery_id": delivery_id,
        "output_path": str(out_file),
        "rows": len(rows),
        "observations": manifest["counts"]["observations"],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Independent READ-ONLY renderer: convert one M4-S3 delivery "
                    "archive's recommendations into a UTF-8 Markdown listing.")
    parser.add_argument("--archive", required=True,
                        help="delivery archive directory (dir name = delivery_id)")
    parser.add_argument("--out",
                        help=f"output dir (default: <root>/{DEFAULT_OUT_DIR_NAME}/"
                             f"<delivery_id>/)")
    parser.add_argument("--program-limit", type=int,
                        default=DEFAULT_PROGRAM_LIMIT,
                        help=f"listing program truncation threshold "
                             f"(default {DEFAULT_PROGRAM_LIMIT})")
    args = parser.parse_args(argv)
    result = render(args.archive, args.out, args.program_limit)
    if not result.get("ok"):
        print(f"[{result['status']}] {result['detail']}", file=sys.stderr)
        return _EXIT_CODES.get(result["status"], 1)
    print(f"OK: rendered {result['rows']} recommendations "
          f"(delivery_id {result['delivery_id']}) -> {result['output_path']}")
    return _EXIT_CODES["OK"]


if __name__ == "__main__":
    raise SystemExit(main())
