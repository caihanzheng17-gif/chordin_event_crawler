#!/usr/bin/env python3
"""M3-S3-S1 — Shenzhen Bay Performing Arts Center third multi-source runtime entry.

Chain (mirrors ``run_szso.py`` three-state termination, M2 §3.2/§6)::

    szbo.crawl(calendar_fetch=..., sessions_fetch=..., prices_fetch=..., today=...)
                                                  # List[Event] (one per dated session)
      -> audit_log.start(source="szbo", ...)      # header + fsync first
      -> RunHandle.append_event(e, observed_at)   # NDJSON event rows
      -> RunHandle.finish(outcome, emittable_count, ...)   # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)  # three-table SQLite

Contract: M2_MULTI_SOURCE_RUNTIME_DESIGN.md (frozen) + M3_S3_S0 investigation
& design.  This is the ONLY new runtime entry point for SZBO; it reuses the
unchanged frozen ``sources.szbo`` / ``pipeline.audit_log`` /
``pipeline.sqlite_store``.  It does NOT add an abstraction layer, does NOT
implement ``run_source`` as a public function (M2 R2-4), and does NOT modify
any existing file.

Discovery semantics (M3-S3-S0 §10):
  * ``szbo.discover`` swallows a single month's ``SzboError`` (szbo.py:224-228)
    and returns ``List[CalendarEntry]`` with no page/termination/error count;
    the 10-month ``_MONTH_HORIZON`` (szbo.py:78) is a bounded cap, not an
    authoritative full-archive contract.  Completeness is therefore NOT
    provable -> discovery is reported **UNKNOWN** (Route-A, never COMPLETE,
    never fabricated PARTIAL/FAILED).  This is consistent with M2 R2-2 and
    with the SZSO Route-A decision.

Event Build semantics (M2 R2-1; M3-S3-S0 §2.2):
  * The only per-item isolation in ``szbo`` is at the FETCH seam: a session
    fetch ``SzboError`` skips that production (crawl:427-430) and a price
    fetch ``SzboError`` degrades that session to UNKNOWN (build_events:405-411).
    There is NO build-level isolation: ``_build_from`` (build_event/validate/
    apply_lifecycle) is not guarded, so any build exception propagates and
    aborts the whole crawl.
  * Accordingly ``event_build`` is only OK | FAILED.  A crawl failure -> State A
    ``full_failure`` (appended 0).  NEVER ``partial_failure``.

Detail (prices enrichment) four-state is observed with a Route-X wrapper
(mirrors run_leyou_shanghai.py:86-166): the wrapper wraps ``prices_fetch`` and
counts, per actual call, whether it succeeded, produced a valid supplement
(per szbo.parse_prices: ticket_status in {ON_SALE, NOT_ON_SALE} or a real
ticket_price), or raised a confirmed error.  A wrapper sees a failure even
though the adapter catches it internally, because the wrapper records before
re-raising.  ``DISCOVERY_ONLY`` is not applicable (prices always attempted).

Three-state termination (mirrors run_szso.py / run_leyou_shanghai.py, M2 §3.3):
  * State A - crawl() raised before any append: ``finish("full_failure", 0,
                page_errors>=1, now)`` (full run_meta -> query_eligible may be
                1, but zero event rows).  Fall back to abort_close if the meta
                write fails.
  * State B - append_event() failed mid-run (including the FIRST append):
                MUST ``abort_close()`` (never finish) -> replay=incomplete ->
                query_eligible=0; successfully written observations are kept,
                but an incomplete run does not project them.
  * State C - normal completion: ``finish(outcome, actual_successful_appends,
                0, now)``; events_emitted is the real append count.

``query_eligible`` follows M2 §3.1/§4.3: it is a log/projection-eligibility
flag (complete run_meta + no corruption), NOT run success, NOT
recommendability.

``source_key`` is NOT emitted: ``szbo.crawl()`` returns ``List[Event]`` and the
per-event ``session_id`` is not carried on the Event object, so providing it
would require re-parsing or an adapter change — neither is warranted.

Offline-first (M2 §7): ``--offline`` injects fixture-backed calendar/sessions/
prices fetchers so ``crawl()`` never touches the network; tests drive
``main()`` with ``--offline --fixtures-dir``.  The default online path (no
``--offline``) keeps the real ``szbo.fetch_*`` seams for future manual smoke.
"""
from __future__ import annotations

import argparse
import glob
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
from chordins_core.sources import szbo  # noqa: E402

# Route-A: the existing discover interface does not expose the completion /
# termination of the 10-month sweep (per-month errors are swallowed inside
# szbo.discover, szbo.py:224-228), and the horizon is not an authoritative
# full-archive contract.  We therefore report discovery=UNKNOWN and never
# COMPLETE (M2 R2-2 / M3-S3-S0 §10-6).
_DISCOVERY_STATUS_ROUTE_A = "UNKNOWN"

# Empty tickets body served for a captured calendar month with no tickets; used
# by the offline fixture calendar_fetch for months not present on disk.
_EMPTY_CALENDAR = ('{"d":"{\\"errcode\\":\\"0\\",\\"errmsg\\":\\"查询成功!\\",'
                   '\\"tickets\\":[]}"}')


# ---------------------------------------------------------------------------
# Offline fixture injection (three fetchers) --------------------------------
# ---------------------------------------------------------------------------

def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "szbo"


def _load_offline(fixtures_dir: Path):
    """Build the offline injection point: calendar/sessions/prices fetchers.

    Returns ``(calendar_fetch, sessions_fetch, prices_fetch)`` all reading from
    ``fixtures_dir`` (mirrors test_szbo_adapter.py fixture helpers).

    * calendar_fetch(y, m): reads ``cal_{y}-{m:02d}.json`` if present, else an
      empty-tickets body (matches the real backend returning nothing past the
      published horizon).
    * sessions_fetch(ticket_id): reads the ``sessions_{ticket_id}_*.json``
      fixture; a missing fixture raises ``szbo.SzboError`` (the adapter's crawl
      swallows it -> that production is skipped), exactly like a live session
      fetch that fails.
    * prices_fetch(session_id): reads ``prices_{session_id}.json``; a missing
      fixture raises ``szbo.SzboError`` (the adapter degrades that session to
      UNKNOWN), exactly like a live price fetch that fails.

    No network is used.  The default fixtures dir contains 2026-10..2027-01
    calendars and the corresponding session/price fixtures, so a normal run
    with ``--today`` inside that window yields 8 concert productions -> 8
    Events.
    """
    fix = Path(fixtures_dir)

    def calendar_fetch(year: int, month: int) -> str:
        f = fix / f"cal_{year}-{month:02d}.json"
        if f.exists():
            return f.read_text(encoding="utf-8")
        return _EMPTY_CALENDAR

    def sessions_fetch(ticket_id: str) -> str:
        files = glob.glob(str(fix / f"sessions_{ticket_id}_*.json"))
        if not files:
            raise szbo.SzboError(f"offline session fixture not provided: {ticket_id}")
        return Path(files[0]).read_text(encoding="utf-8")

    def prices_fetch(session_id: str) -> str:
        files = glob.glob(str(fix / f"prices_{session_id}.json"))
        if not files:
            raise szbo.SzboError(f"offline price fixture not provided: {session_id}")
        return Path(files[0]).read_text(encoding="utf-8")

    return calendar_fetch, sessions_fetch, prices_fetch


# ---------------------------------------------------------------------------
# Detail (prices enrichment) Route-X wrapper --------------------------------
# ---------------------------------------------------------------------------

class _PriceEvidence:
    """Wrapper-side accounting of the actual prices calls.

    ``no_supplement`` (call succeeded but the parsed body yields no valid
    ticket_status/price) is deliberately distinct from ``failures`` (a raised
    exception).  Only a raised exception is a confirmed error (M2 R2-5).
    """

    __slots__ = ("calls", "valid", "no_supplement", "failures")

    def __init__(self) -> None:
        self.calls = 0
        self.valid = 0
        self.no_supplement = 0
        self.failures = 0


def _has_valid_supplement(body: str) -> bool:
    """True iff ``body`` yields a valid price supplement for an Event.

    An Event has valid price evidence iff szbo.parse_prices returns a real
    ticket_status in {ON_SALE, NOT_ON_SALE} or a non-empty ticket_price.  A
    body that parses to UNKNOWN/no price is NOT valid supplement evidence
    (even though the call itself succeeded).  Raises SzboError if the body is
    malformed/unparseable — the CALLER (wrapped) counts that as a failure."""
    price_text, status = szbo.parse_prices(body)
    return status in ("ON_SALE", "NOT_ON_SALE") or bool(price_text)


def _make_price_wrapper(real_price_fetch, evidence: _PriceEvidence):
    """Return a ``prices_fetch`` callable that counts into ``evidence``.

    ``real_price_fetch(session_id) -> body`` is the underlying seam (online =
    szbo.fetch_prices, offline = a fixture-backed callable).  The wrapper:
      * increments ``calls`` on every invocation;
      * on a fetch exception, records ``failures`` then RE-RAISES so the
        adapter's own except (build_events:405-411) still degrades the session
        — the wrapper sees the failure even though the adapter also handles it;
      * on success, classifies the body via ``parse_prices`` as ``valid`` or
        ``no_supplement``;
      * a body that FAILS to parse is also a confirmed enrichment failure:
        ``parse_prices`` raising SzboError inside ``_has_valid_supplement`` is
        counted as ``failures`` here (before re-raising) so it maps to
        DEGRADED, NOT silently to UNKNOWN.
    """
    def wrapped(session_id: str) -> str:
        evidence.calls += 1
        try:
            body = real_price_fetch(session_id)
        except Exception:
            evidence.failures += 1
            raise
        try:
            valid = _has_valid_supplement(body)
        except szbo.SzboError:
            evidence.failures += 1
            raise
        if valid:
            evidence.valid += 1
        else:
            evidence.no_supplement += 1
        return body
    return wrapped


def _detail_status(ev: _PriceEvidence) -> str:
    """Map wrapper evidence to the M2 R2-5 detail bucket (DISCOVERY_ONLY N/A)."""
    if ev.calls == 0:
        return "UNKNOWN"                       # injected but nothing observed
    if ev.failures > 0:
        return "DEGRADED"                      # confirmed call failure
    if ev.valid > 0 and ev.no_supplement > 0:
        return "DEGRADED"                      # part valid, part no supplement
    if ev.valid == ev.calls and ev.valid > 0:
        return "FULL"                          # every call had a valid supplement
    return "UNKNOWN"                           # no failure, no valid evidence


# ---------------------------------------------------------------------------
# CLI + main (three-state termination) ---------------------------------------
# ---------------------------------------------------------------------------

def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="SZBO 3rd-source Runtime E2E: crawl -> audit NDJSON -> SQLite")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--offline", action="store_true",
                        help="offline mode: inject fixture-backed fetchers (no network)")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/fixtures/szbo)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD passed to crawl(today=...); default date.today()")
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

    print(f"=== run_szbo (M3-S3-S1, Route A discovery=UNKNOWN) ===")
    print(f"  offline   : {args.offline}")
    print(f"  audit-dir : {audit_dir}")
    print(f"  out       : {out_db}")
    print(f"  today     : {today.isoformat()}")

    # State any: create + fsync a fresh header BEFORE crawl I/O (audit_log.py
    # start() contract; ordering mirrors run_szso / run_leyou_shanghai).
    try:
        run_id, handle = audit_log.start(
            source=szbo.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_szbo@m3-s3-s1",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    crawled_events = None
    discovery = _DISCOVERY_STATUS_ROUTE_A
    evidence = _PriceEvidence()
    try:
        # 2) Bulk whole-run crawl (same main chain online/offline).  Offline
        #    injects fixture fetchers; the prices seam is wrapped for Route-X.
        if args.offline:
            fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir \
                else _default_fixtures_dir()
            calendar_fetch, sessions_fetch, prices_fetch = _load_offline(fixtures_dir)
        else:
            calendar_fetch = szbo.fetch_calendar
            sessions_fetch = szbo.fetch_sessions
            prices_fetch = szbo.fetch_prices
        prices_fetch = _make_price_wrapper(prices_fetch, evidence)

        crawled_events = szbo.crawl(
            calendar_fetch=calendar_fetch,
            sessions_fetch=sessions_fetch,
            prices_fetch=prices_fetch,
            today=today,
        )

        # 3) Append each Event; count actual successful appends (State C honesty).
        events_written = 0
        for event in crawled_events:
            handle.append_event(event, audit_log.now_local_iso())
            events_written += 1

        # 4) Normal completion (State C): events_emitted == real append count.
        outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {events_written}")

    except Exception as exc:
        # Unified single termination point (M2 §3.3).  State B (append mid-run
        # failure, including first append) MUST abort_close -> incomplete.
        # State A (crawl raised before any append) MAY finish("full_failure",...)
        # since zero event rows were appended; we choose that so the run carries
        # an explicit full_failure meta (query_eligible may be 1, zero events).
        #
        # The termination state is the branch actually executed, NEVER inferred
        # from handle.events_recorded: the first append_event() may fail with
        # events_recorded==0 and still be State B, not State A.
        terminated = None
        if crawled_events is None:
            # State A: crawl failed before any append -> explicit full_failure.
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
        if terminated == "state_a_full_failure":
            print("TERMINATION    : state-A full_failure -> complete(0 events)",
                  file=sys.stderr)
        elif terminated == "state_a_abort":
            print("TERMINATION    : state-A full_failure write failed -> "
                  "abort_close -> incomplete", file=sys.stderr)
        elif terminated == "state_a_abort_failed":
            print("TERMINATION    : state-A full_failure write AND abort_close "
                  "both failed (no run_meta, close error)", file=sys.stderr)
        elif terminated == "state_b_abort":
            print("TERMINATION    : state-B abort_close -> incomplete",
                  file=sys.stderr)
        elif terminated == "state_b_abort_failed":
            print("TERMINATION    : state-B abort_close FAILED (incomplete, "
                  "close error)", file=sys.stderr)
        print(f"EVENT_BUILD    : FAILED" if crawled_events is None else
              f"EVENT_BUILD    : OK", file=sys.stderr)
        return 3

    detail = _detail_status(evidence)
    print(f"DISCOVERY     : {discovery}   # Route A: completeness not observable "
          f"via existing crawl()")
    print(f"DETAIL        : {detail}")
    print(f"DETAIL_EVIDENCE: calls={evidence.calls} valid={evidence.valid} "
          f"no_supplement={evidence.no_supplement} failures={evidence.failures}")

    # 5) In-process rebuild (no subprocess; M2 §5 / run_szso.py).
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
