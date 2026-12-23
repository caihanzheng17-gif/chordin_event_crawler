#!/usr/bin/env python3
"""run_wuxisymphony — 无锡交响乐团官网 REST (chanId=37) 单源 Runtime（隔离 M4 接入）。

Chain (mirrors run_zjso / run_wxdjy)::

    customRest query?chanId=37          # 发现层：无锡逐场音乐会（仅无锡场馆）
      -> parse_query（去 HTML 曲目/城市门）
      -> build_event_for（冻结 build_event/validate/classify）
      -> PAST-DATE GATE: 丢弃 before-today 场次
      -> audit_log.start(source="wuxisymphony", ...) / append_event / finish
      -> sqlite_store.rebuild(audit_dir, out_db)

诚实证据边界：
  * ``concerttime_new`` 给出完整绝对日期+开演钟点 -> start_time 真实；缺时间条目不产 Event。
  * 城市门：只保留无锡场馆（无锡大剧院/无锡交响音乐厅/黑匣子…）；外地巡演停靠（上海/
    苏州/宜兴…）不归 city=无锡，排除。
  * music_scope 由冻结 classify 据真实曲目(Info)/艺术家(staff)/标题裁决；来源自标
    concert_type（交响乐/室内乐）不直接写入 music_scope（反射性标签非独立证据）。
  * ticket_status 一律 UNKNOWN（buyTickets 链接不构成在售态证据，不虚构）。
  * 不跨来源合并：《天方夜谭》(2027-01-16,无锡交响音乐厅) 亦出现在保利 wxdjy；本 runner
    只产 source=wuxisymphony 独立 Event（make_event_id 含 source 前缀，键分叉不合并）。

隔离：只写 ``--audit-dir`` 与 ``--out``；不触碰 current_run/正式数据/指针。默认 offline
（fixtures），``--real`` 走官网。
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import wuxisymphony  # noqa: E402


def _fixture_query_fetcher(fixtures_dir: Path):
    def _fetch() -> bytes:
        p = fixtures_dir / "query_chan37.json"
        if not p.is_file():
            return b'{"list":{"topics":[]}}'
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
        events = wuxisymphony.build_all(today=today)
    else:
        events = wuxisymphony.build_all(fetcher=_fixture_query_fetcher(fixtures_dir),
                                        today=today)
    return _apply_past_date_gate(events, today)


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "wuxisymphony"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="wuxisymphony (无锡交响乐团官网 REST) Runtime: chanId=37 -> "
                    "concrete Events -> past-date gate -> audit NDJSON -> SQLite. "
                    "Default offline (fixtures, no network); --real = live.")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call the live wuxisymphony.com customRest")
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
    print(f"=== run_wuxisymphony (无锡交响乐团, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}  (history gate: events before today dropped)")

    try:
        run_id, handle = audit_log.start(
            source=wuxisymphony.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_wuxisymphony@wuxisymphony",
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
        print("NOTE: music_scope 由冻结 classify 据真实曲目/艺术家/标题裁决; "
              "ticket_status=UNKNOWN; 城市门仅保留无锡场馆场次")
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
    for wa in result.warnings:
        print(f"  WARNING skipped {wa.ndjson_path}: {wa.reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
