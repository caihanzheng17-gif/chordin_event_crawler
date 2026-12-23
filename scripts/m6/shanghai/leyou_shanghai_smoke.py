"""Bounded live Discovery smoke for Meet in Shanghai.

This intentionally calls only the Recon-confirmed public list endpoint.  It
does not request detail pages, ticket systems, or any restricted service.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from chordins_core.sources.leyou_shanghai import LeyouShanghaiError, fetch_page, records_to_events


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--search-key", default="音乐会")
    parser.add_argument("--size", type=int, default=100)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")

    try:
        page = fetch_page(site_code="cn", current=1, size=args.size, search_key=args.search_key)
        events = records_to_events(page.records[: args.limit])
    except LeyouShanghaiError as exc:
        print(f"LIVE_DISCOVERY_ERROR: {exc}")
        return 1

    print("LIVE_DISCOVERY_ONLY")
    print(f"total={page.total} pages={page.pages} returned={len(page.records)} inspected={len(events)}")
    for event in events:
        print(
            f"- {event.event_name} | date={event.event_date or 'UNKNOWN'} "
            f"| city={event.city or 'UNKNOWN'} | venue={event.venue or 'UNKNOWN'} "
            f"| source_url={event.source_url} | data_status={event.data_status}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
