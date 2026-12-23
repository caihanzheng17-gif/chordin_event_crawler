#!/usr/bin/env python3
"""M3-S1 — Shenzhen Symphony Orchestra first multi-source Runtime entry point.

Chain (mirrors ``run_szyyt.py`` three-state termination, M2 §3.2/§6)::

    szso.crawl(fetch_list=..., fetch_detail=..., today=...)   # List[Event]
      -> audit_log.start(source="szso", ...)                  # header + fsync first
      -> RunHandle.append_event(e, observed_at)               # NDJSON event rows
      -> RunHandle.finish(outcome, emittable_count, ...)      # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)              # three-table SQLite

Contract: M2_MULTI_SOURCE_RUNTIME_DESIGN.md (frozen) + M3-S0-R1 review
conclusions.  This is the ONLY new runtime entry point for SZSO; it reuses the
unchanged frozen ``sources.szso`` / ``pipeline.audit_log`` / ``pipeline.sqlite_store``.
It does NOT add an abstraction layer, does NOT implement ``run_source`` as a
public function (M2 R2-4), and does NOT modify any existing file.

Discovery termination reason uses **Route A** (M3-S1 §4):
  * the existing ``szso.crawl/discover`` swallows all three termination reasons
    (cap_reached / page_error_break / empty_page_end) and returns only
    ``List[Event]`` (szso.py:815-836, 839-853), so the specific reason cannot be
    reliably observed;
  * accordingly the source-level ``discovery`` status is reported **UNKNOWN**.
    We never claim Discovery COMPLETE from an empty page, a module constant, or
    a guess, and we do NOT modify ``szso.py`` to expose diagnostics.

``Discovery PARTIAL`` is a discovery-phase state, NOT a Runtime outcome.  It is
never auto-mapped to ``partial_failure``.  This stage implements no per-record
exception isolation and never uses nor fabricates ``partial_failure`` — only the
four fixed audit outcomes ``{ok_with_output, ok_zero, partial_failure,
full_failure}`` exist in audit_log (audit_log.py:31), and this script only ever
chooses ``ok_with_output`` / ``ok_zero`` / ``full_failure``.

``query_eligible`` follows M2 §3.1/§4.3: it is a log/projection-eligibility flag
(complete run_meta + no corruption), NOT a sign of run success and NOT a sign
that events are recommendable.

Three-state termination (mirrors run_szyyt.py, M2 §3.3):
  * State A  - crawl() failed before any append: ``finish("full_failure", 0,
                page_errors>=1, now)`` (full run_meta -> query_eligible may be 1,
                but zero event rows).
  * State B  - append_event() failed mid-run: MUST ``abort_close()`` (never
                finish) -> replay=incomplete -> query_eligible=0; successfully
                written observations are kept, but an incomplete run does not
                project them as canonical events.
  * State C  - normal completion: ``finish(outcome, actual_successful_appends,
                0, now)``; events_emitted is the real count.

Offline-first (M2 §7, M2-E): the first round and all M3-S1 tests run ``--offline``
so crawl() is injected with list-page + detail-page fetchers and never touches
the network.  The default online path (no ``--offline``) is kept only as a future
manual-smoke extension and is NOT part of this delivery/acceptance.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path


# --- Resolve the package root relative to THIS file (stable, CWD-independent).
_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import szso  # noqa: E402

# Route A: the existing interface does not expose the specific discovery
# termination reason (cap_reached / page_error_break / empty_page_end); all are
# swallowed inside szso.discover (szso.py:815-836).  We therefore report the
# discovery completeness state as UNKNOWN (M2 R2-2 / NEEDS_DECISION-3; M3-S1 §4).
_DISCOVERY_STATUS_ROUTE_A = "UNKNOWN"

# Map legacy list fixture names to a page number.  ``list305.html`` is the real
# page-1 fixture; ``list_pN.html`` is page N.  Any other "list*" file gets an
# ordinal from its trailing digits, else it is not treated as a list page.
_LIST_PAGE_RE = re.compile(r"list(?:_p)?(\d+)?\.html$")


def _list_page_number(name: str) -> int | None:
    """Return the 1-based page number for a list fixture file name, or None.

    ``list305.html`` -> 1 (legacy real page-1 fixture); ``list_p2.html`` -> 2;
    ``list_p3.html`` -> 3.  Files that do not look like list pages -> None."""
    m = _LIST_PAGE_RE.search(name)
    if not m:
        return None
    digits = m.group(1)
    if digits is None:
        # e.g. "list.html"-style -> treat as page 1.
        return 1
    num = int(digits)
    if num == 0:
        num = 1  # normalise "list305" -> 1 via the 305 trailing, handled below
    if num == 305:
        return 1  # legacy real page-1 fixture name
    return num


def _detail_slug(name: str) -> str | None:
    """Return the id slug for a detail fixture file name, or None.

    ``detail_rakhlin.html`` -> ``rakhlin``; the offline detail URL is then
    ``{BASE_URL}/infodetail.action?id=rakhlin&pid=305`` (szso.DETAIL_PATH)."""
    stem = name[:-len(".html")] if name.endswith(".html") else name
    if not stem.startswith("detail_"):
        return None
    slug = stem[len("detail_"):]
    return slug or None


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "szso"


def _load_offline(fixtures_dir: Path):
    """Build the offline injection point: list_pages + detail_pages.

    Returns ``(list_pages, detail_pages)`` where each is ``{url: html}``.

    * list page URLs use ``szso.LIST_PATH.format(page=N)``; list fixture pages
      are sorted by page number (smallest first) so discovery walks them in
      order.  A page that is absent raises ``KeyError`` from the fetcher, but
      discovery only reaches a present page if the previous one had rows; an
      empty final page (zero ``<a href=...infodetail...>`` rows) makes discovery
      stop naturally via ``if not rows: break`` (szso.py:822-823) — no SZSOError.
    * detail page URLs use ``szso.DETAIL_PATH.format(id=<slug>)`` and are served
      from ``detail_<slug>.html`` fixtures.

    No network is used: every URL the crawl asks for must be present here,
    otherwise crawl raises (State A).  The caller constructs a fixtures dir
    whose list pages reference exactly the detail fixtures it wants crawled.
    """
    fix = Path(fixtures_dir)

    list_pages: dict[str, str] = {}
    page_entries: list[tuple[int, str, Path]] = []
    for f in fix.glob("list*.html"):
        num = _list_page_number(f.name)
        if num is None:
            continue
        url = f"{szso.BASE_URL}{szso.LIST_PATH.format(page=num)}"
        page_entries.append((num, url, f))
    for num, url, f in sorted(page_entries, key=lambda e: e[0]):
        list_pages[url] = f.read_text(encoding="utf-8")

    detail_pages: dict[str, str] = {}
    for f in sorted(fix.glob("detail_*.html")):
        slug = _detail_slug(f.name)
        if slug is None:
            continue
        url = f"{szso.BASE_URL}{szso.DETAIL_PATH.format(id=slug)}"
        detail_pages[url] = f.read_text(encoding="utf-8")

    return list_pages, detail_pages


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="SZSO single-source Runtime E2E: crawl -> audit NDJSON -> SQLite")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--offline", action="store_true",
                        help="offline mode: inject list/detail fixtures (no network)")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/fixtures/szso)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD passed to crawl(today=...); default date.today()")
    parser.add_argument("--max-pages", type=int, default=szso.MAX_DISCOVERY_PAGES,
                        help="max discovery pages passed to crawl(max_pages=...); "
                             "default szso.MAX_DISCOVERY_PAGES")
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

    print(f"=== run_szso (M3-S1, Route A discovery=UNKNOWN) ===")
    print(f"  offline      : {args.offline}")
    print(f"  audit-dir    : {audit_dir}")
    print(f"  out          : {out_db}")
    print(f"  today        : {today.isoformat()}")
    print(f"  max-pages    : {args.max_pages}")

    # State any: create + fsync a fresh header BEFORE crawl I/O (audit_log.py
    # start() contract; ordering mirrors run_szyyt / szbo_smoke / szdjy_smoke).
    # A crash/network failure afterward leaves a replay-detectable `incomplete`.
    try:
        run_id, handle = audit_log.start(
            source=szso.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_szso@m3-s1",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    crawled_events = None
    discovery = _DISCOVERY_STATUS_ROUTE_A
    try:
        # 2) Black-box whole-run crawl (M2 decision 3).  Offline injection point.
        if args.offline:
            fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir \
                else _default_fixtures_dir()
            list_pages, detail_pages = _load_offline(fixtures_dir)

            def fetch_list(url: str) -> str:
                # A list page that is NOT part of the fixture set behaves like
                # the real archive running off its end: discovery's
                # ``except SZSOError: break`` (szso.py:819-820) turns it into a
                # natural stop of the discovery loop, not a crawl failure.
                try:
                    return list_pages[url]
                except KeyError:
                    raise szso.SZSOError(f"offline list page not provided: {url}") \
                        from None

            def fetch_detail(url: str) -> str:
                # A detail page that is not provided is a genuine crawl failure:
                # it propagates (State A), exactly like a missing detail in the
                # live run (szso.py:851 has no per-item guard).
                return detail_pages[url]

            crawled_events = szso.crawl(fetch_list=fetch_list,
                                        fetch_detail=fetch_detail,
                                        today=today,
                                        max_pages=args.max_pages)
        else:
            crawled_events = szso.crawl(today=today, max_pages=args.max_pages)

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
        # failure) MUST abort_close -> incomplete.  State A (crawl threw before
        # any append) MAY opt for finish("full_failure", ...) instead, which the
        # design permits because zero event rows were appended; we choose that
        # so the run carries an explicit full_failure meta (query_eligible may
        # be 1, zero events).  Any already-written observations are preserved by
        # rebuild, but an incomplete run does not project them as canonical
        # events.
        #
        # The termination state is determined by the branch actually executed
        # and the close result, NEVER inferred from handle.events_recorded: the
        # first append_event() may fail with events_recorded==0 and still be a
        # State B abort, not a State A.
        terminated = None  # see the TERMINATION log below
        if crawled_events is None:
            # State A: crawl failed before any append -> explicit full_failure.
            try:
                handle.finish("full_failure", 0, 1, audit_log.now_local_iso())
                terminated = "state_a_full_failure"   # run_meta written -> complete
            except Exception:
                # Writing the full_failure meta failed -> must fall back to
                # abort_close (no run_meta -> incomplete).
                try:
                    handle.abort_close()
                    terminated = "state_a_abort"      # no run_meta -> incomplete
                except Exception:
                    terminated = "state_a_abort_failed"
        else:
            # State B / any append-or-later failure -> abort, never finish.
            try:
                handle.abort_close()
                terminated = "state_b_abort"          # no run_meta -> incomplete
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
        return 3

    print(f"DISCOVERY     : {discovery}   # Route A: termination reason not "
          f"observable via existing crawl()")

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
