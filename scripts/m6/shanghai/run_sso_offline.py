#!/usr/bin/env python3
"""BJ-SH-S2 — SSO (上海交响乐团) single-source OFFLINE integration point.

Chain (mirrors ``run_szso.py`` / ``run_shanghai_music_hall.py`` three-state
termination, M2 §3.2/§6)::

    discover(discovery_payload, today)            # pure: DiscoveryProgram list
      -> build_events(detail_payload, price, schedule_payload, program)  # List[Event]
      -> audit_log.start(source="sso", ...)       # header + fsync first
      -> RunHandle.append_event(e, observed_at)   # NDJSON event rows
      -> RunHandle.finish(outcome, emittable_count, 0, now)  # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)  # three-table SQLite

Contract / reuse (BJ-SH-S2 authorization):
  * reuses the UNCHANGED frozen ``sources.sso`` (``discover`` / ``build_events`` /
    ``parse_*``) and the frozen ``pipeline.audit_log`` / ``pipeline.sqlite_store``
    and the existing M4-S3 recommendation entry (``run_m4_s3_recommendations.py``).
  * This is the ONLY new runtime entry point for SSO this stage; it does NOT add
    an abstraction layer, does NOT implement ``run_source`` (M2 R2-4), and does
    NOT modify any existing file.
  * **OFFLINE (default, unchanged).** SSO's network functions
    (``fetch_discovery`` / ``fetch_detail`` / ``fetch_price`` / ``fetch_schedule``
    -> ``_post``) are NEVER called unless ``--real`` is passed. Offline payloads
    come from the frozen ``fixtures/sso/`` via injected fetchers (BJ-SH-S2
    behavior preserved bit-for-bit).

    * **REAL mode (``--real``).** M6-SSO: explicit real-mode entry. It calls SSO's
    existing network functions in dependency order Discovery -> Detail -> Price ->
    Schedule and feeds them through the unchanged frozen ``sources.sso.discover`` /
    ``build_events`` and the same audit_log / sqlite_store chain. Batch Schedule is
    fetched as a raw payload via the adapter's real transport (``sso._post``)
    because ``fetch_schedule`` returns a ``ScheduleResult`` that is NOT
    ``build_events``-compatible (``build_events`` runs ``parse_schedule`` itself
    and needs the raw dict, preserving the adapter's 1125 temporary-error ->
    NEEDS_CHECK recovery). One failing program is recorded and skipped; a
    discovery-level failure aborts (State A). Real mode does NOT modify
    ``sources/sso.py``, Event Schema, Frozen Core, recommendation, dedup, identity.

Three-state termination (identical to the other run_*.py, M2 §3.3):
  * State A - collect/build failed before any append: ``finish("full_failure", 0,
                page_errors>=1, now)`` (full run_meta -> query_eligible may be 1,
                but zero event rows). fall back to abort_close.
  * State B - append_event() failed mid-run: MUST ``abort_close()`` (never
                finish) -> replay=incomplete -> query_eligible=0.
  * State C - normal completion: ``finish(outcome, actual_successful_appends,
                0, now)``; events_emitted is the real count.

Discovery completeness: SSO fixture ``discovery.json`` is a single snapshot of
the future-program list; the walker/adapter does not expose a pagination cap or
an empty-page-end signal, so the source-level ``discovery`` status is reported
**UNKNOWN** (Route A-style honesty; M3-S1 §4) — we never claim Discovery COMPLETE
from a stop we cannot classify.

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
from typing import Optional


# --- Resolve the package root relative to THIS file (stable, CWD-independent).
_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import sso  # noqa: E402


# Route-A style: SSO does not expose a distinct discovery termination reason.
_DISCOVERY_STATUS_ROUTE_A = "UNKNOWN"


class _OfflineFixtures:
    """Offline fetch seam for the SSO adapter (BJ-SH-S2).

    Reads the frozen ``fixtures/sso/`` payloads and serves them by ``program_id``:

      * ``discovery.json``  -> the future-program list (``discover()`` input).
      * ``detail_*.json``   -> per-program detail payload, keyed by the
                               ``data.programId`` EMBEDDED in each fixture (NOT
                               the file name, because e.g. program 21830's detail
                               lives in ``detail_missing_html.json``).
      * ``price_*.json``    -> per-program price payload.
      * ``schedule_*.json`` -> per-program schedule payload.

    A program with no matching detail fixture cannot produce an Event and is
    skipped (honest — no fabricated event). A program with a detail but missing
    price/schedule falls through to ``build_events(detail, None, None)``, which
    the frozen adapter already marks ``NEEDS_CHECK`` (price/schedule absent).
    """

    def __init__(self, fixtures_dir: Path):
        self.discovery_payload = _load_fixture(fixtures_dir / "discovery.json")
        self._detail: dict[str, dict] = {}
        self._price: dict[str, dict] = {}
        self._schedule: dict[str, dict] = {}
        for f in sorted(fixtures_dir.glob("*.json")):
            if f.name == "discovery.json":
                continue
            payload = _load_fixture(f)
            if f.name.startswith("detail_"):
                # Detail payloads carry ``data.programId``; key by the EMBEDDED
                # id (not the file name) because e.g. program 21830's detail
                # lives in detail_missing_html.json.
                pid = _detail_program_id(payload)
                if pid is not None:
                    self._detail[pid] = payload
            elif f.name.startswith("price_"):
                # Price/schedule fixtures do NOT embed a programId (their data is
                # a list), so they are keyed by their file-name id ``price_<pid>``
                # / ``schedule_<pid>``. The frozen adapter does not need these
                # ids at runtime — only our offline seam must map them.
                pid = _file_slug(f.name[len("price_"):])
                if pid is not None:
                    self._price[pid] = payload
            elif f.name.startswith("schedule_"):
                pid = _file_slug(f.name[len("schedule_"):])
                if pid is not None:
                    self._schedule[pid] = payload

    def fetch_detail(self, program_id) -> Optional[dict]:
        return self._detail.get(str(program_id))

    def fetch_price(self, program_id) -> Optional[dict]:
        return self._price.get(str(program_id))

    def fetch_schedule(self, program_id) -> Optional[dict]:
        return self._schedule.get(str(program_id))


def _load_fixture(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"fixture not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _detail_program_id(payload: dict):
    """Embedded ``data.programId`` of a detail fixture (via the frozen parser).

    Uses ``sso.parse_detail`` so the offline key matches the adapter's own notion
    of a program id (no duplicated parsing logic here)."""
    try:
        return sso.parse_detail(payload).program_id
    except Exception:
        return None


def _file_slug(stem: str) -> Optional[str]:
    """``21756`` from ``21756.json`` (the file-name id for price/schedule)."""
    if stem.endswith(".json"):
        stem = stem[:-len(".json")]
    return stem or None


def _collect_events(seams: _OfflineFixtures, today: date) -> list:
    """Drive discovery -> build_events with injected fetchers (no network).

    Mirrors the real SSO flow's call sequence but every fetch is served from the
    frozen fixtures. Returns the list of Events for all resolvable programs."""
    programs = sso.discover(seams.discovery_payload, today)
    events: list = []
    for program in programs:
        detail = seams.fetch_detail(program.program_id)
        if detail is None:
            # No detail fixture -> cannot build an Event; skip (honest).
            continue
        price = seams.fetch_price(program.program_id)
        schedule = seams.fetch_schedule(program.program_id)
        events.extend(sso.build_events(detail, price, schedule, program))
    return events


def _collect_events_real(today: date):
    """Drive the SSO discovery->build chain against the live SSO endpoints.

    Call order (dependency-respecting)::

        sso.fetch_discovery()                 # Discovery
          -> sso.discover(payload, today)     # pure: future DiscoveryProgram list
          -> per program:
               sso.fetch_detail(pid)          # Detail
               sso.fetch_price(pid)           # Price
               sso._post(sso.SCHEDULE_PATH, query={"programId": pid})  # Schedule raw
               -> sso.build_events(...)       # Event construction (unchanged)

    Schedule is fetched as a RAW payload (not ``fetch_schedule``'s ``ScheduleResult``)
    because ``build_events`` runs ``parse_schedule`` itself and must receive the
    raw dict so the adapter's 1125 "temporarily busy" -> ``NEEDS_CHECK`` recovery
    path is honoured unchanged.

    A single program that fails (transport or parse error) is recorded in
    ``failures`` and skipped so one bad program does not abort the whole walk;
    a discovery-level failure propagates (State A abort in main).

    Returns ``(events, failures)`` where ``failures`` is ``[(program_id, reason)]``.
    """
    discovery_payload = sso.fetch_discovery()
    programs = sso.discover(discovery_payload, today)
    events: list = []
    failures: list = []
    for program in programs:
        try:
            detail = sso.fetch_detail(program.program_id)
            price = sso.fetch_price(program.program_id)
            schedule_payload = sso._post(
                sso.SCHEDULE_PATH, query={"programId": program.program_id}
            )
            events.extend(
                sso.build_events(detail, price, schedule_payload, program)
            )
        except Exception as exc:
            failures.append((program.program_id, f"{type(exc).__name__}: {exc}"))
            print(f"  REAL_SKIP program {program.program_id}: {exc}", file=sys.stderr)
    return events, failures


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "sso"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="SSO single-source Runtime: "
                    "discover -> build_events -> audit NDJSON -> SQLite. "
                    "Default = offline (injected fixtures, no network); "
                    "--real = live SSO network collection")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call SSO live network functions "
                             "(fetch_discovery/detail/price + schedule transport) "
                             "in dependency order; default offline (no network)")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/fixtures/sso)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD passed to discover(today=...); default date.today()")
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
    fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir \
        else _default_fixtures_dir()

    mode = "REAL" if args.real else "OFFLINE"
    print(f"=== run_sso_offline (BJ-SH-S2, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today.isoformat()}")

    # State any: create + fsync a fresh header BEFORE crawl I/O (audit_log.py
    # start() contract). A crash afterward leaves a replay-detectable incomplete.
    try:
        run_id, handle = audit_log.start(
            source=sso.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_sso_offline@bj-sh-s2",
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
        # 2) Discovery + Event construction. Offline: injected fixture fetchers
        #    (never any network). Real: SSO live network functions in order.
        if args.real:
            events, real_failures = _collect_events_real(today)
        else:
            seams = _OfflineFixtures(fixtures_dir)
            events = _collect_events(seams, today)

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
          f"# Route A: discovery termination reason not exposed distinctly")

    if args.real:
        print(f"REAL_MODE     : true  (# {len(real_failures)} program-level "
              f"network/parse failures recorded)")
        for pid, reason in real_failures:
            print(f"  REAL_FAIL     : program={pid} reason={reason}")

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
