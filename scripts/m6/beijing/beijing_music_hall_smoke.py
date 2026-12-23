"""Live Discovery smoke for 北京音乐厅 (Beijing V1).

Calls only the public, token-free JSON API (verified live 2026-09-18):
    /yjzd-webapp/api/project/list?page=1&pageSize=50&...&yyyyMM=YYYY-MM&...
Read-only GET, no login/cookies. Not part of the default pytest run.

Usage (from the repo root, parent of chordin_event_crawler/):
    python scripts/beijing_music_hall_smoke.py [--month 2026-11] [--today 2026-09-18]
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

try:  # tolerate CJK / ¥ on a GBK Windows console
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main():
    import datetime
    parser = argparse.ArgumentParser()
    parser.add_argument("--month", default=None, help="YYYY-MM (default: a few future months)")
    parser.add_argument("--today", default=None, help="YYYY-MM-DD past-date gate")
    args = parser.parse_args()
    today = datetime.date.fromisoformat(args.today) if args.today else None

    from chordins_core.sources.beijing_music_hall import build_events, fetch_list

    months = [args.month] if args.month else ["2026-10", "2026-11", "2026-12"]
    events = []
    for month in months:
        try:
            payload = fetch_list(month)
        except Exception as exc:
            print(f"LIVE_FETCH_ERROR month={month}: {exc}")
            continue
        events.extend(build_events(payload, today=today))
    print(f"\nevents={len(events)}")
    for e in events:
        print(f"- {e.data_status} | {e.event_date} {e.start_time} | {e.venue} "
              f"| {e.ticket_price} {e.ticket_status} | {e.event_name}")
    n_verified = sum(1 for e in events if e.data_status == "VERIFIED")
    print(f"\nVERIFIED events recovered: {n_verified} / {len(events)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
