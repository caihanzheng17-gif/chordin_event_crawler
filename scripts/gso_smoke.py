#!/usr/bin/env python3
"""GSO (广州交响乐团) live smoke — real network.

Discovers the current 2026/27 season from the four series pagesholiday, fetches
each upcoming concert page, builds one Event per page through the unchanged
build_event -> normalize -> classify -> validate pipeline (venue identity and
city pinned at the Adapter layer), and prints the acceptance counters:

    RAW_COUNT / UPCOMING_COUNT / CITY_COUNT / VENUE_COUNT / CLASSICAL_COUNT /
    NEEDS_CHECK_COUNT / EXCEPTION_COUNT / DISCOVERY_STATUS

plus a sample of built events and the buy-link availability diagnostic.

Run from the repo root:
    PYTHONIOENCODING=utf-8 python scripts/gso_smoke.py
"""
import io
import sys
from collections import Counter
from datetime import date

sys.path.insert(0, ".")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="ignore")

from chordins_core.sources import gso  # noqa: E402
from chordins_core.models.event import DataStatus, MusicScope  # noqa: E402


def main() -> int:
    today = date.today()
    print(f"=== GSO live smoke ({today.isoformat()}) ===")

    # 1. Discovery: enumerate the season from the four series pages.
    try:
        concerts = gso.discover()
        raw_count = len(concerts)
    except gso.GSOError as exc:
        print(f"EXCEPTION_COUNT=1  DISCOVERY_STATUS=ERROR  {exc}")
        return 1
    print(f"RAW_COUNT={raw_count}  (upcoming concert pages discovered)")
    print(f"DISCOVERY_STATUS=PARTIAL  (four 2026/27 series pages; no sitewide "
          f"index/sitemap; venue/twin-city one-offs may be unpublished)")

    # 2. Fetch each concert page and build one Event.
    events = []
    exceptions = 0
    buy_statuses = Counter()
    for c in concerts:
        try:
            html = gso.fetch_concert(c.source_url)
            detail = gso.parse_detail(html, c)
            buy_statuses[gso.buy_url_status(detail.buy_url)] += 1
            evs = gso.build_events_from_detail(html, c, today=today)
            events.extend(evs)
        except Exception as exc:  # per-page resilience; count and continue
            exceptions += 1
            print(f"  !! {c.slug_date} {c.title}: {exc}")
    print(f"UPCOMING_COUNT={len(events)}  EXCEPTION_COUNT={exceptions}")
    print("BUY_LINK_STATUS=" + ", ".join(f"{k}={v}" for k, v in buy_statuses.items()))

    # 3. Acceptance filters.
    city_ok = [e for e in events if e.city == gso.CITY]
    venue_ok = [e for e in events if e.venue == gso.CANONICAL_VENUE]
    classical = [e for e in events if e.music_scope == MusicScope.CLASSICAL]
    needs_check = [e for e in events if e.data_status == DataStatus.NEEDS_CHECK]
    print(f"CITY_COUNT={len(city_ok)}  (city={gso.CITY})")
    print(f"VENUE_COUNT={len(venue_ok)}  (venue={gso.CANONICAL_VENUE})")
    print(f"CLASSICAL_COUNT={len(classical)}")
    print(f"NEEDS_CHECK_COUNT={len(needs_check)}")

    # 4. Sample (up to 6) future events.
    print("\n--- event samples ---")
    for e in sorted(events, key=lambda x: x.event_date or "")[:6]:
        print(f"  [{e.event_date} {e.start_time}] {e.event_name} | "
              f"{e.city}/{e.venue}/{e.venue_hall} | {e.conductor} / {e.soloists} | "
              f"{e.ticket_price} | {e.music_scope} | {e.data_status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
