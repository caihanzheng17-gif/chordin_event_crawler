#!/usr/bin/env python3
"""厦门爱乐 xmpo.org Runtime（Phase 2 厦门 —— 官方乐团演出）。

OFFLINE（默认）：从真实 fixture（``chordins_core/fixtures/xmpo/news_20261216.json``）
解析 -> Event。
REAL（--real）：抓取 NewsList.ashx 分页 -> 全部未来单日演出 -> Event。

边界（对齐 Phase 2/3/4 纪律）：
  * 仅未来单日演出产 Event（past gate + 无 start_time 公告不产）。
  * performers/program 从 Content 词性提取，供冻结 classify 判定；分类诚实不放宽。
  * ticket_status=UNKNOWN（新闻 feed 无购票状态，不推断）。
  * 反爬 403 -> SourceAccessError 如实上报（不当作空），跑出非零退出。
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.sources import xmpo            # noqa: E402
from chordins_core.pipeline import audit_log       # noqa: E402
from chordins_core.pipeline import sqlite_store    # noqa: E402


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "xmpo"


def _parse_today(value: Optional[str]) -> date:
    return date.fromisoformat(value) if value else date.today()


def _collect_offline(fix: Path, today: date):
    import json
    d = json.loads((fix / "news_20261216.json").read_text(encoding="utf-8"))
    return xmpo.build_concert_events(xmpo.parse_items(d), today)


def _args(argv=None):
    p = argparse.ArgumentParser(description="厦门爱乐 xmpo Runtime")
    p.add_argument("--audit-dir", required=True)
    p.add_argument("--out", required=True, help="target SQLite file path")
    p.add_argument("--real", action="store_true")
    p.add_argument("--fixtures-dir", default=None)
    p.add_argument("--today", default=None)
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    audit_dir = Path(args.audit_dir)
    out_db = args.out
    fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir else _default_fixtures_dir()
    today = _parse_today(args.today)

    mode = "REAL" if args.real else "OFFLINE"
    print(f"=== run_xmpo ({mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}")

    try:
        run_id, handle = audit_log.start(
            source=xmpo.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_xmpo@phase2",
            directory=audit_dir,
        )
    except Exception as exc:
        print(f"AUDIT_ERROR=header_write_failed  {exc}", file=sys.stderr)
        return 1
    print(f"RUN_ID        : {run_id}")
    print(f"NDJSON        : {handle.path}")

    events = None
    try:
        if args.real:
            events = xmpo.fetch_future_events(today)
        else:
            events = _collect_offline(fixtures_dir, today)

        written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            written += 1
        outcome = "ok_with_output" if written > 0 else "ok_zero"
        handle.finish(outcome, written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {written}")
    except xmpo.SourceAccessError as exc:
        try:
            handle.abort_close()
        except Exception:
            pass
        print(f"RUN_SOURCE_BLOCKED: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:
        try:
            handle.abort_close()
        except Exception:
            pass
        print(f"RUN_ERROR      : {exc}", file=sys.stderr)
        return 3

    try:
        result = sqlite_store.rebuild(audit_dir, out_db)
        print(f"REBUILD        : runs={result.runs_rebuilt} obs={result.observations} "
              f"projected={result.events_projected}")
    except Exception as exc:
        print(f"REBUILD_ERROR  : {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
