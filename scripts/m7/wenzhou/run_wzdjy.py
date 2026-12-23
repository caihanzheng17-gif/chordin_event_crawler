#!/usr/bin/env python3
"""run_wzdjy — 温州大剧院 (wzdjy.polyt.cn, 保利 platform-backend) 单源 Runtime（隔离 M4 接入）。

Chain (mirrors run_cqdjy / run_whqt / run_wxdjy)::

    floor-bill-board (City-Code:330300, 温州大剧院场馆过滤)  # 发现层
      -> per-product GET /good/shows/{pid}              # 详情层：逐场 showTime(日期+开演时间)/场馆
      -> build_event_for（冻结 build_event/validate/classify）
      -> PAST-DATE GATE: 丢弃 before-today 场次
      -> audit_log.start(source="wzdjy", ...) / append_event / finish
      -> sqlite_store.rebuild(audit_dir, out_db)

诚实证据边界（与 cqdjy/wxdjy/whqt 一致）：
  * 榜单含杭州/宁波等邻市项目：本 Runtime 严格按 cityName==温州 且 placeCname 含"温州大剧院"
    过滤，只收温州大剧院场馆（排除吴家老宅庭院剧场等温州本地非温州大剧院运营场馆）。
  * 只有 showTime 同时给出日期 + 墙钟开演时间的产品场次才产 Event。
  * ticket_status 一律 UNKNOWN（保利 stopSale/showStatusName 含歧义，不虚构在售态）。
  * music_scope 由冻结 classify 裁决（Adapter 绝不自行标 CLASSICAL）。
  * 不跨来源合并（make_event_id 含 source 前缀，source=wzdjy 与其他来源天然分键）。

隔离：只写 ``--audit-dir``（专空目录）与 ``--out``（隔离 SQLite）；不触碰
``M4_S3_CURRENT/current_run`` / 正式数据 / 指针。默认 offline（fixtures），``--real`` 走官网。
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import List

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import wzdjy  # noqa: E402


def _fixture_billboard_fetcher(fixtures_dir: Path):
    def _fetch() -> bytes:
        p = fixtures_dir / "floor_billboard.json"
        if not p.is_file():
            return b'{"code":"200","data":{"billboardDtos":[]}}'
        return p.read_bytes()
    return _fetch


def _fixture_shows_fetcher(fixtures_dir: Path):
    def _fetch(product_id: str) -> bytes:
        p = fixtures_dir / f"shows_{product_id}.json"
        if not p.is_file():
            return b'{"code":"200","data":{"showInfoDetailList":[]}}'
        return p.read_bytes()
    return _fetch


def _apply_past_date_gate(events: List, today: date) -> List:
    gate = today.isoformat()
    kept: List = []
    for e in events:
        if not e.event_date:
            continue
        if e.event_date < gate:
            continue
        kept.append(e)
    return kept


def _collect_events(fixtures_dir: Path, today: date, real: bool) -> List:
    if real:
        events = wzdjy.build_all(today=today)
    else:
        events = wzdjy.build_all(
            billboard_fetcher=_fixture_billboard_fetcher(fixtures_dir),
            shows_fetcher=_fixture_shows_fetcher(fixtures_dir),
            today=today)
    return _apply_past_date_gate(events, today)


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "wzdjy"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="wzdjy (温州大剧院) Runtime: billboard -> shows detail -> Events -> "
                    "past-date gate -> audit NDJSON -> SQLite. "
                    "Default offline (fixtures, no network); --real = live.")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call the live wzdjy.polyt.cn platform-backend")
    parser.add_argument("--fixtures-dir", default=None)
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD (history gate boundary: keep today + future)")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    audit_dir = Path(args.audit_dir)
    out_db = args.out
    fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir \
        else _default_fixtures_dir()
    today = _parse_today(args.today)

    mode = "REAL" if args.real else "OFFLINE"
    print(f"=== run_wzdjy (温州大剧院, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}  (history gate: events before today dropped)")

    try:
        run_id, handle = audit_log.start(
            source=wzdjy.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_wzdjy@wzdjy",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    events = None
    try:
        events = _collect_events(fixtures_dir, today, real=args.real)
        events_written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            events_written += 1
        outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {events_written}")
        print("NOTE: ticket_status=UNKNOWN (Poly stopSale 歧义不虚构); "
              "music_scope 由冻结 classify 裁决; Adapter 不自行标 CLASSICAL")
    except Exception as exc:
        terminated = None
        if events is None:
            try:
                handle.finish("full_failure", 0, 1, audit_log.now_local_iso())
                terminated = "state_a_full_failure"
            except Exception:
                try:
                    handle.abort_close()
                    terminated = "state_a_abort"
                except Exception:
                    terminated = "state_a_abort_failed"
        else:
            try:
                handle.abort_close()
                terminated = "state_b_abort"
            except Exception:
                terminated = "state_b_abort_failed"
        print(f"RUN_ERROR      : {exc}", file=sys.stderr)
        print(f"TERMINATION    : {terminated}", file=sys.stderr)
        return 3

    try:
        result = sqlite_store.rebuild(audit_dir, out_db)
    except Exception as exc:
        print(f"REBUILD_ERROR  : {exc}", file=sys.stderr)
        return 2

    print("REBUILD_STATUS=OK")
    print(f"  runs_rebuilt     = {result.runs_rebuilt}")
    print(f"  files_skipped    = {result.files_skipped}")
    print(f"  observations     = {result.observations}")
    print(f"  events_projected = {result.events_projected}")
    for w in result.warnings:
        print(f"  WARNING skipped {w.ndjson_path}: {w.reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
