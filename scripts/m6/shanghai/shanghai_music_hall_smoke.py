"""Small live Shanghai Music Hall verification. Not part of the pytest run —
it hits the real public API. Run manually:

    python scripts/shanghai_music_hall_smoke.py [--ids 689 688 ...]

Flow: fetch each project detail, then print the parsed Events. It also runs a
live id-walk (dynamic tail + consecutive-empty stop) to demonstrate discovery.
Read-only; no login/tokens/cookies.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from chordins_core.sources.shanghai_music_hall import (  # noqa: E402
    MusicHallError,
    build_events,
    fetch_detail,
    id_walk,
)


def _print_event(e):
    print(f"      name={e.event_name!r}")
    print(f"      date={e.event_date} time={e.start_time} city={e.city}")
    print(f"      venue={e.venue} hall={e.venue_hall}")
    print(f"      price={e.ticket_price} status={e.ticket_status} data_status={e.data_status}")
    print(f"      url={e.source_url}")
    print(f"      event_id={e.event_id}")
    print(f"      performers={e.performers} conductor={e.conductor} soloists={e.soloists}")
    print(f"      program_head={ (e.program or '')[:80]!r }")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ids", type=int, nargs="*", default=[689, 688], help="project ids to probe")
    ap.add_argument("--walk-start", type=int, default=680,
                    help="lower bound for the live id-walk discovery")
    args = ap.parse_args()

    total = 0
    for pid in args.ids:
        try:
            payload = fetch_detail(pid)
        except MusicHallError as exc:
            print(f"id={pid} FETCH_ERROR: {exc}")
            continue
        code = payload.get("code")
        events = build_events(payload)
        print(f"id={pid} code={code} -> {len(events)} Event(s):")
        for e in events:
            total += 1
            _print_event(e)
    print(f"\nDone. {total} Event(s) parsed from explicit ids.")

    if 689 in args.ids:
        payload = fetch_detail(689)
        ev = build_events(payload)[0]
        assert ev.event_date == "2026-10-03", f"known 2026-10-03 event mis-parsed: {ev.event_date}"
        assert ev.start_time == "19:30"
        assert ev.venue == "上海音乐厅"
        assert ev.event_id is not None and len(ev.event_id) == 16
        print("KNOWN_EVENT_2026_10_03 = OK (date/time/venue normalized)")

    # --- B3: live id-walk discovery (dynamic tail, no fixed upper bound) ----
    print(f"\n[id-walk] probing from start={args.walk_start} with consecutive-empty stop...")
    walked = id_walk(start=args.walk_start)
    print(f"[id-walk] discovered {len(walked)} future Event(s):")
    for e in sorted(walked, key=lambda x: (x.event_date or "", x.start_time or "")):
        print(f"      {e.event_date} {e.start_time} | hall={e.venue_hall} | "
              f"{e.ticket_status} | {e.event_name[:46]}")
    halls = {e.venue_hall for e in walked if e.venue_hall}
    print(f"[id-walk] distinct halls: {sorted(halls or ['-']) }")


if __name__ == "__main__":
    main()
