#!/usr/bin/env python3
"""CQ-WHLY approval candidate runner (M7 收尾批次 Work Line B, DISCOVERY_ONLY).

Collects 重庆市文旅委「文化/行政许可结果」**演出行政许可候选** records from the
weekly-updated, paginated 行政许可 index, parses each **（演出）批次** detail's
table into :class:`ApprovalCandidate`, and writes them as isolated NDJSON + a
summary CSV.

Honest boundaries (mirror gd_whly_approval + 阶段2-4 重庆审批调查结论):
  * Candidates are NEVER built into pipeline Events and NEVER enter a
    recommendation — approval ≠ confirmed performance, and the page carries
    **no wall-clock start time**（全文扫描 0 命中）and no
    programme/ticket/performer/session-time structure.
  * The only 演出时间 on the page is a **date 区间 / 单日** (e.g.
    ``2026/12/19 至 2026/12/20``). We record it as-is (**date-range semantics**);
    we NEVER fabricate a single show date and NEVER fabricate a start_time.
  * Real mode follows the ``index_N.html`` pagination derived ONLY from the
    page's own ``createPage(_nPageCount, _nCurrIndex, "index", "html")``数据
    (页码 URL 由真实总页数构造，不瞎猜) and fetches each **（演出）** batch detail.
  * Offline (default) runs entirely over fixtures/cq_whly_approval/ — zero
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

_CODE_ROOT = Path(__file__).resolve().parents[3]
if str(_CODE_ROOT) not in sys.path:
    sys.path.insert(0, str(_CODE_ROOT))

from chordins_core.sources import cq_whly_approval as cq  # noqa: E402


class _OfflineFixtures:
    """Offline fetch seam over fixtures/cq_whly_approval/ (no network)."""

    def __init__(self, fixtures_dir: Path):
        self.index_pages: Dict[str, str] = {}
        for f in fixtures_dir.glob("index*.html"):
            self.index_pages[f.name] = f.read_text(encoding="utf-8")
        self.batches: Dict[str, str] = {}
        for f in fixtures_dir.glob("post_*.html"):
            self.batches[f.name] = f.read_text(encoding="utf-8")

    def fetch_index(self, url: str) -> str:
        # map a real index URL back to a fixture: page 1 = index.html,
        # index_N.html = index_N.html
        name = url.rsplit("/", 1)[-1]
        if name in self.index_pages:
            return self.index_pages[name]
        if name == "index.html" and "index.html" in self.index_pages:
            return self.index_pages["index.html"]
        # unknown page -> empty (offline has limited pages)
        return self.index_pages.get("index.html", "")

    def fetch_batch(self, url: str) -> str:
        # map real batch content url back to a fixture by its post id suffix.
        pid = url.split("/")[-1].replace(".html", "")
        for fname, html in self.batches.items():
            if pid in fname or pid in html:
                return html
        return ""


def _collect_candidates(index_fetch: Callable[[str], str],
                        batch_fetch: Callable[[str], str],
                        max_pages: Optional[int] = None) -> tuple:
    """Follow the paginated index (derived next-page) and parse each（演出）批次.

    Returns ``(candidates, failures, scan)``; ``scan`` in {"complete","limited"}.
    """
    candidates: List[cq.ApprovalCandidate] = []
    failures: List[tuple] = []
    url = cq.INDEX_URL
    seen_pages: set = set()
    seen_batches: set = set()
    scanned = 0
    had_next = False
    while url and url not in seen_pages:
        if max_pages is not None and scanned >= max_pages:
            break
        seen_pages.add(url)
        scanned += 1
        try:
            html = index_fetch(url)
        except Exception as exc:  # noqa: BLE001
            failures.append((url, f"index fetch: {type(exc).__name__}: {exc}"))
            break
        page = cq.parse_index(html, url)
        for entry in page.entries:
            if not entry.is_performance_batch:
                continue
            if entry.post_id in seen_batches:
                continue
            seen_batches.add(entry.post_id)
            try:
                batch_html = batch_fetch(entry.url)
            except Exception as exc:  # noqa: BLE001
                failures.append((entry.url, f"batch fetch: {type(exc).__name__}: {exc}"))
                continue
            if not batch_html:
                failures.append((entry.url, "batch fetch returned empty"))
                continue
            for cand in cq.parse_batch(batch_html, entry.url):
                candidates.append(cand)
        next_url = page.next_page_url(url)
        had_next = next_url is not None
        url = next_url
    if max_pages is not None and had_next and scanned >= max_pages:
        scan = "limited"
    else:
        scan = "complete"
    return candidates, failures, scan


def _write_ndjson(out_dir: Path, candidates: List[cq.ApprovalCandidate]) -> Path:
    path = out_dir / "cq_whly_approval_candidates.ndjson"
    with path.open("w", encoding="utf-8") as fh:
        for c in candidates:
            fh.write(json.dumps({
                "source": cq.SOURCE_NAME,
                "approval_id": c.approval_id,
                "project_name": c.project_name,
                "organizer": c.organizer,
                "venue_address": c.venue_address,
                "show_date_range": c.show_date_range,
                "approval_date": c.approval_date,
                "authority": c.authority,
                "row_seq": c.row_seq,
                "maybe_classical": c.maybe_classical,
                "source_url": c.source_url,
            }, ensure_ascii=False) + "\n")
    return path


_FIELDS = ["source", "approval_id", "project_name", "organizer", "venue_address",
           "show_date_range", "approval_date", "authority", "maybe_classical",
           "source_url"]


def _write_csv(out_dir: Path, candidates: List[cq.ApprovalCandidate]) -> Path:
    path = out_dir / "cq_whly_approval_candidates.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=_FIELDS)
        w.writeheader()
        for c in candidates:
            w.writerow({"source": cq.SOURCE_NAME,
                        "approval_id": c.approval_id,
                        "project_name": c.project_name,
                        "organizer": c.organizer,
                        "venue_address": c.venue_address,
                        "show_date_range": c.show_date_range,
                        "approval_date": c.approval_date,
                        "authority": c.authority,
                        "maybe_classical": c.maybe_classical,
                        "source_url": c.source_url})
    return path


def _default_fixtures_dir() -> Path:
    return _CODE_ROOT / "chordins_core" / "fixtures" / "cq_whly_approval"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, help="isolated output directory")
    ap.add_argument("--real", action="store_true",
                    help="REAL mode: fetch live index + batches; default offline")
    ap.add_argument("--fixtures-dir", default=None, help="override fixtures root")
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
        candidates, failures, scan = _collect_candidates(
            cq.fetch_index, cq.fetch_batch, max_pages=args.max_pages)
        mode = "REAL"
    else:
        fixtures = _OfflineFixtures(
            Path(args.fixtures_dir) if args.fixtures_dir else _default_fixtures_dir())
        candidates, failures, scan = _collect_candidates(
            fixtures.fetch_index, fixtures.fetch_batch, max_pages=args.max_pages)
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
    classical = sum(1 for c in candidates if c.maybe_classical)
    print(f"CLASSICAL_HINT={classical}")
    # 亮点：独立于 cqdjy 的窗内古典候选（国泰艺术中心等）
    for c in candidates:
        if c.maybe_classical and c.venue_address and "国泰" in c.venue_address:
            print(f"  GTSY {c.project_name} @ {c.venue_address} {c.show_date_range}")
    for u, why in failures[:20]:
        print(f"FAIL {u}: {why}")
    print(f"NDJSON={nd}")
    print(f"CSV={csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
