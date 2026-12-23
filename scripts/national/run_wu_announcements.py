#!/usr/bin/env python3
"""Wu Promotion — official announcement scanner for project-lead lifecycle.

Reads the official /en/news index and the article body for each candidate whose
index title carries a cancel / postpone signal, classifies them via
``wu_project_announcement.classify_announcement``, then applies the resulting
lifecycle action through the existing ``wu_project_lead.ProjectTrackerStore``
legal API (whole-tour cancel -> ``mark_closed``; single-city/event cancel ->
per-city ``regress_city``; postpone -> ``record_postponement``).

Guardrails (mirror the task + module contract):
  * NEVER uses a "取消" keyword hit to auto-CLOSED. Only a FULL_TOUR_CANCEL that
    additionally matches ONE project via English token-identity is mark_closed.
  * A NORMAL_NEWS / AMBIGUOUS card never mutates lifecycle (AMBIGUOUS -> human
    review, reported but not auto-applied).
  * Idempotent: re-running the same announcement is a no-op on already-CLOSED
    projects (mark_closed is idempotent) and does not duplicate POSTPONE records.
  * Writes ONLY to the project-lead DB given by --out (never the core SQLite /
    Events / M4 / current_run).
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Optional, List

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.sources import wu_promotion as W  # noqa: E402
from chordins_core.sources import wu_project_announcement as A  # noqa: E402
from chordins_core.sources import wu_project_lead as P  # noqa: E402

# Land the freshly fetched fixture only for the offline seam below.
_OFFLINE_FIXTURES = Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "wu_promotion"


class _OfflineNewsSeam:
    """OFFLINE: news index + article bodies come from frozen fixtures."""

    def __init__(self, news_ids):
        self._news_ids = news_ids

    def fetch_news_index(self) -> str:
        return (_OFFLINE_FIXTURES / "news_index.html").read_text(encoding="utf-8")

    def fetch_news(self, news_id: int) -> str:
        p = _OFFLINE_FIXTURES / f"news_{int(news_id)}.html"
        # news_1445 was added as a frozen fixture (real captured cancellation).
        if not p.is_file():
            raise FileNotFoundError(p)
        return p.read_text(encoding="utf-8")


def _prefilter_candidates(index: List, seam) -> List[tuple]:
    """Return [(news_id, title, html)] for index entries whose title carries a
    cancel/postpone signal. NORMAL news titles are skipped before fetching the
    body, keeping the scan cheap and focused on announcements only."""
    out: List = []
    for nid, title, _url in index:
        blob = (title or "") + "\n"
        if A._is_cancel_signal(blob, ""):
            try:
                out.append((nid, title, seam.fetch_news(nid)))
            except Exception as exc:
                print(f"  SKIP news {nid} (fetch failed): {exc}", file=sys.stderr)
    return out


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="Wu Promotion official announcement scan -> project-lead "
                    "lifecycle (whole-tour cancel / city cancel / postpone).")
    parser.add_argument("--out", required=True,
                        help="target project-lead SQLite path (the same DB "
                             "run_wu_project_lead.py writes)")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: fetch /en/news index + article bodies "
                             "(default offline fixtures, incl. news_1445)")
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD override for classification date "
                             "(default today)")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    today = date.fromisoformat(args.today) if args.today else date.today()
    observed_at = datetime.now().astimezone().isoformat(timespec="seconds")

    if args.real:
        seam = type("REAL", (), dict(
            fetch_news_index=lambda: W.fetch_news_index(),
            fetch_news=lambda nid: W.fetch_news(int(nid)))())
        index = W.parse_news_index(seam.fetch_news_index())
    else:
        seam = _OfflineNewsSeam([])
        index = W.parse_news_index(seam.fetch_news_index())

    candidates = _prefilter_candidates(index, seam)
    print(f"=== run_wu_announcements (index={len(index)} candidates={len(candidates)}, "
          f"mode={'REAL' if args.real else 'OFFLINE'}) ===")

    # The index title is the prefilter; classify on the fetched article body.
    classified: List[tuple] = []
    for nid, title, html in candidates:
        ann = A.classify_announcement(html, str(nid))
        classified.append((nid, title, ann))

    store = P.ProjectTrackerStore(args.out)
    results = []
    try:
        for nid, title, ann in classified:
            res = A.apply_announcement(store, ann, observed_at, today)
            results.append((nid, title, ann, res))
            print(f"  news_{nid} kind={ann.kind.value} "
                  f"cities={','.join(ann.cities) or '-'} "
                  f"review={ann.human_review} -> {res.get('action') or 'NO_CHANGE'}")
            if ann.human_review:
                print(f"    ! HUMAN_REVIEW: {ann.reason}")
    finally:
        store.close()

    summary = {
        "index_size": len(index),
        "candidates": len(candidates),
        "applied": sum(1 for _n, _t, _a, r in results if r.get("applied")),
        "human_review": sum(1 for _n, _t, a, _r in results if a.human_review),
    }
    print(f"SUMMARY: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
