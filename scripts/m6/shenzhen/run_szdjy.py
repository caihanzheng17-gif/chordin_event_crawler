#!/usr/bin/env python3
"""M7-SZDJY — 深圳大剧院 (Shenzhen Grand Theatre, szdjy.net) Runtime entry.

Chain (mirrors ``run_szbo.py`` three-state termination, M2 §3.2/§3.3/§6)::

    szdjy.crawl(list_html, detail_fetch, today=...)     # List[Event] (1 per show)
      -> audit_log.start(source="szdjy", ...)           # header + fsync first
      -> RunHandle.append_event(e, observed_at)         # NDJSON event rows
      -> RunHandle.finish(outcome, emitted, ...)        # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)        # three-table SQLite

Contract / reuse (M7 authorization):
  * reuses the UNCHANGED building blocks ``sources.szdjy`` (``crawl`` /
    ``discover`` / ``fetch_list`` / ``fetch_detail``) and the frozen
    ``pipeline.audit_log`` / ``pipeline.sqlite_store``, and the existing
    M4-S3 recommendation entry (``run_m4_s3_recommendations.py``) unchanged.
  * This is the ONLY new runtime entry point for SZDJY this stage; it does NOT
    add an abstraction layer, does NOT implement ``run_source``, does NOT modify
    any existing file.

Discovery semantics (Route A):
  * ``szdjy.discover`` returns upcoming shows with no page/termination/count
    contract (the 乐团演出 catid=236 sub-section is a discrete published page;
    there is no sitewide archive index).  Completeness is therefore NOT
    provable -> discovery is reported **UNKNOWN** (never COMPLETE / PARTIAL /
    FAILED), consistent with M2 R2-2 and run_szbo / run_szso.

Event Build semantics:
  * ``szdjy.crawl`` has NO per-item build isolation: a ``detail_fetch`` raise
    propagates out of ``crawl`` and aborts the whole run (State A).  There is no
    separate price/session enrichment seam to degrade — the detail page IS the
    source of date/venue/price/cast, so a failed detail means that show's Event
    cannot be built.  A completed run therefore has detail=FULL (every detail
    fetch succeeded); any confirmed detail failure -> State A full_failure.
  * ``event_build`` is only OK | FAILED.  A crawl failure -> State A
    ``full_failure`` (appended 0).  NEVER ``partial_failure``.

Detail (Route-X) envelope:
  * A wrapper wraps the ``detail_fetch`` seam and counts, per actual call,
    whether it succeeded (valid HTML -> feeds a build) or raised a confirmed
    error (which it then re-raises so the adapter's crawl still aborts).  In a
    completed run detail=FULL.

Three-state termination (identical to run_szbo, M2 §3.3):
  * State A - crawl() raised before any append (incl. a detail-fetch raise):
                ``finish("full_failure", 0, page_errors>=1, now)`` and fall back
                to ``abort_close()`` if the meta write fails.
  * State B - append_event() failed mid-run (incl. the FIRST append):
                MUST ``abort_close()`` (never finish) -> replay=incomplete ->
                query_eligible=0.
  * State C - normal completion: ``finish(outcome, actual_successful_appends,
                0, now)``; events_emitted is the real count.

``query_eligible`` follows M2 §3.1/§4.3: a log/projection-eligibility flag
(complete run_meta + no corruption), NOT run success, NOT recommendability.

Offline-first (M2 §7): ``--offline`` injects fixture-backed list/detail
fetchers so ``crawl()`` never touches the network.  The default online path
(no ``--offline``) keeps the real ``szdjy.fetch_list`` / ``szdjy.fetch_detail``.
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
from chordins_core.sources import szdjy  # noqa: E402

# Route-A: discovery completeness is not observable via the existing adapter.
_DISCOVERY_STATUS_ROUTE_A = "UNKNOWN"


# ---------------------------------------------------------------------------
# Offline fixture injection (list + detail seams) ----------------------------
# ---------------------------------------------------------------------------

def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "szdjy"


def _load_offline(fixtures_dir: Path):
    """Build the offline injection point.

    Returns ``(list_html, detail_fetch)`` reading only from ``fixtures_dir``
    (mirrors test_szdjy_adapter.py fixture helpers):

      * ``list_html``   = the 乐团演出 list page (``*catid236*.html``).
      * ``detail_fetch(url)`` = maps the live ``source_url`` (its ``id=``) to
        the corresponding ``show_{id}_*.html`` detail fixture; a missing
        fixture raises ``szdjy.SzdjyError`` (the adapter's crawl propagates it,
        exactly like a live detail fetch failure).

    No network is used.  The default fixtures dir carries the real captured
    list page (ids 607/608/622) and the matching detail fixtures, so a normal
    run with ``--today`` before 2026-12-11 yields 3 Events (622/607/608)."""
    fix = Path(fixtures_dir)

    lists = sorted(fix.glob("*catid236*.html"))
    if not lists:
        raise FileNotFoundError(f"no 乐团演出 list fixture in {fix}")
    list_html = lists[0].read_text(encoding="utf-8")

    def detail_fetch(url: str) -> str:
        sid = url.split("id=")[-1]
        files = sorted(fix.glob(f"show_{sid}_*.html"))
        if not files:
            raise szdjy.SzdjyError(f"offline detail fixture not provided: id={sid}")
        return files[0].read_text(encoding="utf-8")

    return list_html, detail_fetch


# ---------------------------------------------------------------------------
# Detail (Route-X) envelope --------------------------------------------------
# ---------------------------------------------------------------------------

class _DetailEvidence:
    """Wrapper-side accounting of the actual detail calls.

    ``valid`` (call succeeded and returned non-empty HTML) is distinct from
    ``failures`` (a raised exception).  Only a raised exception is a confirmed
    error (M2 R2-5); any failure re-raises so the adapter's crawl still aborts
    (State A) — there is no degrade-to-UNKNOWN for SZDJY detail.
    """

    __slots__ = ("calls", "valid", "failures")

    def __init__(self) -> None:
        self.calls = 0
        self.valid = 0
        self.failures = 0


def _make_detail_wrapper(real_detail_fetch, evidence: _DetailEvidence):
    """Return a ``detail_fetch(url) -> html`` callable that counts into evidence."""
    def wrapped(url: str) -> str:
        evidence.calls += 1
        try:
            html = real_detail_fetch(url)
        except Exception:
            evidence.failures += 1
            raise
        if html:
            evidence.valid += 1
        return html
    return wrapped


def _detail_status(ev: _DetailEvidence) -> str:
    if ev.calls == 0:
        return "UNKNOWN"
    if ev.failures > 0:
        return "DEGRADED"
    if ev.valid == ev.calls and ev.valid > 0:
        return "FULL"
    return "UNKNOWN"


# ---------------------------------------------------------------------------
# CLI + main (three-state termination) ---------------------------------------
# ---------------------------------------------------------------------------

def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="SZDJY Runtime: crawl(list->detail) -> audit NDJSON -> SQLite")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--offline", action="store_true",
                        help="offline mode: inject fixture-backed list/detail (no network)")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/fixtures/szdjy)")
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

    print("=== run_szdjy (M7, Route A discovery=UNKNOWN) ===")
    print(f"  offline   : {args.offline}")
    print(f"  audit-dir : {audit_dir}")
    print(f"  out       : {out_db}")
    print(f"  today     : {today.isoformat()}")

    # State any: create + fsync a fresh header BEFORE crawl I/O (audit_log start
    # contract; ordering mirrors run_szso / run_szbo).
    try:
        run_id, handle = audit_log.start(
            source=szdjy.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_szdjy@m7",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    crawled_events = None
    evidence = _DetailEvidence()
    try:
        if args.offline:
            fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir \
                else _default_fixtures_dir()
            list_html, detail_fetch = _load_offline(fixtures_dir)
        else:
            list_html = szdjy.fetch_list()
            detail_fetch = szdjy.fetch_detail
        detail_fetch = _make_detail_wrapper(detail_fetch, evidence)

        crawled_events = szdjy.crawl(
            list_html, detail_fetch=detail_fetch, today=today,
        )

        # Append each Event; count actual successful appends (State C honesty).
        events_written = 0
        for event in crawled_events:
            handle.append_event(event, audit_log.now_local_iso())
            events_written += 1

        # Normal completion (State C): events_emitted == real append count.
        outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {events_written}")

    except Exception as exc:
        # Unified single termination point (M2 §3.3): State A (crawl raised
        # before any append) -> explicit full_failure; State B / any append-or-
        # later failure -> abort_close (incomplete). The branch executed is the
        # real one, never inferred from events_recorded.
        terminated = None
        if crawled_events is None:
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
    print(f"DISCOVERY     : {_DISCOVERY_STATUS_ROUTE_A}   # Route A: completeness "
          f"not observable via existing crawl()")
    print(f"DETAIL        : {detail}")
    print(f"DETAIL_EVIDENCE: calls={evidence.calls} valid={evidence.valid} "
          f"failures={evidence.failures}")

    # In-process rebuild (no subprocess; M2 §5 / run_szbo.py).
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
