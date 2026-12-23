"""Live weekly-ledger smoke for 北京旅游网 (Beijing V1.1).

Read-only GETs only (article -> xlsx), no login/cookies. Not part of the
default pytest run. Reports the real VERIFIED / NEEDS_CHECK distribution and
limitations rather than claiming completeness.

Usage (from the repo root, parent of chordin_event_crawler/):
    python scripts/beijing_tourism_smoke.py [--today YYYY-MM-DD]
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

try:  # tolerate CJK on a GBK Windows console
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main():
    import datetime
    from collections import Counter
    from chordins_core.sources.beijing_tourism import (
        fetch_article, _extract_cs_article, _xlsx_url, fetch_xlsx,
        parse_xlsx, rows_to_events,
    )

    parser = argparse.ArgumentParser()
    parser.add_argument("--today", default=None, help="YYYY-MM-DD (default: today)")
    args = parser.parse_args()
    today = datetime.date.fromisoformat(args.today) if args.today else datetime.date.today()

    try:
        html = fetch_article()
    except Exception as exc:
        print(f"LIVE_FETCH_ERROR article: {exc}")
        return 1
    url = _xlsx_url(_extract_cs_article(html), html)
    print(f"xlsx url: {url}")
    try:
        xlsx = fetch_xlsx(url)
    except Exception as exc:
        print(f"LIVE_FETCH_ERROR xlsx: {exc}")
        return 1
    rows = parse_xlsx(xlsx, source_url=url)
    events = rows_to_events(rows, today=today)

    print(f"\nrows={len(rows)}  events(CLASSICAL|MIXED)={len(events)}")
    print("scope:", dict(Counter(e.music_scope for e in events)))
    print("data_status:", dict(Counter(e.data_status for e in events)))
    print("event_status:", dict(Counter(e.event_status for e in events)))
    venues = {e.venue for e in events}
    print(f"distinct venues: {len(venues)}")
    for e in sorted(events, key=lambda x: (x.event_date or "", x.venue or "")):
        print(f"- {e.data_status} | {e.event_date} {e.start_time} | {e.venue} "
              f"| {e.music_scope} | {e.event_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
