#!/usr/bin/env python3
"""Isolated, read-only Guangzhou weekly permit collector.

Default mode reads checked-in fixtures only. ``--real`` explicitly enables
sequential public GET requests. Output and state are written only under the
required caller-provided ``--out`` directory. No DB, P1/P2, Event, or Registry
interfaces are imported or called.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from chordins_core.sources import m8_guangzhou_approval as gz  # noqa: E402


@dataclass(frozen=True)
class Response:
    body: bytes
    status: Optional[int]
    content_type: str
    final_url: str
    fixture_path: Optional[str] = None


class FixtureUnavailable(RuntimeError):
    """The offline fixture package does not contain this otherwise valid URL."""


class OfflineFixtures:
    """Map official URLs to committed, previously captured Guangzhou pages."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.raw = root / "raw" / "guangzhou"
        self.index = {
            "index.html": "current_index.html",
            "index_2.html": "historical_index_2.html",
        }
        self.posts = {
            "11165675": "latest_week_20261211_17.html",
            "11134280": "weekly_post_11134280.html",
        }

    def get(self, url: str) -> Response:
        name = urlparse(url).path.rsplit("/", 1)[-1]
        if name in self.index:
            filename = self.index[name]
        else:
            post_id = gz._post_id(url)
            filename = self.posts.get(post_id or "")
        if filename is None:
            raise FixtureUnavailable(f"no offline fixture for URL: {url}")
        path = self.raw / filename
        if not path.is_file():
            raise RuntimeError(f"offline fixture missing: {path}")
        return Response(path.read_bytes(), None, "text/html; fixture", url, str(path))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _atomic_json(path: Path, value: object) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    _write_json(temporary, value)
    temporary.replace(path)


def _artifact_name(index: int, kind: str, url: str) -> str:
    suffix = gz._post_id(url) or urlparse(url).path.rsplit("/", 1)[-1].replace(".html", "") or "page"
    suffix = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in suffix)
    return f"{index:03d}_{kind}_{suffix}.html"


def _read_real(url: str) -> Response:
    body, status, content_type, final_url = gz.fetch_html(url)
    return Response(body, status, content_type, final_url)


def _scan(fetch, out_root: Path, run_dir: Path, *, max_index_pages: Optional[int],
          max_weekly_posts: Optional[int], rate_seconds: float, real: bool) -> dict:
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    request_rows: list[dict] = []
    failures: list[dict] = []
    skips: list[dict] = []
    index_queue = [gz.INDEX_URL]
    index_seen: set[str] = set()
    weekly_by_id: dict[str, gz.WeeklyEntry] = {}
    index_count = 0
    previous_request = 0.0

    def retrieve(url: str, kind: str, ordinal: int) -> Optional[bytes]:
        nonlocal previous_request
        if real and previous_request:
            wait = rate_seconds - (time.monotonic() - previous_request)
            if wait > 0:
                time.sleep(wait)
        requested_at = _now()
        try:
            response = fetch(url)
            if real:
                previous_request = time.monotonic()
            body = response.body
            digest = __import__("hashlib").sha256(body).hexdigest()
            filename = _artifact_name(ordinal, kind, url)
            (raw_dir / filename).write_bytes(body)
            row = {
                "kind": kind, "requested_url": url, "final_url": response.final_url,
                "requested_at": requested_at, "http_status": response.status,
                "content_type": response.content_type, "response_bytes": len(body),
                "sha256": digest, "raw_file": f"raw/{filename}",
                "fixture_path": response.fixture_path,
            }
            request_rows.append(row)
            if response.status is not None and not 200 <= response.status < 300:
                failures.append({"url": url, "stage": kind, "error": f"HTTP {response.status}"})
                return None
            if not body:
                failures.append({"url": url, "stage": kind, "error": "empty response body"})
                return None
            return body
        except Exception as exc:  # noqa: BLE001 - manifest must record any fetch failure
            if isinstance(exc, FixtureUnavailable):
                skips.append({"url": url, "stage": kind, "reason": str(exc)})
                request_rows.append({"kind": kind, "requested_url": url, "requested_at": requested_at,
                                     "http_status": None, "content_type": None, "response_bytes": 0,
                                     "sha256": None, "raw_file": None, "fixture_path": None,
                                     "outcome": "skipped_fixture_unavailable"})
                return None
            failures.append({"url": url, "stage": kind,
                             "error": f"{type(exc).__name__}: {exc}", "requested_at": requested_at})
            request_rows.append({"kind": kind, "requested_url": url, "requested_at": requested_at,
                                 "http_status": None, "content_type": None, "response_bytes": 0,
                                 "sha256": None, "raw_file": None, "fixture_path": None,
                                 "error": f"{type(exc).__name__}: {exc}"})
            if real:
                previous_request = time.monotonic()
            return None

    while index_queue:
        url = index_queue.pop(0)
        if url in index_seen:
            continue
        if max_index_pages is not None and index_count >= max_index_pages:
            index_queue.insert(0, url)
            break
        index_seen.add(url)
        index_count += 1
        body = retrieve(url, "index", len(request_rows) + 1)
        if body is None:
            continue
        try:
            entries, pages = gz.parse_index(body.decode("utf-8", errors="replace"), url)
        except gz.ParseError as exc:
            failures.append({"url": url, "stage": "index_parse", "error": str(exc)})
            continue
        for entry in entries:
            weekly_by_id.setdefault(entry.post_id, entry)
        for page_url in pages:
            if page_url not in index_seen and page_url not in index_queue:
                index_queue.append(page_url)

    index_limited = bool(index_queue)
    weekly_items = list(weekly_by_id.values())
    weekly_limited = max_weekly_posts is not None and len(weekly_items) > max_weekly_posts
    if max_weekly_posts is not None:
        weekly_items = weekly_items[:max_weekly_posts]

    records: list[gz.PermitRecord] = []
    weekly_outcomes: list[dict] = []
    for entry in weekly_items:
        body = retrieve(entry.url, "weekly", len(request_rows) + 1)
        if body is None:
            weekly_outcomes.append({"post_id": entry.post_id, "url": entry.url, "status": "request_failed"})
            continue
        try:
            parsed = gz.parse_weekly(body.decode("utf-8", errors="replace"), entry.url)
        except gz.ParseError as exc:
            failures.append({"url": entry.url, "stage": "weekly_parse", "error": str(exc)})
            weekly_outcomes.append({"post_id": entry.post_id, "url": entry.url,
                                    "status": "parse_failed", "error": str(exc)})
            continue
        records.extend(parsed)
        weekly_outcomes.append({"post_id": entry.post_id, "url": entry.url,
                                "status": "success" if parsed else "success_zero_rows",
                                "record_count": len(parsed)})

    state_path = out_root / "record_state.json"
    observations_path = out_root / "observations.jsonl"
    try:
        state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    except (json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(f"persistent record state is unreadable; refusing overwrite: {exc}") from exc
    observations: list[dict] = []
    same_run_seen: set[tuple[str, str]] = set()
    record_rows: list[dict] = []
    for record in records:
        key = f"{record.source_slug}:{record.permit_no}"
        digest = record.content_sha256
        prior = state.get(key, {"versions": []})
        known_hashes = {version["content_sha256"] for version in prior.get("versions", [])}
        pair = (key, digest)
        if record.duplicate_permit_in_week:
            observation_status = "review_duplicate_permit_in_week"
        elif pair in same_run_seen:
            observation_status = "repeat_within_run"
        elif digest in known_hashes:
            observation_status = "duplicate_observation"
        elif known_hashes:
            observation_status = "new_content_version"
        else:
            observation_status = "first_observation"
        same_run_seen.add(pair)
        if digest not in known_hashes:
            prior.setdefault("versions", []).append({"content_sha256": digest,
                                                     "first_observed_at": _now()})
        prior["last_observed_at"] = _now()
        prior["last_weekly_post_id"] = record.weekly_post_id
        state[key] = prior
        output_record = record.as_dict()
        output_record["observation_status"] = observation_status
        record_rows.append(output_record)
        observations.append({"identity": key, "content_sha256": digest,
                             "observation_status": observation_status,
                             "weekly_post_id": record.weekly_post_id,
                             "row_number": record.row_number, "observed_at": _now()})

    (run_dir / "records.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in record_rows),
        encoding="utf-8")
    if observations:
        with observations_path.open("a", encoding="utf-8") as stream:
            for row in observations:
                stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    _atomic_json(state_path, state)

    partial = index_limited or weekly_limited or bool(failures) or bool(skips)
    if failures and not records and not any(row.get("status", "").startswith("success") for row in weekly_outcomes):
        integrity = "failed"
    elif partial:
        integrity = "partial"
    else:
        integrity = "complete"
    manifest = {
        "source_slug": gz.SOURCE_SLUG,
        "mode": "real" if real else "offline_fixture",
        "parser_version": gz.PARSER_VERSION,
        "run_started_at": request_rows[0]["requested_at"] if request_rows else _now(),
        "run_finished_at": _now(),
        "integrity": integrity,
        "limits": {"max_index_pages": max_index_pages, "max_weekly_posts": max_weekly_posts},
        "index_pages_scanned": index_count,
        "index_pages_pending": index_queue,
        "weekly_posts_discovered": len(weekly_by_id),
        "weekly_posts_selected": len(weekly_items),
        "weekly_posts_pending_due_to_cap": max(0, len(weekly_by_id) - len(weekly_items)),
        "weekly_outcomes": weekly_outcomes,
        "records_parsed": len(records),
        "failures": failures,
        "skips": skips,
        "requests": request_rows,
        "artifacts": {"records": "records.jsonl", "raw_directory": "raw/"},
    }
    _write_json(run_dir / "run_manifest.json", manifest)
    return manifest


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="explicit isolated output/state directory")
    parser.add_argument("--real", action="store_true", help="enable sequential unauthenticated public GETs")
    parser.add_argument("--fixtures-dir", type=Path, help="offline fixture root (default: checked-in validation fixture)")
    parser.add_argument("--max-index-pages", type=int, help="stop after this many index pages; report partial if more remain")
    parser.add_argument("--max-weekly-posts", type=int, help="stop after this many weekly posts; report partial if more remain")
    parser.add_argument("--rate-seconds", type=float, default=2.0, help="minimum interval between live requests (default 2s)")
    args = parser.parse_args(argv)
    if args.rate_seconds < 0:
        parser.error("--rate-seconds must be non-negative")
    for name in ("max_index_pages", "max_weekly_posts"):
        value = getattr(args, name)
        if value is not None and value < 1:
            parser.error(f"--{name.replace('_', '-')} must be >= 1")
    out_root = Path(args.out).expanduser().resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("run-%Y%m%dT%H%M%S-%fZ")
    run_dir = out_root / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    if args.real:
        fetch = _read_real
    else:
        fixture_root = args.fixtures_dir or (_ROOT / "tests/fixtures/m8_official_approval_validation")
        fetch = OfflineFixtures(fixture_root).get
    manifest = _scan(fetch, out_root, run_dir, max_index_pages=args.max_index_pages,
                     max_weekly_posts=args.max_weekly_posts, rate_seconds=args.rate_seconds,
                     real=args.real)
    print(f"MODE={manifest['mode']}")
    print(f"INTEGRITY={manifest['integrity']}")
    print(f"INDEX_PAGES={manifest['index_pages_scanned']}")
    print(f"WEEKLY_POSTS={manifest['weekly_posts_selected']}/{manifest['weekly_posts_discovered']}")
    print(f"RECORDS={manifest['records_parsed']}")
    print(f"FAILURES={len(manifest['failures'])}")
    print(f"SKIPPED={len(manifest['skips'])}")
    print(f"RUN_DIR={run_dir}")
    return 0 if manifest["integrity"] != "failed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
