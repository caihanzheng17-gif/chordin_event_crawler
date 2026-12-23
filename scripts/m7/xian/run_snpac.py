#!/usr/bin/env python3
"""西安官方票务来源 snpac.com Runtime（Phase 1 西安接入）。

OFFLINE（默认）：从真实 fixture（``chordins_core/fixtures/snpac/hotprograms_20261216.json``）
解析节目 -> Event。
REAL（--real）：抓取 ``getHotProgramList.xhtml``（直发头 ``cmpappkey: SXtheatre``）-> Event。

产出：audit NDJSON（audit_log）+ ``sqlite_store.rebuild`` 到 ``--out`` SQLite。

边界（对齐 Phase 1 / Phase 3+4 纪律）：
  * 不作泛化调查、不复用重复基础设施；Event 构建走既有 build_event/make_event_id/
    validate/apply_lifecycle（冻结 Core）。
  * 仅音乐会 category 产候选；music_scope 由冻结 classify 判定（不放宽）。
  * ticket_status 默认 UNKNOWN（不因销售平台推断 ON_SALE）。
  * past-date gate 客户端执行（排除测试项/历史噪声）。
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

from chordins_core.sources import snpac            # noqa: E402
from chordins_core.pipeline import audit_log       # noqa: E402
from chordins_core.pipeline import sqlite_store    # noqa: E402


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "snpac"


def _parse_today(value: Optional[str]) -> date:
    if value:
        return date.fromisoformat(value)
    return date.today()


def _collect_offline(fix: Path, today: date):
    data = (fix / "hotprograms_20261216.json").read_text(encoding="utf-8")
    import json
    rows = json.loads(data).get("data") or []
    programs = [snpac._row_to_program(r) for r in rows]
    return snpac.build_program_events(programs, today)


def _collect_events_real(today: date):
    programs = snpac.fetch_programs()
    return snpac.build_program_events(programs, today)


def _args(argv=None):
    p = argparse.ArgumentParser(
        description="西安 snpac Runtime（offline fixture / --real 网络）")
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
    print(f"=== run_snpac ({mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}")

    try:
        run_id, handle = audit_log.start(
            source=snpac.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_snpac@phase1",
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
            events = _collect_events_real(today)
        else:
            events = _collect_offline(fixtures_dir, today)

        written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            written += 1
        outcome = "ok_with_output" if written > 0 else "ok_zero"
        handle.finish(outcome, written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {written}")
    except Exception as exc:
        try:
            handle.abort_close()
        except Exception:
            pass
        print(f"RUN_ERROR      : {exc}", file=sys.stderr)
        return 3

    try:
        result = sqlite_store.rebuild(audit_dir, out_db)
        print(f"REBUILD        : runs={result.runs_rebuilt} "
              f"obs={result.observations} projected={result.events_projected}")
    except Exception as exc:
        print(f"REBUILD_ERROR  : {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
