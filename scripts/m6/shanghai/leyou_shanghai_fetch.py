"""乐游上海 / Meet in Shanghai — batch fetch of the confirmed Discovery API.

Contract (confirmed by recon + verified live this run):
    GET https://api1.meet-in-shanghai.net/api/place/public/page
        ?searchKey=音乐会   (confirmed search; subject is 音乐会)
        &siteCode=cn
        &siteId=4
        &size=50            (honored; 312 records -> 7 pages at size 50)
        &current={n}        (MyBatis-Plus pagination)

This is a LOW-COST batch labor script. It only:
  - issues the confirmed, public, read-only requests (no auth/captcha/WAF bypass),
  - writes each page's response verbatim (raw UTF-8 JSON, original fields) to
    fixtures/leyou_shanghai/page_N.json,
  - writes a manifest (source / retrieved_at / endpoint per page).

It never modifies production pipeline/adapters/schema. Raw responses are kept
verbatim so downstream statistics / fixture decisions are reproducible.

Run (from the repo root, i.e. parent of chordin_event_crawler/):
    python scripts/leyou_shanghai_fetch.py
"""
import argparse
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE_URL = "https://api1.meet-in-shanghai.net/api/place/public/page"
FIXTURE_DIR = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "leyou_shanghai"
)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"


def fetch_page(search_key: str, site_code: str, site_id: str, current: int,
               size: int) -> dict:
    query = {
        "searchKey": search_key,
        "siteCode": site_code,
        "siteId": site_id,
        "size": size,
        "current": current,
    }
    url = BASE_URL + "?" + urllib.parse.urlencode(query)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--searchKey", default="音乐会")
    ap.add_argument("--siteCode", default="cn")
    ap.add_argument("--siteId", default="4")
    ap.add_argument("--size", type=int, default=50)
    ap.add_argument("--pages", type=int, default=None, help="fetch this many pages; default = all (read total from page 1)")
    ap.add_argument("--delay", type=float, default=0.6)
    ap.add_argument("--outdir", default=FIXTURE_DIR)
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    retrieved_at = datetime.now(timezone.utc).isoformat()

    # Page 1 to learn total/pages, then decide the page count.
    first = fetch_page(args.searchKey, args.siteCode, args.siteId, 1, args.size)
    data = first.get("data") or {}
    total = data.get("total")
    total_pages = data.get("pages")
    size = data.get("size") or args.size
    if args.pages:
        to_fetch = min(args.pages, int(total_pages or args.pages))
    else:
        to_fetch = int(total_pages or 1)

    manifest = []
    pages_to_save = [1] + list(range(2, to_fetch + 1))
    for current in pages_to_save:
        if current != 1:
            payload = fetch_page(args.searchKey, args.siteCode, args.siteId, current, args.size)
            time.sleep(max(0.0, args.delay))
        else:
            payload = first
        page_file = os.path.join(args.outdir, f"page_{current}.json")
        with open(page_file, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        recs = (payload.get("data") or {}).get("records") or []
        manifest.append({
            "page": current,
            "file": os.path.basename(page_file),
            "records": len(recs),
        })
        print(f"page {current}: {len(recs)} records -> {page_file}")

    manifest_path = os.path.join(args.outdir, "MANIFEST.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump({
            "source": "乐游上海 / Meet in Shanghai (official Shanghai culture bureau aggregator)",
            "retrieved_at": retrieved_at,
            "endpoint": BASE_URL,
            "query": {
                "searchKey": args.searchKey,
                "siteCode": args.siteCode,
                "siteId": args.siteId,
                "size": size,
            },
            "total_records_announced": total,
            "total_pages_announced": total_pages,
            "pages_saved": pages_to_save,
            "fixture_kind": "REAL_FIXTURE",
            "pages": manifest,
        }, f, ensure_ascii=False, indent=2)

    print(f"MANIFEST: total={total} pages={total_pages} saved={len(pages_to_save)} -> {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
