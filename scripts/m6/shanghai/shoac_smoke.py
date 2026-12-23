"""
Minimal real-API smoke test for the SHOAC adapter. Not part of the pytest run —
it hits the live SHOAC public frontend API (the same verified endpoints the
adapter wraps). Run manually:

    python scripts/shoac_smoke.py [--limit N]

Flow: Discovery -> take the first N projectIds -> Show detail -> print the
parsed Events. Read-only; no login/tokens/cookies.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from chordins_core.sources import shoac  # noqa: E402
from chordins_core.sources.shoac import discover, fetch_discovery, fetch_show_detail, parse_show_detail_to_events  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=3)
    args = ap.parse_args()

    print("[1/3] Discovery (POST /good/theater/dongyi-products)")
    discovery_json = fetch_discovery()
    shows = discover(discovery_json)
    print(f"      discovered {len(shows)} products (testing first {min(args.limit, len(shows))})")

    if not shows:
        print("      (no products returned — nothing to test)")
        return

    total_events = 0
    for show in shows[: args.limit]:
        print(f"[2/3] Show detail for projectId={show.project_id} "
              f"(productId={show.product_id}) — {(show.title or '')[:40]}")
        detail_json = fetch_show_detail(show.project_id)
        code = detail_json.get("code")
        print(f"      business code={code}")
        if str(code) != "200" or not (detail_json.get("data") or {}).get("showInfoDetailList"):
            print("      (no sessions — skipping; this is the documented 1002 path "
                  "if a productId were ever passed instead of a projectId)")
            continue
        events = parse_show_detail_to_events(detail_json, show)
        print(f"[3/3] -> {len(events)} Event(s):")
        for e in events:
            total_events += 1
            print(f"      name={e.event_name!r} date={e.event_date} time={e.start_time} "
                  f"venue={e.venue} hall={e.venue_hall} price={e.ticket_price} "
                  f"status={e.ticket_status} data_status={e.data_status}")

    print(f"\nDone. {total_events} Event(s) parsed across {min(args.limit, len(shows))} project(s).")


if __name__ == "__main__":
    main()
