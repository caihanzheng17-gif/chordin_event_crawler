#!/usr/bin/env python3
"""M4-S4-S1 — thin publisher: M4-S3 recommendations -> stable read-only delivery.

Reuses ``run_m4_s3_recommendations.run()`` VERBATIM (zero changes to it, to
``recommendation_filter``, ``sqlite_store`` or any frozen object). This script
does NOT re-implement rebuild / filtering / crossover logic. It only:

  1. parses repeatable ``--input source=evidence_level=path`` + optional ``--today``;
  2. generates a unique ``delivery_id``;
  3. creates the immutable archive dir ``M4_S3_RUNS/<delivery_id>/``;
  3b. REFUSES publishing if ``M4_S3_RUNS/<delivery_id>`` already exists (before
      run()); an existing archive is never re-entered or overwritten;
  4. calls the existing ``run(inputs, archive_dir, today)``;
  5. gates on ``manifest["rebuild"] == "PASS"``;
  6. confirms the CSV exists;
  7. copies the input NDJSON into ``M4_S3_RUNS/<delivery_id>/inputs/``;
  8. writes a complete ``current_run.json`` to a TEMP file;
  9. ``os.replace``-es it atomically onto ``M4_S3_CURRENT/current_run.json``.

Only a complete PASS run ever updates the pointer. On any failure the old
pointer and all historical archives are preserved, nothing is deleted or
overwritten, and the process exits non-zero. No retry / lock / queue / recovery
framework is introduced.

Concurrency constraint: this publisher requires a SINGLE publisher running
SERIALLY. Multiple simultaneous publish processes are NOT supported (they would
race on the fixed ``current_run.json.tmp`` and last-writer-wins on the pointer).
No concurrency control code is added; the single-publisher rule is an explicit
operating constraint.

Design authority: M4-S4-S1-R1 (READY_FOR_REVIEW), task M4-S4-S1 §1-§3.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

# --- Resolve paths relative to THIS file (stable, CWD-independent). ---------
# This script lives at <project_root>/scripts/, so parents[1] == project root.
ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "chordin_event_crawler"
SCRIPTS = ROOT / "scripts"

sys.path.insert(0, str(PKG))
sys.path.insert(0, str(SCRIPTS))

import run_m4_s3_recommendations as rm  # noqa: E402
from pipeline import recommendation_filter as rf  # noqa: E402

RUNS_DIR_NAME = "M4_S3_RUNS"
CURRENT_DIR_NAME = "M4_S3_CURRENT"
POINTER_NAME = "current_run.json"
POINTER_TMP_NAME = "current_run.json.tmp"


class PublishError(Exception):
    """A publish-step failure; never updates the pointer. Carries an exit code."""

    def __init__(self, message: str, code: int):
        super().__init__(message)
        self.code = code


def _delivery_id(now=None) -> str:
    """Unique per-run archive id (local timestamp, second granularity).

    Overridable via ``--delivery-id`` for deterministic tests / manual reruns;
    the CLI guarantees uniqueness by default with second+microsecond precision.
    """
    base = (now or datetime.now().astimezone()).strftime("%Y%m%d-%H%M%S-%f")
    return base


def _default_today() -> date:
    """Event-city local today, mirroring ``run_m4_s3_recommendations.main()``.

    This is NOT copying window logic — the 30-day window check stays inside the
    frozen ``recommendation_filter``; we only supply the same explicit baseline
    ``main()`` uses so ``manifest.local_today`` is a real date, never "None".
    """
    return rf.local_today("深圳")


def publish(inputs, root: Path, today=None, delivery_id: str | None = None) -> dict:
    """Run a full publish into ``root`` (project root) and return the pointer.

    ``inputs`` is ``list[(ndjson_path, source, evidence_level)]`` exactly as
    ``run_m4_s3_recommendations.run()`` expects. ``today`` defaults to the
    event-city local date (see ``_default_today``). Raises ``PublishError`` on
    any failure WITHOUT touching ``M4_S3_CURRENT/current_run.json``.

    ``root`` is a parameter (not the module ROOT) so tests can isolate output
    in tmp dirs; the CLI passes the real project ROOT.
    """
    root = Path(root)
    runs_dir = root / RUNS_DIR_NAME
    current_dir = root / CURRENT_DIR_NAME

    if today is None:
        today = _default_today()
    run_id = delivery_id or _delivery_id()

    archive = runs_dir / run_id  # run() mkdirs it (parents=True, exist_ok=True)

    # 3b) Immutable-archive conflict guard: a delivery_id that already exists must
    # NEVER be re-entered (run() uses mkdir(exist_ok=True) + overwrite writes, so a
    # collision would silently clobber a historical archive). Refuse BEFORE run(),
    # leave both the existing archive and the current pointer untouched.
    if archive.exists():
        raise PublishError(
            f"delivery_id archive already exists: {archive}; refusing to "
            f"overwrite (immutable run)", code=3)

    # 4) Reuse the accepted recommendation chain (rebuild + frozen filter), no copy.
    try:
        manifest = rm.run(inputs, archive, today)
    except Exception as exc:  # any run()/rebuild/filter failure -> not published
        raise PublishError(f"run() failed: {exc}", code=4) from exc

    # 5) Only a PASS rebuild is a complete delivery.
    if manifest.get("rebuild") != "PASS":
        raise PublishError(
            f"rebuild={manifest.get('rebuild')!r} != PASS; not publishing", code=5)

    # 6) The CSV must be present in the archive with the manifest (same run).
    csv_path = archive / "m4_s3_recommendations.csv"
    manifest_path = archive / "m4_s3_manifest.json"
    if not csv_path.is_file():
        raise PublishError("CSV missing from archive; not publishing", code=6)
    if not manifest_path.is_file():
        raise PublishError("manifest missing from archive; not publishing", code=6)

    # 7) Copy the input NDJSON as independent audit evidence into inputs/.
    inputs_dir = archive / "inputs"
    try:
        inputs_dir.mkdir(parents=True, exist_ok=True)
        names = set()
        for p, src, _lvl in inputs:
            name = Path(p).name
            if name.casefold() in names:          # reuse run()'s dedup rule
                name = f"{src}_{name}"
            names.add(name.casefold())
            shutil.copyfile(p, inputs_dir / name)
    except Exception as exc:
        raise PublishError(f"input copy failed: {exc}", code=7) from exc

    # 8) Prepare the complete pointer; paths are RELATIVE to project root.
    rel = lambda *parts: str(Path(*parts).as_posix())  # noqa: E731, /-separated
    pointer = {
        "delivery_id": run_id,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "local_today": str(manifest.get("local_today")),
        "window_days": rf.WINDOW_DAYS,
        "csv_path": rel(RUNS_DIR_NAME, run_id, "m4_s3_recommendations.csv"),
        "manifest_path": rel(RUNS_DIR_NAME, run_id, "m4_s3_manifest.json"),
        "inputs_dir": rel(RUNS_DIR_NAME, run_id, "inputs"),
    }

    # 9) Atomic single-file pointer update: write temp, then os.replace.
    try:
        current_dir.mkdir(parents=True, exist_ok=True)
        tmp = current_dir / POINTER_TMP_NAME
        tmp.write_text(json.dumps(pointer, ensure_ascii=False, indent=2),
                       encoding="utf-8")
        os.replace(tmp, current_dir / POINTER_NAME)
    except Exception as exc:
        raise PublishError(f"pointer write failed: {exc}", code=9) from exc

    print(f"PUBLISHED delivery_id={run_id} -> {current_dir / POINTER_NAME}")
    return pointer


def _parse_date(text: str) -> date:
    return datetime.strptime(text, "%Y-%m-%d").date()


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="Publish M4-S3 recommendations as a stable read-only "
                    "current delivery (M4-S4-S1).")
    parser.add_argument("--input", action="append", default=[],
                        required=True,
                        help="source=evidence_level=path (repeatable)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD baseline for the 30-day window; "
                             "defaults to event-city local today")
    parser.add_argument("--delivery-id", default=None,
                        help="explicit delivery_id (default: local timestamp)")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    inputs = []
    for item in args.input:
        source, level, path = item.split("=", 2)
        inputs.append((Path(path), source, level))
    today = _parse_date(args.today) if args.today else None
    try:
        publish(inputs, ROOT, today=today, delivery_id=args.delivery_id)
    except PublishError as exc:
        print(f"PUBLISH_ERROR code={exc.code}  {exc}", file=sys.stderr)
        return exc.code
    except Exception as exc:  # unexpected; never update pointer
        print(f"PUBLISH_ERROR  {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
