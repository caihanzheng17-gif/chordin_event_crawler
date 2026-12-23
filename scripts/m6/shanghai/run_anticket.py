#!/usr/bin/env python3
"""ANTICKET — 上海大剧院/上海大歌剧院 (Shanghai Grand Theatre / Opera House)
shared white-label ticket-backend single-source runtime entry.

Chain (mirrors ``run_shoac.py`` / ``run_kajimoto.py`` / ``run_sso_offline.py``
three-state termination, M2 §3.2/§3.3/§6)::

    discover(discovery_payload)          # pure: List[DiscoveredProgram]
      -> per program:
           parse_detail(detail, program)          # DiscoveredProgram (enriched)
           parse_program_metadata(detail)         # {program, performers}
           parse_session_dates(dates_payload)     # List[date]
           -> per date:
                parse_sessions(sessions_payload)  # List[dict] (one per show)
                -> sessions_to_events(program, sessions, metadata, date)
                                                    # one Event per session
      -> audit_log.start(source="anticket", ...)  # header + fsync first
      -> RunHandle.append_event(e, observed_at)    # NDJSON event rows
      -> RunHandle.finish(outcome, emitted, 0, now)  # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)   # three-table SQLite

Contract / reuse (Shanghai coverage authorization):
  * reuses the UNCHANGED building blocks ``sources.anticket`` (``discover`` /
    ``parse_detail`` / ``parse_program_metadata`` / ``parse_session_dates`` /
    ``parse_sessions`` / ``sessions_to_events`` / ``DiscoveredProgram`` /
    ``fetch_*``) and the frozen ``pipeline.audit_log`` / ``pipeline.sqlite_store``.
    This is the ONLY new runtime entry point for ANTICKET this stage; it does NOT
    add an abstraction layer, does NOT implement ``run_source``, does NOT modify
    any existing file, and does NOT add a new generic framework.

  * **OFFLINE (default)**. ANTICKET's network functions (``fetch_discovery`` /
    ``fetch_detail`` / ``fetch_session_dates`` / ``fetch_sessions``) are NEVER
    called unless ``--real`` is passed. Offline payloads come from
    ``fixtures/anticket/`` via an injected fetch seam:
      * ``anticket_discovery.json``        -> ``discover()`` input (the in-sale
        catalogue).
      * ``anticket_detail.json``           -> per-program detail, keyed by the
        embedded ``data.programId`` (the fixture embeds its own programId). A
        discovery program whose id has no matching detail fixture cannot build a
        schedule and is skipped (honest — no fabricated event).
      * ``anticket_schedule_dates.json``   -> ``parse_session_dates()`` input.
      * ``anticket_schedule.json``         -> ``parse_sessions()`` input.
    The schedule-dates/sessions fixtures are single files (not split per
    program), and are only consumed for the program that resolves a detail
    fixture — matching how the offline set is aligned.

  * **REAL mode (``--real``)**. Calls ``sources.anticket.fetch_*()`` against the
    live shared backend in dependency order Discovery -> per-program detail /
    session-dates / per-date sessions, feeding the same parse + audit/sqlite
    chain unchanged. A single program that fails is recorded and skipped; a
    discovery-level failure aborts (State A). Real mode does NOT modify
    ``sources/anticket.py``, Event Schema, Frozen Core, recommendation, dedup,
    identity, or the Review Layer.

Three-state termination (identical to the other run_*.py, M2 §3.3):
  * State A - collect/build failed before any append: ``finish("full_failure", 0,
                page_errors>=1, now)`` and fall back to ``abort_close()``.
  * State B - append_event() failed mid-run: MUST ``abort_close()`` (never
                finish) -> replay=incomplete -> query_eligible=0.
  * State C - normal completion: ``finish(outcome, actual_successful_appends,
                0, now)``; events_emitted is the real count.

Discovery completeness: the shared backend Discovery endpoint returns the
in-sale catalogue in one payload but does not expose a distinct end-of-list
termination signal, so source-level ``discovery`` status is reported **UNKNOWN**
(Route A-style honesty, mirroring SSO/SHOAC/KAJIMOTO) — we never claim
Discovery COMPLETE from a stop we cannot classify.

``query_eligible`` follows M2 §3.1/§4.3: complete run_meta + no corruption — NOT
a sign that events are recommendable (recommendability is decided downstream by
the frozen ``recommend.is_recommendable`` / ``recommendation_filter``).

Known limitation (product-accepted): the shared backend can be gated by the
1125 ticket-backend outage on the per-show ticket endpoint
(``listScheduleByDate``). This script preserves the adapter's raw semantics and
does NOT paper over or invent coverage, but it DOES decouple ticket failure
from Event construction:

* The Discovery ``getHotProgramList`` row is itself one named show carrying a
  concrete date/time/venue/hall/city (independent of the ticket endpoint).
* When the ticket/session interface is unavailable (business-code e.g. 1125)
  but the show was already discovered, ``_collect_events_real`` keeps that
  ONE confirmed show via ``anticket.discovered_show_fallback_events`` with
  ``ticket_status=UNKNOWN`` (never guessed ON_SALE/SOLD_OUT), instead of
  dropping the program. Non-ticket fields (price/remaining/on-sale/purchase
  link) are left absent for later backfill.
* A show is NEVER fabricated: the fallback only emits when the Discovery row
  actually carried a concrete ``start_time``; otherwise the program is skipped.
"""
from __future__ import annotations

import argparse
import json
import os
import re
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
from chordins_core.sources import anticket  # noqa: E402


# Route-A style: ANTICKET single-page Discovery does not expose a distinct
# discovery termination reason (same honesty as SSO/SHOAC/KAJIMOTO).
_DISCOVERY_STATUS_ROUTE_A = "UNKNOWN"


class _OfflineFixtures:
    """Offline fetch seam for the ANTICKET adapter.

    Serves the frozen ``fixtures/anticket/`` payloads:
      * ``anticket_discovery.json``        -> ``discover()`` input.
      * ``anticket_detail.json``           -> per-program detail keyed by the
        EMBEDDED ``data.programId`` (the detail JSON carries its own programId).
      * ``anticket_schedule_dates.json``   -> ``parse_session_dates()`` input.
      * ``anticket_schedule.json``         -> ``parse_sessions()`` input.

    A discovery program whose id has no matching detail fixture cannot build a
    schedule and is skipped (honest — no fabricated event).
    """

    def __init__(self, fixtures_dir: Path):
        self.discovery_payload = _load_fixture(fixtures_dir / "anticket_discovery.json")
        self.detail_payload = _load_fixture(fixtures_dir / "anticket_detail.json")
        self.session_dates_payload = _load_fixture(
            fixtures_dir / "anticket_schedule_dates.json")
        self.sessions_payload = _load_fixture(fixtures_dir / "anticket_schedule.json")
        data = self.detail_payload.get("data")
        self._detail_program_id = (
            str(data.get("programId"))
            if isinstance(data, dict) and data.get("programId") is not None
            else None
        )

    def fetch_detail(self, program_id) -> Optional[dict]:
        if str(program_id) != self._detail_program_id:
            return None
        return self.detail_payload

    def fetch_session_dates(self, program_id) -> dict:
        return self.session_dates_payload

    def fetch_sessions(self, program_id, date) -> dict:
        # The real backend returns ONLY the sessions on the requested date
        # (``fetch_sessions(program_id, date)``); the offline fixture
        # ``anticket_schedule.json`` carries all dates' sessions. Serve the same
        # per-date contract so the offline seam does NOT multiply every session
        # once per date in the session-dates list (each real session -> exactly
        # one Event). This is a fixture-fidelity fix to this offline seam, not an
        # added defense layer and not a change to the frozen projection.
        data = self.sessions_payload.get("data")
        if isinstance(data, list) and date is not None:
            wanted = str(date)
            filtered = [s for s in data if str(s.get("date")) == wanted]
            return {**self.sessions_payload, "data": filtered}
        return self.sessions_payload


def _load_fixture(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"fixture not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _programs_with_limit(programs, limit: Optional[int]) -> list:
    if limit is None:
        return list(programs)
    return list(programs)[: max(0, limit)]


def _drop_past_events(events, today: date) -> list:
    """Drop events whose concrete date is strictly before ``today`` (past).

    Applied at the FINAL append gate (in ``main``) so a historical show that the
    backend ``getHotProgramList``/schedule surfaces is never appended to the
    audit output — regardless of whether it came from the normal per-session
    path or the Discovery-fallback path (both feed the same ``events`` list).

      * ``today`` is the event-city local baseline (a ``datetime.date``).
      * ``event.event_date`` is the V1.1 "YYYY-MM-DD" string; an event with no
        concrete date is already impossible (Event V1.1 requires it), but the
        guard keeps semantics explicit and harmless.
    """
    cutoff = today.isoformat()
    return [e for e in events
            if (not e.event_date) or e.event_date >= cutoff]


def _collect_events(seams: _OfflineFixtures, limit: Optional[int]) -> list:
    """Drive discovery -> per-program detail/dates/sessions with injected fetchers.

    Returns all Events across resolvable programs (one Event per session)."""
    events: list = []
    for program in _programs_with_limit(
            anticket.discover(seams.discovery_payload), limit):
        detail = seams.fetch_detail(program.program_id)
        if detail is None:
            # No detail fixture -> cannot build a schedule; skip (honest).
            print(f"  OFFLINE_SKIP program {program.program_id}: "
                  f"no detail/schedule fixture", file=sys.stderr)
            continue
        detailed = anticket.parse_detail(detail, program)
        metadata = anticket.parse_program_metadata(detail)
        dates = anticket.parse_session_dates(
            seams.fetch_session_dates(program.program_id))
        for session_date in dates:
            events.extend(
                anticket.sessions_to_events(
                    detailed,
                    anticket.parse_sessions(
                        seams.fetch_sessions(program.program_id, session_date)),
                    metadata,
                    session_date=session_date,
                )
            )
    return events


# The frozen ``sources.anticket._require_success`` raises
# ``AnticketError(f"Anticket business code {code!r}: {message}")`` — the only
# place a business code appears in the error message. ``AnticketError`` itself
# carries no structured ``code`` attribute (frozen adapter, sealed), so we read
# the one deterministic message form.
_BUSINESS_CODE_RE = re.compile(r"business code '([^']+)'")


def _anticket_business_code(exc: BaseException) -> Optional[str]:
    """Extract the Anticket business code embedded in an AnticketError message.

    Returns the business code string (e.g. ``"1125"``) when the error message
    carries ``business code '<code>'``, else ``None`` (e.g. transport failures
    have no business code). Guards against the strict 1125-only trigger: a
    transport ``AnticketError`` never matches because it carries no code.
    """
    if not isinstance(exc, anticket.AnticketError):
        return None
    match = _BUSINESS_CODE_RE.search(str(exc))
    return match.group(1) if match else None


def _discovery_start_datetime(value: Optional[str]):
    """Return a concrete datetime parsed from a Discovery ``startTime``, or None.

    Concrete = a real date AND a non-placeholder time-of-day. A ``00:00:00``
    time is the known Discovery placeholder (G3-class, e.g. 21356) and is
    rejected — it describes no real show to preserve. Missing / malformed /
    placeholder all return ``None`` so no Event is ever fabricated (R7 of the
    M7-C candidate boundary).
    """
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            parsed = datetime.strptime(text, fmt)
        except ValueError:
            continue
        if parsed.time() != datetime.min.time():  # 00:00:00 placeholder
            return parsed
        return None
    return None


def _collect_events_real(limit: Optional[int]):
    """Drive the live Discovery -> per-program chain against the shared backend.

    Dependency order::
        anticket.fetch_discovery()              # Discovery (in-sale catalogue)
          -> anticket.discover(payload)         # pure: List[DiscoveredProgram]
          -> per program:
               anticket.fetch_detail(program_id)             # enriched program
               -> anticket.parse_detail / parse_program_metadata
               anticket.fetch_session_dates(program_id)      # List[date]
               -> per date:
                    anticket.fetch_sessions(program_id, date)
                    -> anticket.parse_sessions
                    -> anticket.sessions_to_events(program, sessions, meta, date)

    A single program that fails (transport/business-code/parse) is recorded in
    ``failures`` and skipped; a discovery-level failure propagates (State A abort
    in main).

    G1 empty-enum reachability (M7-D / R4 of M7-C candidate boundary): when
    ``fetch_session_dates`` returns a clean empty list, the per-date loop runs
    zero times and the existing per-date 1125 fallback is never reached. To make
    the fallback reachable there WITHOUT loosening evidence standards, we
    explicitly re-request ``fetch_sessions`` at the Discovery ``startTime`` and
    keep the one Discovery-confirmed show ONLY when that request actually
    returns business-code 1125 (R3). Any other outcome (clean empty return,
    a different business code, a non-Anticket transport failure) produces NO
    Event — a clean-empty enum alone never triggers (R8), and ``00:00:00``
    placeholder startTimes are always rejected (R7). The existing per-date 1125
    fallback path (``dates`` non-empty) is unchanged and remains compatible.

    Returns ``(events, failures, fallbacks)`` where ``failures`` is
    ``[(program_id, reason)]``.
    """
    discovery_payload = anticket.fetch_discovery()
    events: list = []
    failures: list = []
    fallbacks: list = []
    for program in _programs_with_limit(
            anticket.discover(discovery_payload), limit):
        try:
            detail_payload = anticket.fetch_detail(program.program_id)
            detailed = anticket.parse_detail(detail_payload, program)
            metadata = anticket.parse_program_metadata(detail_payload)
            dates = anticket.parse_session_dates(
                anticket.fetch_session_dates(program.program_id))
            if dates:
                # Non-empty session enum -> per-date path (unchanged semantics).
                try:
                    for session_date in dates:
                        sessions_payload = anticket.fetch_sessions(
                            program.program_id, session_date)
                        events.extend(
                            anticket.sessions_to_events(
                                detailed,
                                anticket.parse_sessions(sessions_payload),
                                metadata,
                                session_date=session_date,
                            )
                        )
                except anticket.AnticketError as ticket_exc:
                    # Ticket/session interface unavailable (e.g. business-code
                    # 1125). The Discovery itself already confirmed the concrete
                    # show (date/time/venue/hall/city), so keep that confirmed
                    # show with ticket_status=UNKNOWN instead of dropping the
                    # whole program.
                    fallback = anticket.discovered_show_fallback_events(
                        detailed, metadata)
                    events.extend(fallback)
                    fallbacks.append((
                        program.program_id,
                        f"{type(ticket_exc).__name__}: {ticket_exc}",
                        len(fallback),
                    ))
                    if fallback:
                        print(
                            f"  REAL_FALLBACK program {program.program_id}: "
                            f"ticket interface unavailable, kept "
                            f"{len(fallback)} Discovery-confirmed show(s) "
                            f"(ticket=UNKNOWN); {ticket_exc}",
                            file=sys.stderr,
                        )
            else:
                # G1: session enum returned a clean empty list -> per-date loop
                # ran zero times, the per-date 1125 fallback is unreachable.
                # Only an EXPLICIT re-request at the Discovery startTime that
                # actually returns business-code 1125 qualifies (R4); any other
                # outcome yields no Event (no 1125 evidence, R8).
                start_dt = _discovery_start_datetime(detailed.start_time)
                if start_dt is None:
                    # Missing / malformed / 00:00:00 placeholder (R7) -> skip
                    # honestly, no fabricated Event.
                    continue
                recheck_date = start_dt.strftime("%Y-%m-%d")
                try:
                    # Re-request sessions AT the Discovery show's start date. The
                    # raw ``fetch_sessions`` returns the payload even on a
                    # business-failure (1125); the business-code check happens in
                    # ``parse_sessions`` (the same place the per-date path meets
                    # the 1125 exception). A normal (even empty) return has no
                    # 1125 evidence and yields no Event.
                    recheck_payload = anticket.fetch_sessions(
                        program.program_id, recheck_date)
                    anticket.parse_sessions(recheck_payload)
                except anticket.AnticketError as recheck_exc:
                    # Only an explicit business-code 1125 keeps the one
                    # Discovery-confirmed show; any other business code is NOT a
                    # fallback trigger. This is a quiet skip (consistent with the
                    # "empty-enum alone never triggers" rule), NOT a hard network
                    # failure. A non-AnticketError exception would propagate to
                    # the outer catch and be recorded as a program failure.
                    if _anticket_business_code(recheck_exc) == "1125":
                        fallback = anticket.discovered_show_fallback_events(
                            detailed, metadata)
                        events.extend(fallback)
                        fallbacks.append((
                            program.program_id,
                            f"1125 (G1 empty-enum recheck at {recheck_date}): "
                            f"{recheck_exc}",
                            len(fallback),
                        ))
                        if fallback:
                            print(
                                f"  REAL_FALLBACK program {program.program_id}: "
                                f"session enum empty, explicit startTime "
                                f"{recheck_date} returned 1125, kept "
                                f"{len(fallback)} Discovery-confirmed show(s) "
                                f"(ticket=UNKNOWN); {recheck_exc}",
                                file=sys.stderr,
                            )
                # normal return / non-1125 code -> no Event (fall through to
                # next program) - unchanged honest semantics.
        except Exception as exc:
            failures.append(
                (program.program_id, f"{type(exc).__name__}: {exc}"))
            print(f"  REAL_SKIP program {program.program_id}: {exc}",
                  file=sys.stderr)
    return events, failures, fallbacks


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "anticket"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="ANTICKET (上海大剧院/上海大歌剧院) single-source Runtime: "
                    "discover -> per-program detail/dates/sessions -> "
                    "sessions_to_events -> audit NDJSON -> SQLite. "
                    "Default = offline (injected fixtures, no network); "
                    "--real = live ANTICKET network collection")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call ANTICKET live network functions; "
                             "default offline (no network)")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/fixtures/anticket)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD collection baseline (default: system "
                             "today). Events whose concrete date is strictly "
                             "before today are NOT appended (past-date gate at "
                             "the final append)")
    parser.add_argument("--limit", type=int, default=None,
                        help="max number of discovered programs to process "
                             "(default = all discovered programs)")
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
    print(f"=== run_anticket (上海大剧院/大歌剧院, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir : {fixtures_dir}")
    print(f"  audit-dir    : {audit_dir}")
    print(f"  out          : {out_db}")
    print(f"  today        : {today.isoformat()}")
    print(f"  limit        : {args.limit}")

    # State any: create + fsync a fresh header BEFORE any crawl (audit_log.start
    # contract). A crash afterward leaves a replay-detectable incomplete.
    try:
        run_id, handle = audit_log.start(
            source=anticket.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_anticket@m7",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    events = None
    real_failures = []
    real_fallbacks = []
    try:
        if args.real:
            events, real_failures, real_fallbacks = _collect_events_real(args.limit)
        else:
            seams = _OfflineFixtures(fixtures_dir)
            events = _collect_events(seams, args.limit)

        # FINAL append gate: drop past (event_date < today) events regardless of
        # whether they arrived via the normal per-session path or the
        # Discovery-fallback path (both feed the same list). Today's and future
        # events pass through unchanged. This is the ONLY mutation; collection
        # functions / adapter / frozen layers are untouched.
        events = _drop_past_events(events, today)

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
        print(f"REAL_MODE     : true  (# {len(real_failures)} program-level "
              f"network/parse failures recorded; "
              f"{len(real_fallbacks)} ticket-interface fallback(s))")
        for pid, reason in real_failures:
            print(f"  REAL_FAIL     : program={pid} reason={reason}")
        for pid, reason, kept in real_fallbacks:
            print(f"  REAL_FALLBACK : program={pid} kept={kept} Discovery-"
                  f"confirmed show(s), ticket=UNKNOWN ({reason})")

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
