"""Live Le You Detail-bridge smoke.

Compares the Discovery-only result against the enriched result for the same set
of records, so a human reviewer can see exactly how many records the public SSR
detail page upgrades (time + price recovered; some reach VERIFIED).

Calls only the public endpoints verified in recon: the Discovery paged JSON and
the public SSR detail pages (96%+ reachable). Read-only; no login/tokens.

Usage (from the repo root, parent of chordin_event_crawler/):
    python scripts/leyou_detail_bridge_smoke.py [--limit N]
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from chordins_core.sources.leyou_shanghai import (  # noqa: E402
    LeyouShanghaiError,
    fetch_detail,
    fetch_page,
    parse_detail,
    records_to_events,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--search-key", default="音乐会")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")

    try:
        page = fetch_page(site_code="cn", current=1, size=100, search_key=args.search_key)
    except LeyouShanghaiError as exc:
        print(f"LIVE_DISCOVERY_ERROR: {exc}")
        return 1

    records = page.records[: args.limit]

    # Discovery-only baseline (no detail bridge).
    baseline = records_to_events(records)

    # Enriched: fetch + parse each record's public detail page.
    def enrich(record):
        return parse_detail(fetch_detail(record))

    enriched = records_to_events(records, enrich_detail=enrich)

    print("LIVE_LEYOU_DETAIL_BRIDGE")
    print(f"records_inspected={len(records)}")
    print(
        f"discovery_only: events={len(baseline)} "
        f"verified={sum(e.data_status == 'VERIFIED' for e in baseline)} "
        f"need_check={sum(e.data_status == 'NEEDS_CHECK' for e in baseline)}"
    )
    print(
        f"enriched:       events={len(enriched)} "
        f"verified={sum(e.data_status == 'VERIFIED' for e in enriched)} "
        f"need_check={sum(e.data_status == 'NEEDS_CHECK' for e in enriched)}"
    )
    print()
    for bc, ec in zip(baseline, enriched):
        if ec.start_time or ec.ticket_price:
            flag = "UPGRADE" if (ec.start_time and not bc.start_time) else "detail"
            print(
                f"[{flag}] {ec.event_name[:46]:46s} "
                f"date={ec.event_date} time={ec.start_time or '-'} "
                f"price={ec.ticket_price or '-'} status={ec.data_status}"
            )
        else:
            print(f"[no-detail] {ec.event_name[:46]:46s} date={ec.event_date or '-'} status={ec.data_status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
