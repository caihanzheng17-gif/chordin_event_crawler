#!/usr/bin/env python3
"""run_cdcsyyt — 成都城市音乐厅 (cdcsyyt.com) 单源 Runtime（隔离 M4 接入）。

Chain::

    /consumer/project/items (分页发现层, organizeId=33504 + shop 头)
      -> per-project /consumer/project/item/simpleInfo   # 详情层（曲目/场馆/票态证据）
      -> build_event（冻结 build_event/validate/classify）
      -> 多日项目只锚定首场（不虚构中间场次）
      -> PAST-DATE GATE: 丢弃 before-today 场次
      -> audit_log.start(source="cdcsyyt", ...) / append_event / finish
      -> sqlite_store.rebuild(audit_dir, out_db)

诚实证据边界（与 wzdjy/cqdjy 一致）：
  * 分页接口已解析：抓到活动列表全量（43 项目 / 4 页），绝不只抓第 1 页后宣称全量。
  * 仅项目首页 + simpleInfo 详情产 Event；票态仅在有 first-party 证据（processBtnName
    立即选座/售罄/未开售 等）时设置，否则 UNKNOWN。
  * 多日项目（如卡门 12/25→01/02）只锚定首场具体开演时间，中间逐日场次在微信小程序，
    不捏造。
  * source_url 用渲染 href（cdcsyyt.com/detail/ticket?projectId=…），不用测试域的
    JSON-LD/og url。
  * music_scope 由冻结 classify 裁决（Adapter 绝不自行标 CLASSICAL）。
  * 不跨来源合并（make_event_id 含 source 前缀，source=cdcsyyt 与其他来源天然分键）。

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
from chordins_core.sources import cdcsyyt  # noqa: E402


def _fixture_list_fetcher(fixtures_dir: Path):
    import json
    def _fetch(page: int, limit: int) -> bytes:
        p = fixtures_dir / f"list_p{page}.json"
        if not p.is_file():
            return b'{"code":10000,"data":{"data":[],"pagination":{"lastPage":1}}}'
        return json.dumps(json.loads(p.read_text(encoding="utf-8")),
                          ensure_ascii=False).encode("utf-8")
    return _fetch


def _fixture_detail_fetcher(fixtures_dir: Path):
    def _fetch(project_id: str):
        p = fixtures_dir / f"detail_{project_id}.json"
        if not p.is_file():
            return None  # missing detail -> discovery-base event (honest, offline)
        return p.read_bytes()
    return _fetch


def _apply_past_date_gate(events: List, today: date) -> List:
    gate = today.isoformat()
    kept: List = []
    for e in events:
        if not e.event_date or e.event_date < gate:
            continue
        kept.append(e)
    return kept


def _collect_events(fixtures_dir: Path, today: date, real: bool) -> List:
    if real:
        events = cdcsyyt.build_all(today=today)
    else:
        events = cdcsyyt.build_all(
            list_fetcher=_fixture_list_fetcher(fixtures_dir),
            detail_fetcher=_fixture_detail_fetcher(fixtures_dir),
            today=today)
    return _apply_past_date_gate(events, today)


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="cdcsyyt (成都城市音乐厅) 单源 Runtime: 分页发现 -> 详情 -> Event -> "
                    "audit NDJSON -> SQLite. Default offline (fixtures, no network); "
                    "--real = live.")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call the live cdcsyyt APIs")
    parser.add_argument("--fixtures-dir", default=None)
    parser.add_argument("--today", default=None,
                        help="YYYY-MM-DD (client-side future-window + past gate)")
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
        else Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "cdcsyyt"
    today = date.today() if not args.today else datetime.strptime(args.today, "%Y-%m-%d").date()

    mode = "REAL" if args.real else "OFFLINE"
    print(f"=== run_cdcsyyt (M7-CDC-H, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}")

    try:
        run_id, handle = audit_log.start(
            source=cdcsyyt.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_cdcsyyt@m7",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    events = None
    try:
        events = _collect_events(fixtures_dir, today, args.real)
        events_written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            events_written += 1
        outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {events_written}")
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
    print("NOTE: 多日项目只锚定首场；ticket_status 仅在有证据时置位；music_scope 由冻结 classify 裁决。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
