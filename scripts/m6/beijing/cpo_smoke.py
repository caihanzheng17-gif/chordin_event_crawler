"""Live programme-Discovery smoke for 中国爱乐 CPO (Beijing V1.1).

Read-only GETs only (homepage -> programme pages), no login/cookies. Not part
of the default pytest run. Reports the real VERIFIED / NEEDS_CHECK distribution
and limitations rather than claiming completeness.

Usage (from the repo root, parent of chordin_event_crawler/):
    python scripts/m6/beijing/cpo_smoke.py [--today YYYY-MM-DD] [--max-pages N]
"""
import argparse
import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

try:  # tolerate CJK on a GBK Windows console
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main():
    import datetime
    from collections import Counter
    from chordins_core.sources.cpo import (
        fetch_homepage, discover_program_links, fetch_program_page,
        parse_program_page, program_to_event,
        _marker, _parse_cn_datetime, _is_past_event_date,
    )

    parser = argparse.ArgumentParser()
    parser.add_argument("--today", default=None, help="YYYY-MM-DD (default: today)")
    parser.add_argument("--max-pages", type=int, default=20, help="cap programme pages")
    parser.add_argument("--report", default=None, help="write per-page JSONL diagnostics")
    args = parser.parse_args()
    today = datetime.date.fromisoformat(args.today) if args.today else datetime.date.today()

    try:
        home = fetch_homepage()
    except Exception as exc:
        print(f"LIVE_FETCH_ERROR homepage: {exc}")
        return 1
    links = discover_program_links(home)
    print(f"discovered program links: {len(links)}")
    events = []
    diagnostics = []
    for url in links[: args.max_pages]:
        try:
            html = fetch_program_page(url)
        except Exception as exc:
            print(f"LIVE_FETCH_ERROR {url}: {exc}")
            diagnostics.append({"url": url, "http": "error", "error": str(exc)})
            continue
        parsed = parse_program_page(html, url)
        raw_time = _marker(html, "演出时间")
        ev = program_to_event(parsed, today=today)
        row = {"url": url, "http": "ok", "title": parsed.title,
               "raw_time": raw_time, "parsed_date": parsed.event_date,
               "venue": parsed.venue, "event_built": ev is not None,
               "filtered": bool(parsed.event_date and _is_past_event_date(parsed.event_date, today)),
               "reason": ("past date filtered" if parsed.event_date and _is_past_event_date(parsed.event_date, today)
                          else "event built" if ev else "missing title/venue or date parse failed")}
        diagnostics.append(row)
        print("DIAG " + json.dumps(row, ensure_ascii=False))
        if ev is not None:
            events.append(ev)

    print(f"\nevents={len(events)}")
    print("data_status:", dict(Counter(e.data_status for e in events)))
    print("event_status:", dict(Counter(e.event_status for e in events)))
    print("music_scope:", dict(Counter(e.music_scope for e in events)))
    for e in sorted(events, key=lambda x: (x.event_date or "", x.venue or "")):
        print(f"- {e.data_status} | {e.event_date} {e.start_time} | {e.venue} "
              f"| {e.music_scope} | {e.event_name[:40]}")
    undec = [e for e in events if e.data_status != "VERIFIED"]
    if undec:
        print(f"\nUNRESOLVED ({len(undec)}): — see individual rows above.")
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            for row in diagnostics: f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
