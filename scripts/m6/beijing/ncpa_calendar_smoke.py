"""Live Discovery smoke for the NCPA calendar-JSON layer (Beijing V1).

Calls only the public, token-free calendar endpoint (verified live 2026-09-18):
    /was5/web/search?channelid=263964&ycid=73&month=YYYY-MM
Read-only GET, no login/cookies. Not part of the default pytest run.

Usage (from the repo root, parent of chordin_event_crawler/):
    python scripts/ncpa_calendar_smoke.py [--month 2026-11] [--today 2026-09-18]
    python scripts/ncpa_calendar_smoke.py --enrich   # also try wticket prices (best-effort)
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from chordins_core.sources.ncpa import (  # noqa: E402
    fetch_calendar,
    fetch_sessions,
    calendar_to_events,
)

try:  # tolerate CJK / ¥ on a GBK Windows console
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main():
    import datetime
    parser = argparse.ArgumentParser()
    parser.add_argument("--month", default=None, help="YYYY-MM (default: a few future months)")
    parser.add_argument("--today", default=None, help="YYYY-MM-DD past-date gate")
    parser.add_argument("--enrich", action="store_true",
                        help="best-effort wticket price/status enrichment")
    args = parser.parse_args()
    today = datetime.date.fromisoformat(args.today) if args.today else None

    months = [args.month] if args.month else ["2026-10", "2026-11", "2026-12"]
    sessions, n_events = [], 0
    for month in months:
        got = fetch_calendar(month)
        sessions.extend(got)
    print(f"LIVE_DISCOVERY_ONLY (NCPA calendar, {len(sessions)} dated records)")

    enrichment = fetch_sessions if args.enrich else None
    events = calendar_to_events(sessions, today=today, session_fetch=enrichment)
    print(f"events={len(events)}")
    for e in events:
        if e.data_status == "VERIFIED":
            print(f"- VERIFIED | {e.event_date} {e.start_time} | {e.venue}/{e.venue_hall} "
                  f"| {e.ticket_price} {e.ticket_status} | {e.event_name}")
    n_verified = sum(1 for e in events if e.data_status == "VERIFIED")
    print(f"\nVERIFIED events recovered: {n_verified} / {len(events)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
