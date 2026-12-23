"""Live Discovery smoke for Wu Promotion (吴氏策划).

This intentionally calls only the public, server-rendered pages we verified in
recon — the homepage "Tour Dates" slider (Discovery) and /en/news/{id} article
pages. Read-only; no login/tokens/cookies. Not part of the default pytest run.

It prints each recovered Event (per city) with the fields the adapter actually
computes: source / event_name / date / start_time / city / venue / performers /
data_status / source_url, plus an honest "missing" note when the source did not
report a venue or start_time (those stay None and validate() marks NEEDS_CHECK).
The tour windows discovered on the homepage are bound to each article via
`match_tour_window` (strips the role prefix / framing so 1436/1437 land on the
correct window), then used to anchor every stop's month.

Per-city selection:
  * default `--cities 上海` reproduces the pre-V1.5 Shanghai-only behaviour
    exactly (Shanghai stays strict: a venue-less Shanghai stop is dropped).
  * `--cities 上海,广州,深圳` (or `--gzsz`) exercises the multi-city path:
    广州/深圳 are permissive — a confirmed city+date(+time) with an unknown
    venue is kept as venue=None + NEEDS_CHECK, never silently dropped.

Past-date gate: past performances are filtered against `--today` (default: the
real date). To re-validate already-performed tours (e.g. Gerstein's Sept 2026
shows), pass `--today 2026-09-01` — the explicit date is printed and marked.

Usage (from the repo root, i.e. parent of chordin_event_crawler/):
    python scripts/wu_promotion_smoke.py [--cities 上海,广州,深圳] [--today YYYY-MM-DD] [--audit-dir DIR]

V1.6-B3: pass ``--audit-dir DIR`` to persist an append-only Event snapshot (one
NDJSON run via pipeline/audit_log) of this run's recovered Events, so the same
real cross-source performance (e.g. Wu Promotion <-> Xinghai Guangzhou Khatia
2026-11-12) is observable from both sources. The run header is written BEFORE
any network request; no ``source_key`` is supplied (Wu's URL is article-level
and not a session key). Without ``--audit-dir`` the original behaviour is
unchanged and nothing is written."""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from chordins_core.sources.wu_promotion import (  # noqa: E402
    SOURCE_NAME,
    WuPromotionError,
    _group_from_title,
    build_events_from_article,
    fetch_homepage,
    fetch_news,
    match_tour_window,
    parse_article,
    parse_homepage_windows,
)
from chordins_core.pipeline import audit_log  # noqa: E402

_CITY_LABEL = {"上海": "Shanghai", "广州": "Guangzhou", "深圳": "Shenzhen"}


def main(argv=None) -> int:
    import datetime
    parser = argparse.ArgumentParser()
    parser.add_argument("--news-ids", type=int, nargs="*", default=None,
                        help="specific /en/news ids to inspect (default: the "
                             "recon-confirmed tour articles 1424/1432/1436/1437)")
    parser.add_argument("--cities", default="上海",
                        help="comma-separated stop cities to scan, e.g. \"上海\" "
                             "(default, Shanghai-only, strict) or \"上海,广州,深圳\"; "
                             "also accepts the shortcut \"gzsz\" for 广州,深圳")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD 'today' for the past-date gate (default: the "
                             "real date). Pass --today 2026-09-01 to re-validate the "
                             "already-performed Gerstein Sept stops.")
    parser.add_argument("--audit-dir", default=None,
                        help="explicit local directory for this run's append-only "
                             "Event snapshots (V1.6-B3; omitted -> no audit written)")
    args = parser.parse_args(argv)

    if args.cities.strip().lower() == "gzsz":
        cities = ("广州", "深圳")
    else:
        cities = tuple(c.strip() for c in args.cities.split(",") if c.strip())
    if not cities:
        cities = ("上海",)
    today = datetime.date.fromisoformat(args.today) if args.today else None
    cutoff = today or datetime.date.today()

    # V1.6-B3: the audit run header MUST be written before any network request.
    audit = None
    if args.audit_dir:
        try:
            _, audit = audit_log.start(
                source=SOURCE_NAME,
                started_at=audit_log.now_local_iso(),
                app_version="wu_promotion_smoke@v1.6-b3",
                directory=args.audit_dir,
            )
        except Exception as exc:
            print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
            return 1

    try:
        home = fetch_homepage()
        windows = parse_homepage_windows(home)
    except WuPromotionError as exc:
        print(f"LIVE_DISCOVERY_ERROR: {exc}")
        if audit is not None:
            try:
                audit.finish("full_failure", 0, 0, audit_log.now_local_iso())
            except Exception as audit_exc:
                print(f"AUDIT_ERROR=finish_failed  {audit_exc}", file=sys.stderr)
        return 1

    print("LIVE_DISCOVERY_ONLY (Wu Promotion)")
    print(f"tour_windows_on_homepage={len(windows)}")
    for title, win in sorted(windows.items()):
        print(f"  window: {title!r} -> {win.year:04d}-{win.month:02d}-{win.start_day:02d}"
              f" .. {win.year:04d}-{win.month:02d}-{win.end_day:02d}")
    cities_label = "+".join(_CITY_LABEL.get(c, c) for c in cities)
    if args.today:
        print(f"today={today}  [EXPLICIT --today: past-date gate uses this date, "
              f"so already-performed stops are shown as recovered-then-filtered]")
    else:
        print(f"today={cutoff}  [real date: past stops are filtered out]")
    print(f"cities_selected={cities_label}  DISCOVERY_STATUS=PARTIAL "
          f"(Wu announces tours before venues publish; completeness per stop is "
          f"partial until the venue confirms its own event)")

    # The recon-confirmed tour articles. 1436 (Gerstein) / 1437 (Khatia) carry
    # the 广州/深圳 stops; 1424/1432 are the pre-existing Shanghai tour articles.
    ids = args.news_ids or [1424, 1432, 1436, 1437]
    print(f"\nEvents (inspecting news ids {ids}, cities {cities})")

    recovered = 0
    filtered_past = 0
    per_city: dict = {}
    exceptions = 0
    audit_errors = 0
    for news_id in ids:
        try:
            html = fetch_news(news_id)
        except WuPromotionError as exc:
            exceptions += 1
            print(f"  news/{news_id}: FETCH_ERROR {exc}")
            continue
        art = parse_article(html, news_id)
        group = _group_from_title(art.title) or ""
        win_title, window = match_tour_window(group, windows)
        if window is None:
            print(f"  news/{news_id}: no matching tour window -> skipped (undated)")
            continue
        found_window = f" (bounds to window {win_title!r})"
        # Build with an epoch-early 'today' so the adapter itself never hides a
        # stop; THIS script applies the cutoff gate below and reports exactly how
        # many recovered stops it filtered as past (real stats, not the adapter's).
        city_events = build_events_from_article(
            html, news_id, window, today=datetime.date(1, 1, 1), cities=cities
        )
        if not city_events:
            print(f"  news/{news_id}{found_window}: no stop met the city/venue/date/"
                  f"time criteria for {cities}")
        for e in city_events:
            if e.event_date and datetime.date.fromisoformat(e.event_date) < cutoff:
                filtered_past += 1
                print(f"  news/{news_id}{found_window}: PAST stop (pre-{cutoff}) "
                      f"filtered: {e.city} {e.event_date}")
                continue
            recovered += 1
            per_city[e.city] = per_city.get(e.city, 0) + 1
            missing = []
            if not e.venue:
                missing.append("venue=UNKNOWN")
            if not e.start_time:
                missing.append("start_time=UNKNOWN")
            note = f" [missing: {', '.join(missing)} -> NEEDS_CHECK]" if missing else ""
            print(
                f"- source={e.source} | {e.event_name} | date={e.event_date} "
                f"| start={e.start_time} | city={e.city} | venue={e.venue} "
                f"| performers={e.performers} | conductor={e.conductor} "
                f"| soloist={e.soloists} | data_status={e.data_status}"
                f" | source_url={e.source_url}{note}"
            )
            # V1.6-B3: append each recovered Event as its own observation row.
            # No source_key: Wu's source_url is article-level, not a session key,
            # and must not be inferred from Event fields after the fact.
            if audit is not None:
                try:
                    audit.append_event(e, audit_log.now_local_iso())
                except Exception as audit_exc:
                    audit_errors += 1
                    print(f"AUDIT_ERROR=event_write_failed  {audit_exc}", file=sys.stderr)

    print("\n--- stats ---")
    print(f"events_recovered={recovered}")
    print(f"past_stops_filtered={filtered_past}")
    print("per_city=" + (", ".join(f"{c}:{n}" for c, n in sorted(per_city.items())) or "none"))
    if audit is not None:
        outcome = ("partial_failure" if exceptions else
                   ("ok_with_output" if recovered else "ok_zero"))
        try:
            audit.finish(outcome, recovered, exceptions, audit_log.now_local_iso())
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
