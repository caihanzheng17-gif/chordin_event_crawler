#!/usr/bin/env python3
"""BJ-SH-S1 — Shanghai Concert Hall (凯迪拉克·上海音乐厅) single-source offline integration.

Chain (mirrors ``run_leyou_shanghai.py`` / ``run_szso.py`` three-state
termination, M2 §3.2/§6)::

    id_walk(start=..., future_only=..., fetch=...)     # List[Event]
      -> audit_log.start(source="上海音乐厅", ...)       # header + fsync first
      -> RunHandle.append_event(e, observed_at)         # NDJSON event rows
      -> RunHandle.finish(outcome, emittable_count, ...)  # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)        # three-table SQLite

Contract / reuse (BJ-SH-S1 authorization):
  * reuses the UNCHANGED frozen ``sources.shanghai_music_hall`` (id_walk /
    build_events), ``pipeline.audit_log``, ``pipeline.sqlite_store``, and the
    existing M4-S3 recommendation entry (``run_m4_s3_recommendations.py``).
  * This is the ONLY new runtime entry point for 上海音乐厅; it does NOT add an
    abstraction layer, does NOT implement ``run_source`` (M2 R2-4), and does NOT
    modify any existing file.
  * OFFLINE-ONLY for this stage: ``--offline`` injects a fixture-driven ``fetch``
    into ``id_walk`` so NO network is ever touched. The default online path is
    kept only as a future manual-smoke extension and is NOT part of this
    delivery (offline-first, M2 §7).

Three-state termination (identical to the other run_*.py, M2 §3.3):
  * State A - collect failed before any append: ``finish("full_failure", 0,
                page_errors>=1, now)`` (full run_meta -> query_eligible may be 1,
                but zero event rows). fall back to abort_close.
  * State B - append_event() failed mid-run: MUST ``abort_close()`` (never
                finish) -> replay=incomplete -> query_eligible=0.
  * State C - normal completion: ``finish(outcome, actual_successful_appends,
                0, now)``; events_emitted is the real count.

Discovery termination reason: ``id_walk`` stops when it hits
``empty_limit`` consecutive non-resolving ids (its defined stop); the walker
does not expose a distinct cap_reached/empty_page_end signal beyond that, so the
source-level ``discovery`` status is reported **UNKNOWN** (Route A-style honesty
— we never claim Discovery COMPLETE from a stop we cannot classify).

``query_eligible`` follows M2 §3.1/§4.3: complete run_meta + no corruption — NOT
a sign that events are recommendable (recommendability is decided downstream).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path


# --- Resolve the package root relative to THIS file (stable, CWD-independent).
_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import shanghai_music_hall as smh  # noqa: E402


# Route-A style: id_walk does not expose a distinct discovery termination reason.
_DISCOVERY_STATUS_ROUTE_A = "UNKNOWN"


class _OfflineFixtures:
    """Offline fetch seam: map project id -> fixture detail payload.

    ``detail_<id>.json`` fixtures resolve to real projects. ``detail_enoent.json``
    (code 50000, no data) is the canonical "non-resolving id" response used for
    every id NOT in the map, which drives ``id_walk``'s consecutive-empty stop.
    """

    def __init__(self, fixtures_dir: Path):
        self._by_id: dict[int, dict] = {}
        self._enoent = _load_fixture(fixtures_dir / "detail_enoent.json")
        for f in sorted(fixtures_dir.glob("detail_*.json")):
            if f.name == "detail_enoent.json":
                continue
            payload = _load_fixture(f)
            project_id = _project_id(payload)
            if project_id is not None:
                # multiple fixtures for the same id (e.g. detail_689 single +
                # detail_multi) -> later file wins; document in offline mode.
                self._by_id[project_id] = payload

    def fetch(self, project_id) -> dict:
        return self._by_id.get(int(project_id), self._enoent)


def _load_fixture(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"fixture not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _project_id(payload: dict):
    try:
        data = payload.get("data") or {}
        raw = data.get("project") or {}
        return int(raw.get("id"))
    except (TypeError, ValueError):
        return None


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "music_hall"


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="Shanghai Concert Hall single-source Runtime: "
                    "id_walk -> audit NDJSON -> SQLite (offline-first)")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--offline", action="store_true",
                        help="offline mode: inject fixture-driven id_walk fetch (no network)")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/fixtures/music_hall)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD passed to id_walk(today=...); default date.today()")
    parser.add_argument("--start", type=int, default=1,
                        help="id-walk starting project id (default 1)")
    parser.add_argument("--empty-limit", type=int, default=None,
                        help="id-walk consecutive-empty stop (default module constant)")
    parser.add_argument("--future-only", action="store_true", default=True,
                        help="id_walk keeps only events >= today (default True)")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    audit_dir = Path(args.audit_dir)
    out_db = args.out
    today = _parse_today(args.today)

    print(f"=== run_shanghai_music_hall (BJ-SH-S1) ===")
    print(f"  offline    : {args.offline}")
    print(f"  audit-dir  : {audit_dir}")
    print(f"  out        : {out_db}")
    print(f"  today      : {today.isoformat()}")
    print(f"  start      : {args.start}")
    print(f"  future_only: {args.future_only}")

    # State any: create + fsync a fresh header BEFORE crawl I/O (audit_log.py
    # start() contract). A crash afterward leaves a replay-detectable incomplete.
    try:
        run_id, handle = audit_log.start(
            source=smh.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_shanghai_music_hall@bj-sh-s1",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    events = None
    try:
        # 2) Whole-catalogue id_walk. Offline injection point.
        if args.offline:
            fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir \
                else _default_fixtures_dir()
            seams = _OfflineFixtures(fixtures_dir)
            loaded_ids = sorted(seams._by_id.keys())
            print(f"  OFFLINE fixtures loaded ids : {loaded_ids} "
                  f"(mean every other id -> enoent/non-resolving)")
            events = smh.id_walk(start=args.start, future_only=args.future_only,
                                 fetch=seams.fetch, today=today,
                                 empty_limit=args.empty_limit)
        else:
            events = smh.id_walk(start=args.start, future_only=args.future_only,
                                 today=today, empty_limit=args.empty_limit)

        # 3) Append each Event; count actual successful appends (State C honesty).
        events_written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            events_written += 1

        # 4) Normal completion (State C).
        outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {events_written}")

    except Exception as exc:
        # Unified single termination point (M2 §3.3).
        terminated = None
        if events is None:
            # State A: collect failed before any append -> explicit full_failure.
            try:
                handle.finish("full_failure", 0, 1, audit_log.now_local_iso())
                terminated = "state_a_full_failure"
            except Exception:
                try:
                    handle.abort_close()
                    terminated = "state_a_abort"
                except Exception:
                    terminated = "state_a_abort_failed"
        else:
            # State B / any append-or-later failure -> abort, never finish.
            try:
                handle.abort_close()
                terminated = "state_b_abort"
            except Exception:
                terminated = "state_b_abort_failed"
        print(f"RUN_ERROR      : {exc}", file=sys.stderr)
        print(f"TERMINATION    : {terminated}", file=sys.stderr)
        return 3

    print(f"DISCOVERY     : {_DISCOVERY_STATUS_ROUTE_A}  "
          f"# Route A: id_walk stop reason not exposed distinctly")

    # 5) In-process rebuild (no subprocess; M2 §5).
    try:
        result = sqlite_store.rebuild(audit_dir, out_db)
    except Exception as exc:
        print(f"REBUILD_ERROR  : {exc}", file=sys.stderr)
        print("target DB left untouched (temp cleaned, nothing replaced)",
              file=sys.stderr)
        return 2

    print(f"REBUILD_STATUS=OK")
    print(f"  runs_rebuilt     = {result.runs_rebuilt}")
    print(f"  files_skipped    = {result.files_skipped}")
    print(f"  observations     = {result.observations}")
    print(f"  events_projected = {result.events_projected}")
    for w in result.warnings:
        print(f"  WARNING skipped {w.ndjson_path}: {w.reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
