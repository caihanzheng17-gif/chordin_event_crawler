#!/usr/bin/env python3
"""深圳大剧院 SZDJY live smoke — real network.

Discovers the current 乐团演出 (catid=236) listing (the resident 深圳大剧院爱乐
乐团 concerts), fetches each upcoming concert detail page, and builds one Event
per page through the unchanged build_event -> normalize -> classify -> validate
pipeline (venue identity 深圳大剧院 pinned at the Adapter layer). Prints the
standard acceptance counters:

    RAW_COUNT / UPCOMING_COUNT / CITY_COUNT / VENUE_COUNT / CLASSICAL_COUNT /
    NEEDS_CHECK_COUNT / EXCEPTION_COUNT / DISCOVERY_STATUS

plus a sample of built events and the buy-link availability diagnostic.

Run from the repo root:
    PYTHONIOENCODING=utf-8 python scripts/szdjy_smoke.py
"""
import io
import argparse
import sys
from datetime import date

sys.path.insert(0, ".")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="ignore")

from chordins_core.sources import szdjy  # noqa: E402
from chordins_core.models.event import DataStatus, MusicScope  # noqa: E402
from chordins_core.pipeline import audit_log  # noqa: E402


def _args(argv=None):
    parser = argparse.ArgumentParser(description="SZDJY live smoke")
    parser.add_argument("--audit-dir", help="explicit local directory for append-only Event snapshots")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    today = date.today()
    print(f"=== SZDJY live smoke ({today.isoformat()}) ===")

    audit = None
    if args.audit_dir:
        try:
            _, audit = audit_log.start(
                source="szdjy",
                started_at=audit_log.now_local_iso(),
                app_version="szdjy_smoke@v1.6-b1",
                directory=args.audit_dir,
            )
        except Exception as exc:
            print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
            return 1

    # 1. Discovery: the 乐团演出 sub-section (classical scope; catid=236).
    try:
        list_html = szdjy.fetch_list()
        shows = szdjy.discover(list_html, today=today)
        raw_count = len(shows)
    except Exception as exc:  # any discovery failure -> full_failure (spec)
        print(f"EXCEPTION_COUNT=1  DISCOVERY_STATUS=ERROR  {exc}")
        if audit is not None:
            try:
                audit.finish("full_failure", 0, 0, audit_log.now_local_iso())
            except Exception as audit_exc:
                print(f"AUDIT_ERROR=finish_failed  {audit_exc}", file=sys.stderr)
        return 1
    print(f"RAW_COUNT={raw_count}  (upcoming 乐团演出 concerts discovered)")
    print(f"DISCOVERY_STATUS=PARTIAL  (乐团演出=catid236 only; the wider "
          f"演出信息 list mixes non-classical genres and is out of scope; no "
          f"sitewide classical archive index)")

    # 2. Fetch each concert detail page and build one Event.
    events = []
    exceptions = 0
    audit_errors = 0
    buy_link_count = 0
    for s in shows:
        try:
            html = szdjy.fetch_detail(s.source_url)
            evs = szdjy.build_events_from_detail(html, s, today=today)  # fills s.buy_url
            if s.buy_url:
                buy_link_count += 1
            events.extend(evs)
            if audit is not None:
                for event in evs:
                    try:
                        audit.append_event(event, audit_log.now_local_iso())
                    except Exception as audit_exc:
                        audit_errors += 1
                        print(f"AUDIT_ERROR=event_write_failed  {audit_exc}", file=sys.stderr)
        except Exception as exc:  # per-page resilience; count and continue
            exceptions += 1
            print(f"  !! {s.id} {s.title}: {exc}")
    print(f"UPCOMING_COUNT={len(events)}  EXCEPTION_COUNT={exceptions}")
    print(f"BUY_LINK_COUNT={buy_link_count}  (ticket.szdjy.net "
          f"project_detail links found on fetched pages)")

    # 3. Acceptance filters.
    city_ok = [e for e in events if e.city == szdjy.CITY]
    venue_ok = [e for e in events if e.venue == szdjy.CANONICAL_VENUE]
    classical = [e for e in events if e.music_scope == MusicScope.CLASSICAL]
    needs_check = [e for e in events if e.data_status == DataStatus.NEEDS_CHECK]
    print(f"CITY_COUNT={len(city_ok)}  (city={szdjy.CITY})")
    print(f"VENUE_COUNT={len(venue_ok)}  (venue={szdjy.CANONICAL_VENUE})")
    print(f"CLASSICAL_COUNT={len(classical)}")
    print(f"NEEDS_CHECK_COUNT={len(needs_check)}")

    # 4. Sample of future events.
    print("\n--- event samples ---")
    for e in sorted(events, key=lambda x: x.event_date or "")[:6]:
        print(f"  [{e.event_date} {e.start_time}] {e.event_name} | "
              f"{e.city}/{e.venue}/{e.venue_hall} | {e.conductor} / {e.soloists} | "
              f"{e.ticket_price} | {e.music_scope} | {e.data_status}")
    print("\nNote: ticket_status is ALWAYS UNKNOWN (szdjy exposes no explicit "
          "status token; a buy link is not on-sale evidence).")
    if audit is not None:
        outcome = ("partial_failure" if exceptions else
                   ("ok_with_output" if events else "ok_zero"))
        try:
            audit.finish(outcome, len(events), exceptions, audit_log.now_local_iso())
        except Exception as audit_exc:
            audit_errors += 1
            print(f"AUDIT_ERROR=finish_failed  {audit_exc}", file=sys.stderr)
        if audit_errors:
            print(f"AUDIT_STATUS=FAILED  AUDIT_ERRORS={audit_errors}", file=sys.stderr)
            return 1
        print(f"AUDIT_STATUS=OK  RUN_ID={audit.run_id}  EVENTS_RECORDED={audit.events_recorded}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
