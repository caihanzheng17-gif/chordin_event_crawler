#!/usr/bin/env python3
"""Phase 2 S2 — 深圳音乐厅 single-source end-to-end runtime chain (offline-first).

Chain::

    szyyt.crawl(home_html=..., fetcher=..., today=...)     # List[Event]
      -> audit_log.start(source="szyyt", ...)              # header + fsync first
      -> RunHandle.append_event(e, observed_at)            # NDJSON event rows
      -> RunHandle.finish(outcome, emittable_count, ...)   # run_meta
      -> sqlite_store.rebuild(audit_dir, out_db)           # three-table SQLite

Design: PHASE2_S1_SINGLE_SOURCE_E2E_DESIGN.md (§5 CLI, §3.2 three-state
termination, §6 T1-T10).  This script is the ONLY new runtime entry point; it
reuses the unchanged frozen ``szyyt.crawl`` / ``audit_log`` / ``sqlite_store``.

Three-state termination (design §3.2):
  * State A  - crawl() failed before any append: may ``finish("full_failure",
                0, 1, now)`` (query_eligible may be 1, but zero event rows).
  * State B  - append_event() failed mid-run: MUST ``abort_close()`` (never
                finish) -> replay=incomplete -> query_eligible=0; successfully
                written observations are kept but never projected to ``events``.
  * State C  - normal completion: ``finish(outcome, actual_successful_appends,
                0, now)``; events_emitted is the real count, never the crawl
                return length when a partial append already failed.

Offline-first (decision 10): first round and tests pass ``--offline`` so
crawl() is injected with fixtures home_html + detail fetcher and never touches
the network.  The default online path (no --offline) is kept only as a future
manual-smoke extension and is NOT part of this delivery/acceptance.

``sqlite_store.rebuild`` is called IN-PROCESS (``from pipeline import
sqlite_store``) — never via a subprocess — so no CWD-dependent ``sys.path``
leaks in (design §5).  This script resolves the code root from ``__file__`` so
it is independent of the caller's current working directory.
"""

import argparse
from datetime import date, datetime
import io
import os
from pathlib import Path
import sys


# --- Resolve the package root relative to THIS file (stable, CWD-independent).
# Design §5: mirrors the stable relative-__file__ convention (e.g.
# anticket_smoke.py), NOT the CWD-dependent "sys.path.insert(0, \".\")".
_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import szyyt  # noqa: E402


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "szyyt"


def _load_offline(fixtures_dir: Path):
    """Build the offline injection point: home_html + a detail fetcher.

    Returns (home_html, fetcher).  ``features_dir`` must contain
    ``homepage.html`` plus the ``show_<id>.html`` detail fixtures referenced by
    the injected homepage.  A fetcher that is asked for a URL with no matching
    fixture raises KeyError -> crawl() throws -> State A.  No network is used.
    """
    fix = Path(fixtures_dir)
    home = (fix / "homepage.html").read_text(encoding="utf-8")
    pages = {}
    for f in sorted(fix.glob("show_*.html")):
        url = f"https://www.szyyt.com/performance/{f.name}"
        pages[url] = f.read_text(encoding="utf-8")

    def fetcher(url: str) -> str:
        return pages[url]

    return home, fetcher


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="Shenzhen Concert Hall single-source E2E: crawl -> audit NDJSON -> SQLite")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--offline", action="store_true",
                        help="offline mode: inject fixtures (no network)")
    parser.add_argument("--fixtures-dir", default=None,
                        help="override fixtures root (default <code root>/fixtures/szyyt)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD passed to crawl(today=...); default date.today()")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    # UTF-8 stdout so non-ASCII titles print safely on Windows terminals.
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    audit_dir = Path(args.audit_dir)
    out_db = args.out
    today = _parse_today(args.today)

    print(f"=== run_szyyt (Phase 2 S2) ===")
    print(f"  offline      : {args.offline}")
    print(f"  audit-dir    : {audit_dir}")
    print(f"  out          : {out_db}")
    print(f"  today        : {today.isoformat()}")

    # State any: create + fsync a fresh header BEFORE crawl I/O (audit_log.py:199
    # contract; ordering matches szbo_smoke / szdjy_smoke). A crash/network
    # failure afterward leaves a replay-detectable `incomplete` run.
    try:
        run_id, handle = audit_log.start(
            source=szyyt.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_szyyt@phase2-s1",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    crawled_events = None
    try:
        # 2) Black-box whole-run crawl (decision 3).  Offline injection point.
        if args.offline:
            fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir else _default_fixtures_dir()
            home_html, fetcher = _load_offline(fixtures_dir)
            crawled_events = szyyt.crawl(home_html=home_html, fetcher=fetcher, today=today)
        else:
            crawled_events = szyyt.crawl(today=today)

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
        # Unified single termination point (design §3.2). State B (append
        # mid-run failure) MUST abort_close -> incomplete. State A (crawl threw
        # before any append) MAY opt for finish("full_failure", 0, 1, now)
        # instead, which the design permits because zero event rows were
        # appended; we choose that so the run carries an explicit full_failure
        # meta (query_eligible may be 1, zero events).  Any already-written
        # observations are preserved by rebuild, never projected.
        if handle.events_recorded == 0 and crawled_events is None:
            # State A: crawl failed before any append -> explicit full_failure.
            try:
                handle.finish("full_failure", 0, 1, audit_log.now_local_iso())
            except Exception:
                try:
                    handle.abort_close()
                except Exception:
                    pass
        else:
            # State B / any append-or-later failure -> abort, never finish.
            try:
                handle.abort_close()
            except Exception:
                pass
        print(f"RUN_ERROR      : {exc}", file=sys.stderr)
        print(f"TERMINATION    : state-B abort_close -> incomplete"
              if handle.events_recorded > 0 else
              f"TERMINATION    : state-A full_failure -> complete(0 events)",
              file=sys.stderr)
        return 3

    # 5) In-process rebuild (no subprocess; design §5).
    try:
        result = sqlite_store.rebuild(audit_dir, out_db)
    except Exception as exc:
        print(f"REBUILD_ERROR  : {exc}", file=sys.stderr)
        print("target DB left untouched (temp cleaned, nothing replaced)", file=sys.stderr)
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
