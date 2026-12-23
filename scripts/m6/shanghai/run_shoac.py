#!/usr/bin/env python3
"""M7-SHOAC — 上海东方艺术中心 (Shanghai Oriental Art Center) single-source
runtime entry point (minimal integration).

Chain (mirrors ``run_sso_offline.py`` / ``run_shanghai_music_hall.py``
three-state termination, M2 §3.2/§3.3/§6)::

    discover(discovery_payload)                         # pure: DiscoveredShow list
      -> per project: parse_show_detail_to_events(detail, discovered)
                                                       # one Event per session
      -> audit_log.start(source="SHOAC", ...)          # header + fsync first
      -> RunHandle.append_event(e, observed_at)        # NDJSON event rows
      -> RunHandle.finish(outcome, emitted, 0, now)    # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)       # three-table SQLite

Contract / reuse (M7 authorization):
  * reuses the UNCHANGED building blocks ``sources/shoac`` (``discover`` /
    ``parse_show_detail_to_events`` / ``DiscoveredShow`` / ``fetch_*``) and the
    frozen ``pipeline.audit_log`` / ``pipeline.sqlite_store``, and the existing
    M4-S3 recommendation entry (``run_m4_s3_recommendations.py``) unchanged.
  * This is the ONLY new runtime entry point for SHOAC this stage; it does NOT
    add an abstraction layer, does NOT implement ``run_source``, does NOT modify
    any existing file, and does NOT add a new generic framework.

  * **OFFLINE (default)**. SHOAC's network functions (``fetch_discovery`` /
    ``fetch_show_detail``) are NEVER called unless ``--real`` is passed. Offline
    payloads come from ``fixtures/shoac/`` via an injected fetch seam:
      * ``discovery.json``                       -> ``discover()`` input (rows).
      * ``detail_<projectId>.json``              -> per-project detail keyed by
        the file-name projectId (the detail JSON does not embed a projectId, so
        the offline seam keys by file name — mirroring SSO's price/schedule
        seam). A project with no matching detail fixture is skipped (honest,
        no fabricated event).

  * **REAL mode (``--real``)**. Calls SHOAC's live network functions in
    dependency order Discovery -> per-project Show-detail, feeding the same
    ``sources.shoac`` parsing chain + audit_log/sqlite chain unchanged. A single
    project that fails is recorded and skipped; a discovery-level failure aborts
    (State A). Real mode does NOT modify ``sources/shoac.py``, Event Schema,
    Frozen Core, recommendation, dedup, identity, or the Review Layer.

Three-state termination (identical to the other run_*.py, M2 §3.3):
  * State A - collect/build failed before any append: ``finish("full_failure", 0,
                page_errors>=1, now)`` and fall back to ``abort_close()``.
  * State B - append_event() failed mid-run: MUST ``abort_close()`` (never
                finish) -> replay=incomplete -> query_eligible=0.
  * State C - normal completion: ``finish(outcome, actual_successful_appends,
                0, now)``; events_emitted is the real count.

Discovery completeness: the Discovery endpoint returns the in-sale catalogue in
one page (size=100), but the adapter/script does not expose a distinct
end-of-list termination signal to prove an empty tail, so source-level
``discovery`` status is reported **UNKNOWN** (Route A-style honesty, mirroring
SSO) — we never claim Discovery COMPLETE from a stop we cannot classify.

``query_eligible`` follows M2 §3.1/§4.3: complete run_meta + no corruption — NOT
a sign that events are recommendable (recommendability is decided downstream by
the frozen ``recommend.is_recommendable`` and ``recommendation_filter``).

Known limitation (M7 preflight, product-accepted): SHOAC does not expose
structured program/performers/conductor/soloists, so music_scope is derived from
the title only and a handful of chorus-titled events may classify as CLASSICAL
(星河旅馆/向未来·春天少年/花样年华). This script preserves the raw classifier
output and does NOT alter music_scope.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Optional

# --- Resolve the package root relative to THIS file (stable, CWD-independent).
_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import shoac  # noqa: E402


# Route-A style: SHOAC single-page Discovery does not expose a distinct
# discovery termination reason (same honesty as SSO).
_DISCOVERY_STATUS_ROUTE_A = "UNKNOWN"


class _OfflineFixtures:
    """Offline fetch seam for the SHOAC adapter.

    Serves the frozen ``fixtures/shoac/`` payloads:
      * ``discovery.json``            -> ``discover()`` input.
      * ``detail_<projectId>.json``   -> per-project show-detail keyed by the
        FILE-NAME projectId (the detail JSON does not embed a projectId, so the
        seam keys by file name, mirroring SSO's price/schedule seam).
      * ``project_detail_<projectId>.json`` -> per-project project-detail keyed
        the same way (source of the repertoire block, optional). A project with
        no project-detail fixture simply yields an empty program — its session
        events are still produced (honest, no fabricated program).

    A project with no matching show-detail fixture cannot produce an Event and is
    skipped (honest — no fabricated event).
    """

    def __init__(self, fixtures_dir: Path):
        self.discovery_payload = _load_fixture(fixtures_dir / "discovery.json")
        self._detail: dict[str, dict] = {}
        self._project_detail: dict[str, dict] = {}
        for f in sorted(fixtures_dir.glob("detail_*.json")):
            if f.name.startswith("project_detail_"):
                continue
            pid = _file_slug(f.name[len("detail_"):])
            if pid is not None:
                self._detail[pid] = _load_fixture(f)
        for f in sorted(fixtures_dir.glob("project_detail_*.json")):
            pid = _file_slug(f.name[len("project_detail_"):])
            if pid is not None:
                self._project_detail[pid] = _load_fixture(f)

    def fetch_show_detail(self, project_id) -> Optional[dict]:
        return self._detail.get(str(project_id))

    def fetch_project_detail(self, project_id) -> Optional[dict]:
        return self._project_detail.get(str(project_id))


def _load_fixture(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"fixture not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _file_slug(stem: str) -> Optional[str]:
    """``1291426021638946816`` from ``detail_1291426021638946816.json``."""
    if stem.endswith(".json"):
        stem = stem[:-len(".json")]
    return stem or None


def _offline_program_for(seams: _OfflineFixtures, project_id) -> Optional[str]:
    """Best-effort repertoire block for a project (offline). project-detail is
    fetched at most once per project (dict keyed by project_id)."""
    project_detail = seams.fetch_project_detail(project_id)
    if not isinstance(project_detail, dict):
        return None
    return shoac.extract_program(project_detail)


def _collect_events(seams: _OfflineFixtures) -> list:
    """Drive discovery -> per-project detail parsing with injected fetchers.

    Returns all Events across resolvable projects (one Event per session)."""
    events: list = []
    for discovered in shoac.discover(seams.discovery_payload):
        detail = seams.fetch_show_detail(discovered.project_id)
        if detail is None:
            # No detail fixture -> cannot build an Event; skip (honest).
            continue
        program = _offline_program_for(seams, discovered.project_id)
        events.extend(
            shoac.parse_show_detail_to_events(
                detail, discovered, program=program)
        )
    return events


def _collect_events_real():
    """Drive the SHOAC discovery->detail chain against the live endpoints.

    Dependency order::
        shoac.fetch_discovery()                # Discovery (1 page, in-sale)
          -> shoac.discover(payload)           # pure: DiscoveredShow list
          -> per project:
               shoac.fetch_show_detail(project_id)   # Show detail (sessions)
               [project-detail, at most once per project_id] -> extract_program
               -> shoac.parse_show_detail_to_events(detail, discovered, program=…)

    Per-project dedup: each project_id in the discovery set is processed once, so
    its project-detail is requested exactly once. A project-detail failure only
    drops the optional program — the session events are still emitted; a show-
    detail failure is recorded and the project's events are skipped. A discovery-
    level failure propagates (State A abort in main).

    Returns ``(events, failures)`` where ``failures`` is ``[(project_id, reason)]``.
    """
    discovery_payload = shoac.fetch_discovery()
    events: list = []
    failures: list = []
    for discovered in shoac.discover(discovery_payload):
        try:
            detail = shoac.fetch_show_detail(discovered.project_id)
            if detail is None:
                failures.append((discovered.project_id, "show-detail returned no data"))
                continue
            program = None
            try:
                project_detail = shoac.fetch_project_detail(discovered.project_id)
                program = shoac.extract_program(project_detail)
            except Exception as exc:
                # Project-detail is optional enrichment: a failure must NOT lose
                # the session events — program stays None (honest).
                failures.append(
                    (discovered.project_id,
                     f"project-detail program skipped: {type(exc).__name__}: {exc}"))
            events.extend(
                shoac.parse_show_detail_to_events(
                    detail, discovered, program=program)
            )
        except Exception as exc:
            failures.append(
                (discovered.project_id, f"{type(exc).__name__}: {exc}"))
            print(f"  REAL_SKIP project {discovered.project_id}: {exc}",
                  file=sys.stderr)
    return events, failures


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "shoac"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="SHOAC single-source Runtime: "
                    "discover -> parse_show_detail -> audit NDJSON -> SQLite. "
                    "Default = offline (injected fixtures, no network); "
                    "--real = live SHOAC network collection")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call SHOAC live network functions; "
                             "default offline (no network)")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/fixtures/shoac)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD (informational; DiscoveredShow has no "
                             "per-run today gate)")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    audit_dir = Path(args.audit_dir)
    out_db = args.out
    fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir \
        else _default_fixtures_dir()

    mode = "REAL" if args.real else "OFFLINE"
    print(f"=== run_shoac (M7, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")

    # State any: create + fsync a fresh header BEFORE any crawl (audit_log.start
    # contract). A crash afterward leaves a replay-detectable incomplete.
    try:
        run_id, handle = audit_log.start(
            source=shoac.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_shoac@m7",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    events = None
    real_failures = []
    try:
        if args.real:
            events, real_failures = _collect_events_real()
        else:
            seams = _OfflineFixtures(fixtures_dir)
            events = _collect_events(seams)

        events_written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            events_written += 1

        outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {events_written}")

    except Exception as exc:
        terminated = None
        if events is None:
            # State A: collect failed before any append.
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
          f"# Route A: discovery termination reason not exposed distinctly")

    if args.real:
        print(f"REAL_MODE     : true  (# {len(real_failures)} project-level "
              f"network/parse failures recorded)")
        for pid, reason in real_failures:
            print(f"  REAL_FAIL     : project={pid} reason={reason}")

    # 5) In-process rebuild (no subprocess; M2 §5).
    try:
        result = sqlite_store.rebuild(audit_dir, out_db)
    except Exception as exc:
        print(f"REBUILD_ERROR  : {exc}", file=sys.stderr)
        print("target DB left untouched (temp cleaned, nothing replaced)",
              file=sys.stderr)
        return 2

    print("REBUILD_STATUS=OK")
    print(f"  runs_rebuilt     = {result.runs_rebuilt}")
    print(f"  files_skipped    = {result.files_skipped}")
    print(f"  observations     = {result.observations}")
    print(f"  events_projected = {result.events_projected}")
    for w in result.warnings:
        print(f"  WARNING skipped {w.ndjson_path}: {w.reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
