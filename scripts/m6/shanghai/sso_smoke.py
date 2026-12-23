"""Small live SSO verification: one discovery row and its related calls."""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from chordins_core.sources.sso import (
    SSOError,
    build_events,
    discover,
    fetch_detail,
    fetch_discovery,
    fetch_price,
    fetch_schedule,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--program-id", default="21756")
    args = parser.parse_args()
    try:
        programs = discover(fetch_discovery())
        program = next((item for item in programs if item.program_id == args.program_id), None)
        if program is None:
            print(f"program {args.program_id} was not in the future discovery result")
            return 1
        detail = fetch_detail(program.program_id)
        price = fetch_price(program.program_id)
        schedule = fetch_schedule(program.program_id, date_value=(program.start_time or "")[:10], program_key=program.program_key)
        schedule_payload = {"code": 1125, "message": "system busy", "data": None} if schedule.temporary_error else {"code": 200, "data": schedule.sessions}
        events = build_events(detail, price, schedule_payload)
        event = events[0]
        lines = [
            "SSO_LIVE_SMOKE",
            f"programId={program.program_id}",
            f"event_name={event.event_name}",
            f"event_date={event.event_date}",
            f"start_time={event.start_time}",
            f"venue={event.venue}",
            f"venue_hall={event.venue_hall}",
            f"performers={event.performers}",
            f"conductor={event.conductor}",
            f"soloists={event.soloists}",
            f"program={event.program}",
            f"ticket_price={event.ticket_price}",
            f"ticket_status={event.ticket_status}",
            f"event_status={event.event_status}",
            f"data_status={event.data_status}",
            f"schedule_success={not schedule.temporary_error}",
        ]
        sys.stdout.buffer.write(("\n".join(lines) + "\n").encode("utf-8", errors="replace"))
        return 0
    except SSOError as exc:
        sys.stdout.buffer.write(f"SSO_LIVE_SMOKE_ERROR: {exc}\n".encode("utf-8", errors="replace"))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
