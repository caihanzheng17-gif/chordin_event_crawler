#!/usr/bin/env python3
"""One-off controlled REAL verification of the SHOAC M6 program enrichment
(M7_GZDJY-style boundary: read-only verification of ONE qualifying live project).

Picks the single project that satisfies all five qualifying conditions
(future / concrete session / ticket ON_SALE / projectDesp has clear repertoire /
detail fetchable) and drives it through the SAME chain run_shoac --real uses, but
scoped to that one project so network load stays minimal (each endpoint fetched
exactly once):

    fetch_show_detail(pid)            # sessions (date/time/venue/price/status)
    fetch_project_detail(pid)         # projectDesp -> extract_program (ONCE)
      -> parse_show_detail_to_events(detail, discovered, program=extract_program(...))
      -> aubit_log.start(header-first) -> append_event -> finish
      -> sqlite_store.rebuild(audit_dir, out_db)

Boundaries honored (task): performers NOT extracted (stays None); ticket_status /
classification rules untouched; project-detail failure only drops the program
(events still emitted); each project detail requested at most once. This driver
reuses the frozen sources/shoac + pipeline.audit_log + pipeline.sqlite_store
unchanged and modifies no existing file.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..",
                                          "chordin_event_crawler"))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from pipeline import audit_log  # noqa: E402
from pipeline import sqlite_store  # noqa: E402
from sources import shoac  # noqa: E402

# The single qualifying live sample (verified 2026-12-02): 拉赫玛尼诺夫之夜.
PROJECT_ID = "1321484064917864448"
PRODUCT_ID = "10146000"
TITLE = ("探索俄罗斯音乐节——拉赫玛尼诺夫之夜 "
         "艺术总监:孔祥东 指挥:张亮 演奏:上")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="one-off SHOAC program real verify")
    ap.add_argument("--audit-dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    audit_dir = Path(args.audit_dir)
    out_db = args.out
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    run_id, handle = audit_log.start(
        source=shoac.SOURCE_NAME,
        started_at=audit_log.now_local_iso(),
        app_version="verify_shoac_program@real",
        directory=audit_dir,
    )
    print(f"RUN_ID        : {run_id}")

    events = None
    failures = []
    try:
        detail = shoac.fetch_show_detail(PROJECT_ID)
        # fetch project-detail once; on failure program stays None (events survive)
        try:
            project_detail = shoac.fetch_project_detail(PROJECT_ID)
            program = shoac.extract_program(project_detail)
        except Exception as exc:
            program = None
            failures.append((PROJECT_ID,
                             f"project-detail skipped: {type(exc).__name__}: {exc}"))
        discovered = shoac.DiscoveredShow(
            project_id=PROJECT_ID, product_id=PRODUCT_ID, title=TITLE)
        events = shoac.parse_show_detail_to_events(detail, discovered, program=program)

        events_written = 0
        for e in events:
            handle.append_event(e, audit_log.now_local_iso())
            events_written += 1
        outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, 0, audit_log.now_local_iso())
        print(f"PROGRAM       : {'present' if program else 'EMPTY'}")
        print(f"EVENTS_RECORDED: {events_written}")
        for e in events:
            print(f"  {e.event_date} {e.start_time} | {e.venue}/{e.venue_hall} | "
                  f"scope={e.music_scope} status={e.data_status} "
                  f"ticket={e.ticket_status} program={bool(e.program)}")
    except Exception as exc:
        print(f"RUN_ERROR     : {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3

    for pid, reason in failures:
        print(f"REAL_FAIL     : project={pid} reason={reason}", file=sys.stderr)

    try:
        result = sqlite_store.rebuild(audit_dir, out_db)
    except Exception as exc:
        print(f"REBUILD_ERROR : {exc}", file=sys.stderr)
        return 2
    print("REBUILD_STATUS=OK")
    print(f"  runs_rebuilt={result.runs_rebuilt} observations={result.observations} "
          f"events_projected={result.events_projected}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
