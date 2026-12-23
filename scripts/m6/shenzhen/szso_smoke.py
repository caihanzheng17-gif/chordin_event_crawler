#!/usr/bin/env python3
"""深圳交响乐团 (sso.org.cn) SZSO live smoke — real network.

Discovers the pid=305 archive rows, fetches each concert detail page, and
builds one Event per timed session through the unchanged build_event ->
normalize -> classify -> validate pipeline, with Adapter-layer venue pinning
(深圳音乐厅), cast enrichment (conductor/soloists, ensemble), programme
preservation, conservative ticket handling, and past-session filtering.

Prints the acceptance counters:

    RAW_COUNT / UPCOMING_COUNT / CITY_COUNT / VENUE_COUNT / CLASSICAL_COUNT /
    MIXED_COUNT / NON_CLASSICAL_COUNT / NEEDS_CHECK_COUNT / EXCEPTION_COUNT /
    DISCOVERY_STATUS
    + multi-session / venue-uniqueness / ticket_status / programme-coverage
      distributions

Run from the repo root:
    PYTHONIOENCODING=utf-8 python scripts/szso_smoke.py

If the network is unreachable the script reports LIVE_SMOKE=BLOCKED_BY_ENVIRONMENT
and returns a non-zero exit code (the fixture/offline suite is unaffected).
"""
import io
import os
import sys
from collections import Counter
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="ignore")

from chordins_core.sources import szso  # noqa: E402
from chordins_core.models.event import MusicScope  # noqa: E402


def main() -> int:
    today = date.today()
    print(f"=== SZSO (深圳交响乐团) live smoke ({today.isoformat()}) ===")

    # 1. Discovery: walk the pid=305 archive, skip metadata rows.
    try:
        items = szso.discover(fetch=szso._http_get, today=today,
                              max_pages=szso.MAX_DISCOVERY_PAGES)
        raw_count = len(items)
    except szso.SZSOError as exc:
        print(f"LIVE_SMOKE=BLOCKED_BY_ENVIRONMENT  EXCEPTION_COUNT=1  {exc}")
        return 1
    print(f"RAW_COUNT={raw_count}  (non-metadata rows on the crawled archive pages)")
    print("DISCOVERY_STATUS=PARTIAL  (the pid=305 archive is crawled up to a page "
          "cap and requires one detail fetch per row to confirm its real date; "
          "it is not a guaranteed-complete global index)")

    # 2. Fetch each detail, build one Event per timed session, and classify each
    #    event into confirmed-upcoming (date resolved & in the future) vs
    #    NEEDS_CHECK-undated (no resolvable date). Concerts whose resolved date is
    #    strictly in the past are past-filtered by the adapter and counted here.
    events = []
    exceptions = 0
    past_filtered = 0
    for item in items:
        try:
            html = szso._http_get(item.source_url)
        except Exception as exc:  # per-page resilience; count and continue
            exceptions += 1
            print(f"  !! {item.title}: {exc}")
            continue
        concert = szso.parse_detail(html, item)
        if concert.date:
            try:
                d = date.fromisoformat(concert.date)
                if d < today:
                    # whole day already past -> every session is filtered out
                    past_filtered += len(concert.sessions)
                    continue
            except ValueError:
                pass
        events.extend(szso.build_events_from_detail(html, item, today))

    confirmed_upcoming = [e for e in events
                          if e.event_date and date.fromisoformat(e.event_date) >= today]
    needs_check_undated = [e for e in events if not e.event_date]
    print(f"CONFIRMED_UPCOMING={len(confirmed_upcoming)}  "
          f"NEEDS_CHECK_UNDATED={len(needs_check_undated)}  "
          f"PAST_FILTERED={past_filtered}  EXCEPTION_COUNT={exceptions}")
    print(f"(total built events: {len(events)}; RAW rows: {raw_count})")

    # 3. Acceptance filters (over total built events).
    city_ok = [e for e in events if e.city == szso.CITY]
    venue_ok = [e for e in events if e.venue]
    classical = [e for e in events if e.music_scope == MusicScope.CLASSICAL]
    mixed = [e for e in events if e.music_scope == MusicScope.MIXED]
    non_classical = [e for e in events if e.music_scope == MusicScope.NON_CLASSICAL]
    print(f"CITY_COUNT={len(city_ok)}  (city={szso.CITY})")
    print(f"VENUE_COUNT={len({'/'.join([e.venue, e.venue_hall or '']) for e in venue_ok})}"
          f"  distinct venue(+hall) slots")
    print(f"CLASSICAL_COUNT={len(classical)}  MIXED_COUNT={len(mixed)}  "
          f"NON_CLASSICAL_COUNT={len(non_classical)}")
    print(f"NEEDS_CHECK_COUNT={len(needs_check_undated)}")

    # 4. Multi-session, ticket-status, programme coverage distributions.
    by_day: Counter = Counter((e.event_date, e.venue) for e in events)
    multi_days = {day for day, n in by_day.items() if n > 1}
    ticket_dist = Counter(e.ticket_status for e in events)
    prog_cov = sum(1 for e in events if e.program)
    print(f"MULTI_SESSION_DAYS={len(multi_days)}  (date+venue days with >1 timed "
          f"session; e.g. 拉赫林的疯狂一日 11:00/16:00/20:30)")
    print("TICKET_STATUS=" + ", ".join(f"{k}={v}" for k, v in sorted(ticket_dist.items())))
    print(f"PROGRAM_COVERAGE={prog_cov}/{len(events)}")

    overall = ("RAW=%d CONFIRMED_UPCOMING=%d NEEDS_CHECK_UNDATED=%d PAST_FILTERED=%d "
               "CITY=%d VENUE=%d CLASSICAL=%d MIXED=%d NON_CLASSICAL=%d "
               "EXCEPTION=%d DISCOVERY_STATUS=PARTIAL")
    print(overall % (raw_count, len(confirmed_upcoming), len(needs_check_undated),
                     past_filtered, len(city_ok), len(venue_ok),
                     len(classical), len(mixed), len(non_classical), exceptions))

    # 5. Sample (up to 12) confirmed-future events, then undated ones.
    print("\n--- event samples (confirmed upcoming) ---")
    for e in sorted(confirmed_upcoming,
                    key=lambda x: (x.event_date or "", x.start_time or ""))[:12]:
        print(f"  [{e.event_date} {e.start_time}] {e.event_name} | "
              f"{e.city}/{e.venue}/{e.venue_hall} | {e.ticket_status} | "
              f"{e.ticket_price} | {e.music_scope} | {e.data_status} | "
              f"prog={'Y' if e.program else '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
