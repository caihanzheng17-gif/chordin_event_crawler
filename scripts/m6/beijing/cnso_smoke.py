"""Live programme-Discovery smoke for 中国交响乐团 (CNSO) (Beijing V1).

Calls only the public, server-rendered news pages (verified live 2026-09-18):
    /zgjxyt/ychd/xwdt.shtml  (演出活动 list) and each article page.
Read-only GET, no login/cookies. Not part of the default pytest run.

CNSO is a programme-Discovery layer (no clock time / price / status), so every
recovered Event lands NEEDS_CHECK — that is the expected, honest outcome. This
smoke shows the recovered venue / date / conductor / soloists / program.

Usage (from the repo root, parent of chordin_event_crawler/):
    python scripts/m6/beijing/cnso_smoke.py [--today 2026-09-18] [--max-articles 8]
"""
import argparse
import os
import sys
import json
import re
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from chordins_core.sources.cnso import (  # noqa: E402
    CNSOError,
    articles_to_events,
    discover_article_urls,
    fetch,
    LIST_PATH,
    parse_article, extract_concert, _DATE_RE, _BEIJING_VENUE, _year_hint,
)
from chordins_core.pipeline.build_event import build_event

try:  # tolerate CJK on a GBK Windows console
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main():
    import datetime
    parser = argparse.ArgumentParser()
    parser.add_argument("--today", default=None, help="YYYY-MM-DD past-date gate")
    parser.add_argument("--max-articles", type=int, default=8,
                        help="how many article pages to fetch (default 8)")
    parser.add_argument("--report", default=None, help="write per-article JSONL diagnostics")
    args = parser.parse_args()
    today = datetime.date.fromisoformat(args.today) if args.today else None

    try:
        list_html = fetch(LIST_PATH)
    except CNSOError as exc:
        print(f"LIVE_DISCOVERY_ERROR: {exc}")
        return 1

    urls = list(discover_article_urls(list_html))
    print(f"LIVE_PROGRAMME_DISCOVERY_ONLY (CNSO, {len(urls)} article links)")
    seen = set()
    n = 0
    diagnostics = []
    for u in urls[: args.max_articles]:
        try:
            html = fetch(u)
        except CNSOError as exc:
            print(f"  {u}: FETCH_ERROR {exc}")
            diagnostics.append({"url": u, "http": "error", "error": str(exc)})
            continue
        article = parse_article(html, u)
        cand = extract_concert(article)
        cutoff = today or date.today()
        row = {"url": u, "http": "ok", "published": article.published,
               "body_extracted": bool(article.prose),
               "date_texts": _DATE_RE.findall(article.prose),
               "venue_match": next((v for v in _BEIJING_VENUE if v in article.prose), None),
               "candidate_count": int(cand is not None), "candidate_date": None,
               "filtered": False, "reason": None}
        if cand:
            ev = build_event(cand, city="北京", year_hint=_year_hint(article, cutoff))
            row["candidate_date"] = ev.event_date
            if not ev.event_date:
                row["reason"] = "date normalization failed"
            elif date.fromisoformat(ev.event_date) < cutoff:
                row.update(filtered=True, reason=f"past date before {cutoff}")
            else:
                row["reason"] = "candidate accepted"
        else:
            row["reason"] = "missing date text or known Beijing venue"
        diagnostics.append(row)
        print("DIAG " + json.dumps(row, ensure_ascii=False))
        for e in articles_to_events(html, u, today=today):
            key = e.event_id
            if key in seen:
                continue
            seen.add(key)
            n += 1
            print(f"- NEEDS_CHECK | {e.event_date} | {e.venue}/{e.venue_hall} "
                  f"| conductor={e.conductor} soloist={e.soloists} "
                  f"| program={(e.program or '')[:40]} | {e.event_name}")
    print(f"\nProgramme events recovered: {n} (all NEEDS_CHECK by design)")
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            for row in diagnostics: f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
