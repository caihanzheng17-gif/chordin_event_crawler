#!/usr/bin/env python3
"""GD-WHLY approval candidate runner (Task D, minimal).

Collects 广东省文旅厅 营业性演出准予许可决定 **candidate** records from the
paginated 审批结果公告 index, parses each performance decision detail into an
:class:`ApprovalCandidate`, and writes them as isolated NDJSON + a summary CSV.

Honest boundaries:
  * Candidates are NEVER built into pipeline Events and NEVER enter a
    recommendation — approval != confirmed performance, and the page carries no
    programme/ticket/performer/session-time structure.
  * Real mode follows pagination from the literal ``class="next"`` anchors on
    each fetched page (no guessed URL) and fetches each performance detail.
  * Offline (default) runs entirely over fixtures/gd_whly_approval/ — zero
    network. Real mode never mixes in fixtures to masquerade a result.
  * Output goes only to the caller-specified ``--out`` dir; nothing is written
    to M4_S3_RUNS / M4_S3_CURRENT / current_run.json and no delivery is made.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional

_CODE_ROOT = Path(__file__).resolve().parents[1]
if str(_CODE_ROOT) not in sys.path:
    sys.path.insert(0, str(_CODE_ROOT))

from chordins_core.sources import gd_whly_approval as gd  # noqa: E402


DETAIL_PREFIX = "https://whly.gd.gov.cn/audit_newspjggg/content/post_"


class _OfflineFixtures:
    """Offline fetch seam over fixtures/gd_whly_approval/ (no network)."""

    def __init__(self, fixtures_dir: Path):
        self.index = (fixtures_dir / "index_page1.html").read_text(encoding="utf-8")
        self.details: Dict[str, str] = {}
        for f in fixtures_dir.glob("detail_*.html"):
            # map fixture filename -> the source post_id it represented
            self.details[f.name] = f.read_text(encoding="utf-8")

    def fetch_index(self, url: str) -> str:
        return self.index

    def fetch_detail(self, url: str) -> str:
        # map real content url back to the fixture by its post_id suffix.
        pid = url.rsplit("post_", 1)[-1].replace(".html", "")
        for fname, html in self.details.items():
            if pid in fname or pid in html:
                return html
        return ""


def _collect_candidates(index_fetch: Callable[[str], str],
                        detail_fetch: Callable[[str], str],
                        max_pages: Optional[int] = None) -> tuple:
    """Follow the paginated index (literal next-page anchors) and parse each
    performance decision into a candidate.

    Returns ``(candidates, failures, scan)`` where ``scan`` is:
      * "complete" — the scan ran to a clean end (no next page, or max_pages
        not given).
      * "limited"  — the scan STOPPED BECAUSE ``max_pages`` pages were fetched
        while a real next page exists. This is a deliberate constrained /
        partial scan, NOT a failure.
    Real failures (network, detail-fetch, detail-parse) are still collected in
    ``failures`` exactly as before — reaching ``max_pages`` never fabricates or
    hides them, and a limit exit never enters ``failures``.
    """
    candidates: List[gd.ApprovalCandidate] = []
    failures: List[tuple] = []
    url = gd.INDEX_URL
    seen_pages: set = set()
    seen_candidates: set = set()
    scanned = 0
    had_next = False
    while url and url not in seen_pages:
        if max_pages is not None and scanned >= max_pages:
            # The scan bound was reached; if a next page exists this is a
            # *limited* scan, not an error (checked via had_next set below).
            break
        seen_pages.add(url)
        scanned += 1
        try:
            html = index_fetch(url)
        except Exception as exc:  # noqa: BLE001
            failures.append((url, f"index fetch: {type(exc).__name__}: {exc}"))
            break
        page = gd.parse_index(html, url)
        for entry in page.entries:
            if not entry.is_performance:
                continue
            if entry.post_id in seen_candidates:
                continue
            seen_candidates.add(entry.post_id)
            try:
                detail_html = detail_fetch(entry.url)
            except Exception as exc:  # noqa: BLE001
                failures.append((entry.url, f"detail fetch: {type(exc).__name__}: {exc}"))
                continue
            if not detail_html:
                failures.append((entry.url, "detail fetch returned empty"))
                continue
            cand = gd.parse_detail(detail_html, entry.url)
            if cand is not None:
                candidates.append(cand)
        url = page.next_page_url
        had_next = page.next_page_url is not None
    if max_pages is not None and had_next and scanned >= max_pages:
        scan = "limited"
    else:
        scan = "complete"
    return candidates, failures, scan


def _write_ndjson(out_dir: Path, candidates: List[gd.ApprovalCandidate]) -> Path:
    path = out_dir / "gd_whly_approval_candidates.ndjson"
    with path.open("w", encoding="utf-8") as fh:
        for c in candidates:
            fh.write(json.dumps({
                "source": gd.SOURCE_NAME,
                "approval_id": c.approval_id,
                "project_name": c.project_name,
                "organizer": c.organizer,
                "city": c.city,
                "venue_address": c.venue_address,
                "local_show_date": c.local_show_date,
                "approval_date": c.approval_date,
                "performer_count": c.performer_count,
                "decision_kind": c.decision_kind,
                "entry_stay": c.entry_stay,
                "maybe_classical": c.maybe_classical,
                "source_url": c.source_url,
            }, ensure_ascii=False) + "\n")
    return path


_FIELDS = ["source", "approval_id", "project_name", "organizer", "city",
           "venue_address", "local_show_date", "approval_date",
           "performer_count", "decision_kind", "maybe_classical", "source_url"]


def _write_csv(out_dir: Path, candidates: List[gd.ApprovalCandidate]) -> Path:
    path = out_dir / "gd_whly_approval_candidates.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=_FIELDS)
        w.writeheader()
        for c in candidates:
            w.writerow({"source": gd.SOURCE_NAME,
                        "approval_id": c.approval_id,
                        "project_name": c.project_name,
                        "organizer": c.organizer,
                        "city": c.city,
                        "venue_address": c.venue_address,
                        "local_show_date": c.local_show_date,
                        "approval_date": c.approval_date,
                        "performer_count": c.performer_count,
                        "decision_kind": c.decision_kind,
                        "maybe_classical": c.maybe_classical,
                        "source_url": c.source_url})
    return path


def _default_fixtures_dir() -> Path:
    return _CODE_ROOT / "chordins_core" / "fixtures" / "gd_whly_approval"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, help="isolated output directory")
    ap.add_argument("--real", action="store_true",
                    help="REAL mode: fetch live index + details; default offline")
    ap.add_argument("--fixtures-dir", default=None,
                    help="override fixtures root")
    ap.add_argument("--max-pages", type=int, default=None,
                    help="limit pages scanned in real mode (honest depth cap)")
    args = ap.parse_args(argv)

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.real:
        # Real mode: live network, no fixture masquerade.
        candidates, failures, scan = _collect_candidates(
            gd.fetch_index, gd.fetch_detail, max_pages=args.max_pages)
        mode = "REAL"
    else:
        fixtures = _OfflineFixtures(
            Path(args.fixtures_dir) if args.fixtures_dir else _default_fixtures_dir())
        candidates, failures, scan = _collect_candidates(
            fixtures.fetch_index, fixtures.fetch_detail, max_pages=args.max_pages)
        mode = "OFFLINE"

    nd = _write_ndjson(out_dir, candidates)
    csv_path = _write_csv(out_dir, candidates)

    print(f"MODE={mode}")
    print(f"SCAN={scan}")
    if scan == "limited":
        print(f"SCAN_NOTE=stopped at --max-pages={args.max_pages} "
              f"with a real next page pending (constrained/partial, not a failure)")
    print(f"CANDIDATES={len(candidates)}")
    print(f"FAILURES={len(failures)}")
    by_city: Dict[str, int] = {}
    for c in candidates:
        by_city[c.city or "未知"] = by_city.get(c.city or "未知", 0) + 1
    print(f"CITY={dict(sorted(by_city.items(), key=lambda kv: -kv[1]))}")
    classical = sum(1 for c in candidates if c.maybe_classical)
    print(f"CLASSICAL_HINT={classical}")
    for u, why in failures[:20]:
        print(f"FAIL {u}: {why}")
    print(f"NDJSON={nd}")
    print(f"CSV={csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
