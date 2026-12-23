#!/usr/bin/env python3
"""闽南大戏院 mndxy.org Runtime（Phase 2 厦门 —— 票务源，复用 gzdjy 白标契约）。

OFFLINE（默认）：从真实 fixture（``searchV5_20261216.xml.txt``）解析 -> Event。
REAL（--real）：POST searchV5（mndxy OrgId=87/SiteId=53）分页 -> 全部在售节目 -> Event。

边界（对齐 Phase 2/3/4 纪律）：
  * 仅 音乐会 category 产 Event；past gate 客户端执行。
  * 分类由冻结 classify 判定（不因票务平台默认全古典）；克莱德曼等跨界交由 M4-S3
    冻结推荐过滤器的 CROSSOVER 评审，不在 adapter 预压。
  * ticket_status 默认 UNKNOWN（不对销售平台推断），仅明确负向才 NOT_ON_SALE。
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

from chordins_core.sources import mndxy, gzdjy as _G            # noqa: E402
from chordins_core.pipeline import audit_log, sqlite_store       # noqa: E402


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "mndxy"


def _collect_offline(fix: Path):
    text = (fix / "searchV5_20261216.xml.txt").read_text(encoding="utf-8")
    sp = _G._parse_envelope(text.encode("utf-8"))
    return mndxy.discover_from_rows(sp.rows)


def _args(argv=None):
    p = argparse.ArgumentParser(description="闽南大戏院 mndxy Runtime")
    p.add_argument("--audit-dir", required=True)
    p.add_argument("--out", required=True)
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
    fixtures_dir = Path(args.fixtures_dir) if args.fixtures_dir else _default_fixtures_dir()
    today = date.fromisoformat(args.today) if args.today else date.today()

    mode = "REAL" if args.real else "OFFLINE"
    print(f"=== run_mndxy ({mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {args.out}")
    print(f"  today       : {today}")

    try:
        run_id, handle = audit_log.start(
            source=mndxy.SOURCE_NAME,
            started_at=audit_log.now_local_iso(),
            app_version="run_mndxy@phase2",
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
            progs = mndxy.fetch_discovery(today)
        else:
            progs = _collect_offline(fixtures_dir)
        events = mndxy.build_program_events(progs, today)
        written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            written += 1
        handle.finish("ok_with_output" if written else "ok_zero", written, 0,
                      audit_log.now_local_iso())
        print(f"PROGRAMS       : {len(progs)}")
        print(f"EVENTS_RECORDED: {written}")
    except mndxy.MNDXYError as exc:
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
        result = sqlite_store.rebuild(audit_dir, args.out)
        print(f"REBUILD        : runs={result.runs_rebuilt} obs={result.observations} "
              f"projected={result.events_projected}")
    except Exception as exc:
        print(f"REBUILD_ERROR  : {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
