#!/usr/bin/env python3
"""M3-S2-S2 — Meet in Shanghai (乐游上海) second multi-source Runtime entry point.

Chain (mirrors ``run_szso.py`` three-state termination, M2 §3.2/§6)::

    leyou.fetch_page(current=1, ...)                 # read authoritative pagination (data.pages)
      -> leyou.discover_candidates(...)              # the ONLY Discovery main chain (real pagination loop)
      -> recover raw records from candidate.raw_page_content  # discover_candidates -> List[RawCandidate]
      -> leyou.records_to_events(records, today, enrich_detail=bridge_or_None)
      -> audit_log.start(source="meet-in-shanghai")  # header + fsync first
      -> RunHandle.append_event(e, observed_at)      # NDJSON event rows
      -> RunHandle.finish(outcome, emittable_count, ...)   # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)     # three-table SQLite

Contract: M2_MULTI_SOURCE_RUNTIME_DESIGN.md (frozen) + M3_S2_S1 design (R1) +
M3_S2_S2 implementation.  This is the ONLY new Runtime entry point for 乐游上海;
it reuses the unchanged frozen ``sources.leyou_shanghai`` / ``pipeline.audit_log``
/ ``pipeline.sqlite_store``.  It does NOT add an abstraction layer, does NOT
implement ``run_source`` as a public function (M2 R2-4), and does NOT modify any
existing file.

Discovery COMPLETE/PARTIAL/FAILED mapping (M3-S2-S1 §2):
  * the authoritative pagination contract is ``data.pages`` read from page 1.
  * COMPLETE: ``discover_candidates`` traversed the full authoritative range,
    no exception.
  * PARTIAL:   ``max_pages`` caps the range (declared_pages > max_pages) so only
    a prefix was discovered (cap_reached, M2 R2-2).
  * FAILED:    ``discover_candidates`` raised ``LeyouShanghaiError`` (page error).
  * UNKNOWN:   completeness could not be proven.

FORMAL CHAIN INTEGRATION (M6 2026-11):
  * The delivery/recommendation chain MUST run this entry WITH ``--detail``.
    ``--detail`` reuses the validated opt-in SSR bridge (no new collection); it
    enriches the SAME Discovery records in place — a record with a real detail
    page reaching a concrete date+time becomes VERIFIED, while Discovery records
    without detail stay NEEDS_CHECK, all in ONE NDJSON (a record yields exactly
    one Event, so there is no cross-path duplication to dedup at this layer).
    Discovery is never replaced or reduced. Discovery-only (no --detail) remains
    available for offline/smoke drills.

Detail enrichment four-state mapping (M2 R2-5, route X — wrapper-side evidence):
  * DISCOVERY_ONLY: bridge not injected.
  * UNKNOWN:        bridge injected but no valid supplement evidence AND no
    confirmed failure (e.g. all calls returned no valid supplement).
  * FULL:           every actual call succeeded AND had valid supplement.
  * DEGRADED:       a confirmed call failure, OR part succeeded while part did
    not complete a valid supplement.
  Valid supplement (``_has_valid_supplement``): a time that matches one of the
  record's actual dates, or a price that fills a Discovery-missing price.  A
  non-None ``DetailInfo`` with neither is NOT valid evidence; a "no supplement"
  is NOT itself a request error and must not force DEGRADED (M3-S2-S2 §二-2).

Event construction (M2 R2-1): ``records_to_events`` has NO per-record isolation.
Any build failure aborts the whole call and returns nothing -> Runtime maps to
``full_failure`` (0 appended).  NEVER ``partial_failure`` for construction.

Three-state termination (mirrors run_szso.py, M2 §3.3):
  * State A - collect/Discovery/build failed before any append:
    ``finish("full_failure", 0, page_errors>=1, now)`` (full run_meta ->
    query_eligible may be 1, but zero event rows).  fall back to abort_close.
  * State B - append_event() failed mid-run: MUST ``abort_close()`` (never
    finish) -> replay=incomplete -> query_eligible=0.
  * State C - normal completion: ``finish(outcome, actual_successful_appends,
    0, now)``.

Offline-first: the default online path uses the real ``leyou.fetch_page`` and
(if --detail) ``leyou.fetch_detail`` seams.  The E2E tests run ``main()`` with
those two module globals monkeypatched to deterministic fixture sources — the
real ``discover_candidates`` pagination loop is exercised, never bypassed.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path


# --- Resolve the package root relative to THIS file (stable, CWD-independent).
_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..",
                                          "chordin_event_crawler"))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from pipeline import audit_log  # noqa: E402
from pipeline import sqlite_store  # noqa: E402
from sources import leyou_shanghai as leyou  # noqa: E402


# ---------------------------------------------------------------------------
# Detail enrichment route-X evidence (M3-S2-S1 §3.2, M3-S2-S2 §二-2)
# ---------------------------------------------------------------------------

class _BridgeEvidence:
    """Wrapper-side accounting: how many calls succeeded / had no valid
    supplement / were confirmed failures.

    ``no_supplement`` is deliberately distinct from ``failures``: a detail page
    that resolves to a ``DetailInfo`` with no landing time/price (or a fetch
    seam that returns None) is NOT a request exception.  Only ``failures``
    (a raised exception) is a confirmed error.
    """

    __slots__ = ("calls", "successes", "no_supplement", "failures")

    def __init__(self) -> None:
        self.calls = 0
        self.successes = 0
        self.no_supplement = 0
        self.failures = 0


def _has_valid_supplement(record, info) -> bool:
    """True iff ``info`` would actually supplement this record's Event.

    A time only counts when it matches one of the record's real dates
    (``_enrich_candidate`` only writes on a date hit).  A price only counts when
    Discovery had none (Discovery records carry no price).  A non-None
    ``DetailInfo`` with neither is NOT valid evidence (M3-S2-S2 §二-2).
    """
    if info is None:
        return False
    record_dates = set(leyou.parse_date_timer(record.get("dateTimer") or ""))
    time_hits = bool(record_dates & set(info.time_map))
    price_supplements = bool(info.price and not record.get("price"))
    return time_hits or price_supplements


def _make_enrich_detail(fetch_html, evidence: _BridgeEvidence):
    """Return an ``enrich_detail`` callable for ``records_to_events``.

    ``fetch_html`` is the network seam: real = ``leyou.fetch_detail`` (returns
    None on any failure), offline = a fixture-driven callable injected by tests.
    """
    def enrich(record):
        evidence.calls += 1
        try:
            html = fetch_html(record)
            info = leyou.parse_detail(html) if html else None
            if _has_valid_supplement(record, info):
                evidence.successes += 1
            else:
                # A completed call that yielded no valid supplement is NOT a
                # request error; record it separately (M3-S2-S2 §二-2).
                evidence.no_supplement += 1
            return info
        except Exception:
            # A confirmed exception (e.g. injected raising fetch) -> DEGRADED.
            evidence.failures += 1
            return None
    return enrich


def _detail_status(injected: bool, ev: _BridgeEvidence) -> str:
    """Map wrapper evidence to the M2 R2-5 four-state detail bucket."""
    if not injected:
        return "DISCOVERY_ONLY"
    if ev.calls == 0:
        return "UNKNOWN"                       # injected but nothing observed
    if ev.failures > 0:
        return "DEGRADED"                      # confirmed call failure
    if ev.successes > 0 and ev.no_supplement > 0:
        return "DEGRADED"                      # part succeeded, part not valid
    if ev.successes == ev.calls and ev.successes > 0:
        return "FULL"                          # every call had valid supplement
    return "UNKNOWN"                           # injected, no evidence, no failure


def _bridge_factory(enable_detail: bool):
    """Build ``(enrich_detail_or_None, evidence, injected)`` for a run."""
    if not enable_detail:
        return None, None, False
    evidence = _BridgeEvidence()
    return _make_enrich_detail(leyou.fetch_detail, evidence), evidence, True


# ---------------------------------------------------------------------------
# Offline-neutral discovery (single main chain through discover_candidates)
# ---------------------------------------------------------------------------

def _records_from_candidates(candidates):
    """Recover the unique raw record dicts that produced the candidates.

    ``discover_candidates`` returns ``List[RawCandidate]``, and every candidate
    carries its full raw source record in ``raw_page_content`` (set by
    ``_record_to_candidates``, ``leyou_shanghai.py:237``) — so the raw records
    ``records_to_events`` expects are recovered losslessly from the candidates
    in a single pagination pass (no second network fetch).  A multi-date record
    spans several candidates with the SAME ``raw_page_content``; we dedup on it.
    """
    records = []
    seen = set()
    for candidate in candidates:
        raw = candidate.raw_page_content
        if not raw or raw in seen:
            continue
        seen.add(raw)
        records.append(json.loads(raw))
    return records


def _discover(args):
    """Collect raw records via ``leyou.discover_candidates`` and classify discovery.

    The real pagination loop (``range(2, data.pages+1)``) runs inside
    ``leyou.discover_candidates``; raw records for ``records_to_events`` are
    recovered from the returned candidates.  Returns ``(records,
    discovery_status, page_errors)``.
    """
    # Read the authoritative pagination contract once (page 1).
    try:
        head = leyou.fetch_page(site_code=args.site_code, site_id=args.site_id,
                                current=1, size=args.size,
                                search_key=args.search_key)
        declared_pages = head.pages or 1
    except leyou.LeyouShanghaiError as exc:
        # Page-1 contract read failed -> FAILED (page_errors=1).
        raise DiscoveryFailed("page-1 pagination read failed") from exc

    capped = args.max_pages is not None and declared_pages > args.max_pages
    try:
        candidates = leyou.discover_candidates(
            site_code=args.site_code, search_key=args.search_key,
            size=args.size, max_pages=args.max_pages)
    except leyou.LeyouShanghaiError as exc:
        raise DiscoveryFailed("discover_candidates failed mid-page") from exc

    records = _records_from_candidates(candidates)
    if capped:
        discovery = "PARTIAL"                  # cap_reached (M2 R2-2)
        page_errors = 0
    else:
        discovery = "COMPLETE"
        page_errors = 0
    return records, discovery, page_errors


class DiscoveryFailed(Exception):
    """Raised by collect when Discovery fails (maps to Runtime full_failure)."""


# ---------------------------------------------------------------------------
# CLI + main (three-state termination)
# ---------------------------------------------------------------------------

def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="Meet in Shanghai single-source Runtime E2E: "
                    "discover -> records_to_events -> audit NDJSON -> SQLite")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD passed to records_to_events(today=...); "
                             "default date.today()")
    parser.add_argument("--search-key", default="音乐会")
    parser.add_argument("--size", type=int, default=100)
    parser.add_argument("--max-pages", type=int, default=None,
                        help="max discovery pages -> discovery=PARTIAL when capped")
    parser.add_argument("--detail", action="store_true",
                        help="enable the opt-in detail enrichment bridge "
                             "(default: DISCOVERY_ONLY). THIS IS THE FORMAL "
                             "recommendation-chain mode: run the delivery-chain "
                             "LeYou input WITH --detail so real detail-bridge "
                             "records reach VERIFIED (Discovery NEEDS_CHECK "
                             "records are preserved alongside). Use a plain run "
                             "(no --detail) only for Discovery-only smoke/drill.")
    parser.add_argument("--site-code", default="cn")
    parser.add_argument("--site-id", type=int, default=4)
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

    print(f"=== run_leyou_shanghai (M3-S2-S2) ===")
    print(f"  audit-dir : {audit_dir}")
    print(f"  out       : {out_db}")
    print(f"  today     : {today.isoformat()}")
    print(f"  detail    : {args.detail}")

    try:
        run_id, handle = audit_log.start(
            source=leyou.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_leyou_shanghai@m3-s2-s2",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    enrich_detail, evidence, bridge_injected = _bridge_factory(args.detail)

    events = None
    discovery = "UNKNOWN"
    event_build = "OK"
    page_errors = 0
    try:
        # 2) collect: Discovery main chain + records_to_events.
        records, discovery, page_errors = _discover(args)
        events = leyou.records_to_events(
            records, today=today,
            enrich_detail=(enrich_detail if bridge_injected and evidence else None))

        # 3) append each Event; count actual successful appends (State C honesty).
        events_written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            events_written += 1

        # 4) normal completion (State C). outcome depends on BOTH the event
        #    count and the discovery completeness (M2 §6-3: discovery=PARTIAL
        #    with events -> partial_failure; with 0 events -> full_failure).
        if discovery == "PARTIAL":
            outcome = "partial_failure" if events_written > 0 else "full_failure"
        else:  # COMPLETE / UNKNOWN
            outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, page_errors, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {events_written}")

    except DiscoveryFailed as exc:
        # Discovery failure before any append -> State A.
        discovery = "FAILED"
        page_errors = 1
        terminated = None
        try:
            handle.finish("full_failure", 0, page_errors,
                          audit_log.now_local_iso())
            terminated = "state_a_full_failure"
        except Exception:
            try:
                handle.abort_close()
                terminated = "state_a_abort"
            except Exception:
                terminated = "state_a_abort_failed"
        print(f"RUN_ERROR      : {exc}", file=sys.stderr)
        print(f"DISCOVERY     : FAILED", file=sys.stderr)
        print(f"TERMINATION    : {terminated}", file=sys.stderr)
        return 3

    except Exception as exc:
        # Event-build failure (records_to_events raised, R2-1) or any other
        # collect-time exception with no append yet -> ALSO State A.
        if events is None:
            event_build = "FAILED"
            terminated = None
            try:
                handle.finish("full_failure", 0, 1, audit_log.now_local_iso())
                terminated = "state_a_full_failure"
            except Exception:
                try:
                    handle.abort_close()
                    terminated = "state_a_abort"
                except Exception:
                    terminated = "state_a_abort_failed"
            print(f"RUN_ERROR      : {exc}", file=sys.stderr)
            print(f"TERMINATION    : {terminated}", file=sys.stderr)
            return 3
        # append-or-later failure -> State B MUST abort_close (never finish).
        terminated = None
        try:
            handle.abort_close()
            terminated = "state_b_abort"
        except Exception:
            terminated = "state_b_abort_failed"
        print(f"RUN_ERROR      : {exc}", file=sys.stderr)
        print(f"TERMINATION    : {terminated}", file=sys.stderr)
        return 3

    detail = _detail_status(bridge_injected, evidence) if evidence else "DISCOVERY_ONLY"
    print(f"DISCOVERY     : {discovery}")
    print(f"DETAIL        : {detail}")
    if evidence:
        print(f"DETAIL_EVIDENCE: calls={evidence.calls} "
              f"success={evidence.successes} "
              f"no_supplement={evidence.no_supplement} "
              f"failures={evidence.failures}")
    print(f"EVENT_BUILD   : {event_build}")

    # 5) In-process rebuild (no subprocess; M2 §5 / run_szyyt.py).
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
