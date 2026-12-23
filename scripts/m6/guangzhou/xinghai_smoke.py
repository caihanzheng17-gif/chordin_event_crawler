"""Live Xinghai Concert Hall (星海音乐厅) acceptance smoke.

Read-only against the public thvendor API. Not part of pytest. Run:

    python scripts/xinghai_smoke.py [--programs 21945 22012 21886] [--audit-dir DIR]

Reports discovery coverage, per-program drill-down, classification mix,
venue/hall distribution, ticket/price coverage, F-ID stability, and a list of
anomalies. It never writes data to the repo.

V1.6-B3: pass ``--audit-dir DIR`` to persist an append-only Event snapshot (one
NDJSON run via pipeline/audit_log) of this run's generated Events, so the same
real cross-source performance (e.g. Xinghai <-> Wu Promotion Guangzhou Khatia
2026-11-12) is observable from both sources. The run header is written BEFORE
any network request; no ``source_key`` is supplied (Xinghai's session key is not
reachable on the smoke call path). Without ``--audit-dir`` nothing is written.
"""
import argparse
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from chordins_core.models.event import DataStatus, MusicScope, TicketStatus  # noqa: E402
from chordins_core.sources.xinghai import (  # noqa: E402
    CANONICAL_VENUE,
    SOURCE_NAME,
    crawl_program,
    discover,
    fetch_discovery,
    fetch_schedule_dates,
    fetch_sessions,
)
from chordins_core.pipeline import audit_log  # noqa: E402


def _can_encode(ch: str, encoding: str) -> bool:
    """True if ``ch`` can be encoded in ``encoding`` without error."""
    try:
        ch.encode(encoding)
        return True
    except (UnicodeEncodeError, LookupError):
        return False


def _safe_print(*parts, file=None, end="\n"):
    """Print diagnostic output without letting an un-encodable character crash.

    Console output is display-only: when the target stream's encoding cannot
    represent a character (e.g. ``U+00A5`` ``¥`` on a GBK Windows console), the
    character is replaced rather than raising. This isolates *display output*
    failures from *data/audit* failures — the audit run MUST still finalise its
    ``run_meta`` after a successful crawl + record even if a later sample print
    cannot be encoded. ``file=None`` means ``sys.stdout``. A stream without an
    ``encoding`` attribute (e.g. ``io.StringIO`` under tests) is printed as-is;
    UTF-8/ASCII locales are unaffected (identical ``sep=' '`` / ``end`` behaviour
    to ``print``)."""
    stream = file if file is not None else sys.stdout
    text = " ".join(str(p) for p in parts)
    encoding = getattr(stream, "encoding", None)
    if encoding and not all(_can_encode(ch, encoding) for ch in text):
        text = "".join(ch if _can_encode(ch, encoding) else "?" for ch in text)
    print(text, file=stream, end=end)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--programs", type=str, nargs="*",
                    default=["21945", "22012", "21886"], help="program ids to drill into")
    ap.add_argument("--audit-dir", default=None,
                    help="explicit local directory for this run's append-only "
                         "Event snapshots (V1.6-B3; omitted -> no audit written)")
    args = ap.parse_args(argv)

    _safe_print("=== XINGHAI SMOKE ===")

    # V1.6-B3: the audit run header MUST be written before any network request.
    audit = None
    audit_errors = 0
    if args.audit_dir:
        try:
            _, audit = audit_log.start(
                source=SOURCE_NAME,
                started_at=audit_log.now_local_iso(),
                app_version="xinghai_smoke@v1.6-b3",
                directory=args.audit_dir,
            )
        except Exception as exc:
            _safe_print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
            return 1

    # --- Discovery -----------------------------------------------------------
    try:
        discovery_payload = fetch_discovery()
    except Exception as exc:
        _safe_print("DISCOVERY_FETCH_ERROR:", exc)
        _safe_print("DISCOVERY_COVERAGE = UNKNOWN")
        if audit is not None:
            try:
                audit.finish("full_failure", 0, 0, audit_log.now_local_iso())
            except Exception as audit_exc:
                _safe_print(f"AUDIT_ERROR=finish_failed  {audit_exc}", file=sys.stderr)
                audit_errors += 1
        return 1

    from datetime import date
    programs = discover(discovery_payload)
    today = date.today()
    _safe_print("Source:", SOURCE_NAME, "| venue:", CANONICAL_VENUE)

    _safe_print("\nDiscovery:")
    _safe_print("  programs =", len(programs))
    _safe_print("  details  =", len(args.programs))
    _safe_print("  sessions =", end=" ")
    session_total = 0
    for pid in args.programs:
        try:
            dates = fetch_schedule_dates(pid)
            n = sum(len(fetch_sessions(pid, d)) for d in dates.dates)
        except Exception:
            n = 0
        session_total += n
    _safe_print(session_total)

    # Discovery coverage: VERIFIED — getHotProgramList returns a single flat
    # list that ignores every paging/filter param probed (status/page/pageSize/
    # rows/offset/limit all return the same 60 rows). It is therefore a capped,
    # curated hot-list, NOT the venue's complete calendar -> PARTIAL coverage.
    _safe_print(f"  DISCOVERY_COVERAGE = PARTIAL"
                f"  (single flat list; raw rows={len(discovery_payload.get('data') or [])}; "
                f"every paging/filter param returns the same row-set — capped hot-list, "
                f"not the full venue calendar)")

    _safe_print("\nCoverage:")
    _safe_print("  upcoming =", sum(1 for p in programs
                                    if (p.start_time or "")[:10] >= str(today)))
    _safe_print("  past     =", sum(1 for p in programs
                                    if (p.start_time or "")[:10] < str(today)))
    _safe_print("  Guangzhou=", sum(1 for p in programs if p.city == "广州"))

    # --- Drill-down ----------------------------------------------------------
    from chordins_core.sources.xinghai import DiscoveredProgram
    by_id = {p.program_id: p for p in programs}
    events = []
    exceptions = 0
    _safe_print("\nDrill-down (Program -> Session -> Event):")
    for pid in args.programs:
        prog = by_id.get(pid) or DiscoveredProgram(program_id=pid, title=pid)
        try:
            evs = crawl_program(prog)
            events.extend(evs)
            # V1.6-B3: append each Event generated this run as its own observation
            # row. No source_key: Xinghai's session key is not reachable on this
            # smoke's call path, and must not be inferred from Event fields.
            if audit is not None:
                for event in evs:
                    try:
                        audit.append_event(event, audit_log.now_local_iso())
                    except Exception as audit_exc:
                        audit_errors += 1
                        _safe_print(f"AUDIT_ERROR=event_write_failed  {audit_exc}",
                                    file=sys.stderr)
        except Exception as exc:
            exceptions += 1
            _safe_print(f"  {pid} ERROR: {exc}")

    _safe_print("\nClassification:")
    scope_counter = Counter(e.music_scope for e in events)
    _safe_print("  classical      =", scope_counter.get(MusicScope.CLASSICAL, 0))
    _safe_print("  non_classical  =", scope_counter.get(MusicScope.NON_CLASSICAL, 0))
    _safe_print("  mixed          =", scope_counter.get(MusicScope.MIXED, 0))
    _safe_print("  unknown/None   =", scope_counter.get(None, 0))

    _safe_print("\nVenue:")
    venue_counter = Counter(e.venue for e in events)
    for venue, count in venue_counter.items():
        _safe_print(f"  {venue} = {count}")

    _safe_print("\nHall:")
    hall_counter = Counter((e.venue_hall or "(none)") for e in events)
    for hall, count in hall_counter.most_common():
        _safe_print(f"  {hall} = {count}")

    _safe_print("\nTicket:")
    priced = [e for e in events if e.ticket_price]
    _safe_print("  price coverage =", f"{len(priced)}/{len(events)}")
    status_counter = Counter(e.ticket_status for e in events)
    _safe_print("  status coverage =", dict(status_counter))
    _safe_print("  STATUS_MAPPING = CONSERVATIVE (only verified signals mapped)")

    _safe_print("\nIdentity:")
    ids = [e.event_id for e in events]
    _safe_print("  F-ID unique =", len({i for i in ids if i}))
    _safe_print("  F-ID blank  =", sum(1 for i in ids if not i))

    _safe_print("\nAnomalies:")
    anomalies = 0
    for e in events:
        if e.venue != CANONICAL_VENUE:
            _safe_print(f"  venue anomaly: {e.venue!r} for {e.event_name[:30]!r}")
            anomalies += 1
        if e.data_status != DataStatus.VERIFIED:
            _safe_print(f"  not-verified: {e.event_name[:30]!r} status={e.data_status}")
            anomalies += 1
    if anomalies == 0:
        _safe_print("  none")

    _safe_print("\nSample Events:")
    for e in sorted(events, key=lambda x: (x.event_date or "", x.start_time or ""))[:8]:
        _safe_print(f"  {e.event_date} {e.start_time} | {e.venue} {e.venue_hall} | "
                    f"{e.ticket_status} | {e.music_scope or '-':12} | {e.ticket_price or '-':9} | "
                    f"{e.event_name[:40]}")

    _safe_print("\nEXCEPTION_COUNT =", exceptions)
    _safe_print("DONE")
    if audit is not None:
        outcome = ("partial_failure" if exceptions else
                   ("ok_with_output" if events else "ok_zero"))
        try:
            audit.finish(outcome, len(events), exceptions, audit_log.now_local_iso())
        except Exception as audit_exc:
            audit_errors += 1
            _safe_print(f"AUDIT_ERROR=finish_failed  {audit_exc}", file=sys.stderr)
        if audit_errors:
            _safe_print(f"AUDIT_STATUS=FAILED  AUDIT_ERRORS={audit_errors}", file=sys.stderr)
            return 1
        _safe_print(f"AUDIT_STATUS=OK  RUN_ID={audit.run_id}  EVENTS_RECORDED={audit.events_recorded}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
