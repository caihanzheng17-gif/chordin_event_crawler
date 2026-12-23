"""Small live smoke for the verified Anticket public endpoints.

Default limit is intentionally 3.  This script is manual-only and never runs
as part of pytest.
"""
import argparse
from datetime import datetime
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from chordins_core.sources.anticket import (
    AnticketError,
    discover,
    fetch_detail,
    fetch_discovery,
    fetch_session_dates,
    fetch_sessions,
    parse_detail,
    parse_program_metadata,
    parse_session_dates,
    parse_sessions,
    sessions_to_events,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--delay", type=float, default=0.8)
    args = parser.parse_args()

    try:
        discovered = discover(fetch_discovery())
        today = datetime.now().strftime("%Y-%m-%d")
        future = [p for p in discovered if (p.start_time or "")[:10] >= today]
        programs = future[: max(0, args.limit)]
    except AnticketError as exc:
        print(f"DISCOVERY_ERROR: {exc}")
        return 1

    print(f"DISCOVERY total={len(discovered)} future_selected={len(programs)}")
    if not programs:
        print("NO_PROGRAMS")
        return 0

    total_events = 0
    had_error = False
    for program in programs:
        try:
            detail_payload = fetch_detail(program.program_id)
            detailed = parse_detail(detail_payload, program)
            metadata = parse_program_metadata(detail_payload)
            dates_payload = fetch_session_dates(program.program_id)
            dates = parse_session_dates(dates_payload)
            program_events = []
            for date in dates:
                sessions_payload = fetch_sessions(program.program_id, date)
                program_events.extend(
                    sessions_to_events(
                        detailed,
                        parse_sessions(sessions_payload),
                        metadata,
                        session_date=date,
                    )
                )
                time.sleep(max(0.0, args.delay))
            total_events += len(program_events)
            print(
                f"PROGRAM id={program.program_id} title={program.title!r} "
                f"dates={len(dates)} events={len(program_events)}"
            )
            for event in program_events:
                print(
                    f"  EVENT {event.event_date} {event.start_time} "
                    f"{event.venue}/{event.venue_hall} "
                    f"{event.ticket_price} {event.ticket_status} {event.data_status}"
                )
        except AnticketError as exc:
            had_error = True
            print(f"PROGRAM_ERROR id={program.program_id}: {exc}")
        time.sleep(max(0.0, args.delay))

    print(f"TOTAL_EVENTS={total_events}")
    return 1 if had_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
