"""Live Discovery smoke for KAJIMOTO (梶本音楽事務所) — V1.4-B1 B1-A.

Calls only the public, server-rendered pages verified in recon:
  * https://www.kajimotomusic.com/concerts/schedule/   (Discovery, session cards)
  * https://www.kajimotomusic.com/concerts/{slug}/     (project detail; enrich)

Read-only; no login/tokens/cookies. Not part of the default pytest run.

It prints the China (上海/北京) sessions found on the schedule, then — when a
detail URL is available and reachable — the enriched Event fields for that
project's China sessions. A single bad candidate is reported, not swallowed.
"""
import argparse
import os
import sys
import io

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "chordin_event_crawler"))

from sources.kajimoto import (  # noqa: E402
    SOURCE_NAME,
    KajimotoError,
    build_events_from_project,
    build_events_from_schedule,
    china_entries,
    fetch_project,
    fetch_schedule,
    parse_project,
    parse_schedule,
)


def main():
    out = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--projects", action="store_true",
                        help="also fetch each China project's detail page for "
                             "program/price enrichment")
    args = parser.parse_args()

    try:
        html = fetch_schedule()
    except KajimotoError as exc:
        out.write(f"KAJIMOTO_SMOKE_ERROR (schedule fetch): {exc}\n")
        return 1

    entries = parse_schedule(html)
    china = china_entries(entries)
    out.write("KAJIMOTO_LIVE_SMOKE\n")
    out.write(f"schedule_cards={len(entries)}\n")
    out.write(f"china_sessions={len(china)}\n")

    # Schedule (Discovery) events — one Event per China session.
    try:
        schedule_events = build_events_from_schedule(html)
    except KajimotoError as exc:
        out.write(f"KAJIMOTO_SMOKE_ERROR (build schedule events): {exc}\n")
        schedule_events = []

    for e in schedule_events:
        out.write(
            f"  [schedule] city={e.city} date={e.event_date} time={e.start_time} "
            f"venue={e.venue}/{e.venue_hall} name={e.event_name!r} "
            f"status={e.data_status} id={e.event_id}\n"
        )

    # Optional project enrichment — a bad detail page is reported, not fatal.
    if args.projects:
        for entry in china:
            if not entry.detail_url:
                continue
            try:
                detail_html = fetch_project(entry.detail_url)
            except KajimotoError as exc:
                out.write(f"  [detail] {entry.detail_url}: FETCH_ERROR {exc}\n")
                continue
            try:
                events = build_events_from_project(detail_html, entry.detail_url)
            except KajimotoError as exc:
                out.write(f"  [detail] {entry.detail_url}: PARSE_ERROR {exc}\n")
                continue
            for e in events:
                out.write(
                    f"  [detail] city={e.city} date={e.event_date} time={e.start_time} "
                    f"venue={e.venue}/{e.venue_hall} name={e.event_name!r} "
                    f"price={e.ticket_price} id={e.event_id}\n"
                )

    out.write(f"\nChina events recovered: {len(schedule_events)} (source={SOURCE_NAME})\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
