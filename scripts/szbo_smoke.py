#!/usr/bin/env python3
"""深圳滨海艺术中心 SZBO live smoke — real network.

Discovers the venue's classical (音乐会) calendar via the 0368/票务通
`MService.asmx/GetCalendarTicket` month interface, then for each concert
production fetches its dated sessions (`GetStrPriceInfoByTicketId`) and real
price rows (`GetPricesByPriceInfoId`, paced to respect the service's throttling),
building one Event per dated future session through the unchanged
build_event -> classify -> validate pipeline (venue 深圳滨海艺术中心 pinned at
the Adapter layer).

Prints the standard acceptance counters:

    RAW_COUNT / UPCOMING_COUNT / CITY_COUNT / VENUE_COUNT / CLASSICAL_COUNT /
    NEEDS_CHECK_COUNT / EXCEPTION_COUNT / DISCOVERY_STATUS

Run from the repo root:
    PYTHONIOENCODING=utf-8 python scripts/szbo_smoke.py
"""
import io
import sys
import time
import argparse
from datetime import date

sys.path.insert(0, ".")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="ignore")

from chordins_core.sources import szbo  # noqa: E402
from chordins_core.models.event import DataStatus, MusicScope  # noqa: E402
from chordins_core.pipeline import audit_log  # noqa: E402

_PACE = 0.6  # seconds between prices calls (service rate-limits rapid posts)


def _args(argv=None):
    parser = argparse.ArgumentParser(description="SZBO live smoke")
    parser.add_argument("--audit-dir",
                        help="explicit local directory for append-only Event snapshots")
    return parser.parse_args(argv)

def main(argv=None) -> int:
    args = _args(argv)
    today = date.today()
    print(f"=== SZBO live smoke ({today.isoformat()}) ===")

    audit = None
    if args.audit_dir:
        try:
            _, audit = audit_log.start(
                source=szbo.SOURCE_NAME,
                started_at=audit_log.now_local_iso(),
                app_version="szbo_smoke@v1.6-b2",
                directory=args.audit_dir,
            )
        except Exception as exc:
            print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
            return 1

    # 1. Discovery: the 音乐会 (classical) sub-set of the full month calendar.
    try:
        entries = szbo.discover(calendar_fetch=szbo.fetch_calendar, today=today)
        raw_count = len(entries)
    except szbo.SzboError as exc:
        print(f"EXCEPTION_COUNT=1  DISCOVERY_STATUS=ERROR  {exc}")
        if audit is not None:
            try:
                audit.finish("full_failure", 0, 0, audit_log.now_local_iso())
            except Exception as audit_exc:
                print(f"AUDIT_ERROR=finish_failed  {audit_exc}", file=sys.stderr)
        return 1
    print(f"RAW_COUNT={raw_count}  (upcoming 音乐会 productions discovered)")
    print(f"DISCOVERY_STATUS=PARTIAL  (venue's own 音乐会 category only; "
          f"歌剧/音乐剧, 舞蹈/芭蕾, 话剧/舞台剧, 演唱会 and 会员日/测试/投洽会 "
          f"rows are out of classical scope)")

    # 2. For each production, fetch sessions + prices and build one Event/session.
    #    source_key is bound from the SAME Session object that built the Event
    #    (ticket_id:session_id) — never re-derived from title/date/id/hash/URL.
    events = []
    exceptions = 0
    audit_errors = 0
    for e in entries:
        try:
            sb = szbo.fetch_sessions(e.ticket_id)
            for session in szbo.parse_sessions(sb, e.ticket_id):
                pb = szbo.fetch_prices(session.session_id)
                time.sleep(_PACE)
                session.price_text, session.ticket_status = szbo.parse_prices(pb)
                ev = szbo._build_from(e, session, today)  # one Event per session
                if ev is not None:
                    events.append(ev)
                    if audit is not None:
                        # source_key is optional: only set it when BOTH key
                        # components are present; otherwise the field is
                        # omitted entirely (never fabricated, never a fallback
                        # to event_id/hash/title/URL).
                        sk = None
                        if session.ticket_id and session.session_id:
                            sk = audit_log._encode_source_key(
                                session.ticket_id, session.session_id)
                        try:
                            audit.append_event(
                                ev,
                                audit_log.now_local_iso(),
                                source_key=sk,
                            )
                        except Exception as audit_exc:
                            audit_errors += 1
                            print(f"AUDIT_ERROR=event_write_failed  {audit_exc}",
                                  file=sys.stderr)
                time.sleep(_PACE)
        except Exception as exc:  # per-production resilience; count and continue
            exceptions += 1
            print(f"  !! {e.ticket_id} {e.name[:30]}: {exc}")
    print(f"UPCOMING_COUNT={len(events)}  EXCEPTION_COUNT={exceptions}")

    # 3. Acceptance filters.
    city_ok = [e for e in events if e.city == szbo.CITY]
    venue_ok = [e for e in events if e.venue == szbo.CANONICAL_VENUE]
    classical = [e for e in events if e.music_scope == MusicScope.CLASSICAL]
    needs_check = [e for e in events if e.data_status == DataStatus.NEEDS_CHECK]
    on_sale = [e for e in events if e.ticket_status == "ON_SALE"]
    print(f"CITY_COUNT={len(city_ok)}  (city={szbo.CITY})")
    print(f"VENUE_COUNT={len(venue_ok)}  (venue={szbo.CANONICAL_VENUE})")
    print(f"CLASSICAL_COUNT={len(classical)}")
    print(f"NEEDS_CHECK_COUNT={len(needs_check)}")
    print(f"ON_SALE_COUNT={len(on_sale)}  (real sellable price rows)")

    # 4. Sample of future events.
    print("\n--- event samples ---")
    for ev in sorted(events, key=lambda x: x.event_date or "")[:10]:
        print(f"  [{ev.event_date} {ev.start_time}] {ev.event_name[:34]:<36} | "
              f"{ev.venue}/{ev.venue_hall} | scope={ev.music_scope} | "
              f"ds={ev.data_status} | {ev.ticket_status} | {ev.ticket_price}")
    print("\nNote: music_scope None events carry NEEDS_CHECK because the frozen "
          "classifier is silent on bare 音乐会/交响乐团 titles — never forced.")

    if audit is not None:
        outcome = ("partial_failure" if exceptions else
                   ("ok_with_output" if events else "ok_zero"))
        try:
            audit.finish(outcome, len(events), exceptions, audit_log.now_local_iso())
        except Exception as audit_exc:
            audit_errors += 1
            print(f"AUDIT_ERROR=finish_failed  {audit_exc}", file=sys.stderr)
        if audit_errors:
            print(f"AUDIT_STATUS=FAILED  AUDIT_ERRORS={audit_errors}", file=sys.stderr)
            return 1
        print(f"AUDIT_STATUS=OK  RUN_ID={audit.run_id}  EVENTS_RECORDED={audit.events_recorded}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
