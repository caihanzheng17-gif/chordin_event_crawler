#!/usr/bin/env python3
"""HPO — 杭州爱乐乐季页 -> M4 single-source Runtime (isolation + honesty).

承接既有 HPO Discovery（c537d15 已实现 hpo_discovery.py）：把官网乐季页的
**具体场次（标题 + 完整绝对日期）** 送入 M4 主链（build_event / validate /
make_event_id / classify / audit_log / sqlite_store），与 ZJSO 同构。

Chain (mirrors run_zjso.py)::

    fixtures/hpo/plan*.html  （或 --real 官网 plan.html + 分页）
      -> parse_plan_page -> SeasonEvent（标题+完整日期；时间/场馆缺省 None）
      -> build_event_for（冻结 build_event/validate/classify）
      -> PAST-DATE GATE: 丢弃 today 之前的场次
      -> audit_log.start(source="hpo", ...) / append_event / finish
      -> sqlite_store.rebuild(audit_dir, out_db)

诚实的证据边界（严格遵循，不做推断升级）：
  * 官网乐季页只给「标题 + 完整绝对日期」；``start_time`` / ``venue`` / ``program``
    在本层一律为 ``None``，**绝不发明**。
  * 因此 validate 判定 ``data_status = NEEDS_CHECK``（缺 start_time + venue，
    二者属 REQUIRED_FOR_VERIFIED）→ ``is_recommendable``（VERIFIED AND CLASSICAL）
    恒为 False → **HPO 场次不会进入 M4 推荐 / INCLUDED**。
  * music_scope 由冻结分类器给出（真实曲目标题可能为 CLASSICAL，如瓦格纳/贝多芬/
    莫扎特），但 CLASSICAL 单独不构成 VERIFIED，故不推荐。ticket_status 缺声明-> UNKNOWN。
  * 要把 HPO 具体场次推向 VERIFIED/M4，缺的 start_time+venue 必须来自**新的权威来源**，
    本层不做（见 HZPH_2 结论：详情页正文为海报图、无结构化字段）。

隔离：本 runner 只写 ``--audit-dir``（专空目录）与 ``--out``（隔离 SQLite）；
不触碰 M4_S3_CURRENT / current_run / 正式数据 / 指针。
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402
from chordins_core.sources import hpo_discovery as HPO  # noqa: E402


def _collect_events_offline(fixtures_dir: Path, today: date) -> List:
    """从 fixtures/hpo/plan*.html 解析 SeasonEvent -> 冻结 Event 链 -> 场景去重。"""
    events: List = []
    for p in sorted(fixtures_dir.glob("plan*.html")):
        events.extend(HPO.parse_plan_page(
            p.read_text(encoding="utf-8", errors="replace"),
            base_url=HPO.PLAN_URL, season_label="2026-2027音乐季"))
    seen, dedup = set(), []
    for e in events:
        k = (e.full_date, e.title)
        if k in seen:
            continue
        seen.add(k)
        dedup.append(e)
    built = [HPO.build_event_for(e, today=today) for e in dedup]
    return _apply_past_date_gate(built, today)


def _apply_past_date_gate(events: List, today: date) -> List:
    gate = today.isoformat()
    kept: List = []
    for e in events:
        if not e.event_date:
            continue
        if e.event_date < gate:
            continue  # 历史场次（页面可达但不过历史门）
        kept.append(e)
    return kept


def _parse_today(value) -> date:
    if not value:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()


def _default_fixtures_dir() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "hpo"


def _args(argv=None):
    parser = argparse.ArgumentParser(
        description="HPO (杭州爱乐乐季页) Runtime: plan-page concrete stops -> "
                    "M4 events -> past-date gate -> audit NDJSON -> SQLite. "
                    "Default offline (fixtures, no network); --real = live.")
    parser.add_argument("--audit-dir", required=True,
                        help="dedicated empty dir for this run's NDJSON audit evidence")
    parser.add_argument("--out", required=True, help="target SQLite file path")
    parser.add_argument("--real", action="store_true",
                        help="REAL mode: call live www.hzpo.org plan page")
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
    print(f"=== run_hpo (HPO 杭州爱乐乐季页 -> M4, {mode}) ===")
    if not args.real:
        print(f"  fixtures-dir: {fixtures_dir}")
    print(f"  audit-dir   : {audit_dir}")
    print(f"  out         : {out_db}")
    print(f"  today       : {today}  (history gate: events before today dropped)")

    try:
        run_id, handle = audit_log.start(
            source=HPO.HPO_SOURCE,
            started_at=audit_log.now_local_iso(),
            app_version="run_hpo@hpo",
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
            raw = HPO.discover(season_label="2026-2027音乐季")
            built = [HPO.build_event_for(e, today=today) for e in raw]
            events = _apply_past_date_gate(built, today)
        else:
            events = _collect_events_offline(fixtures_dir, today)
        events_written = 0
        for event in events:
            handle.append_event(event, audit_log.now_local_iso())
            events_written += 1
        outcome = "ok_with_output" if events_written > 0 else "ok_zero"
        handle.finish(outcome, events_written, 0, audit_log.now_local_iso())
        print(f"EVENTS_RECORDED: {events_written}")
        print("NOTE: HPO 场次缺 start_time+venue -> data_status=NEEDS_CHECK, "
              "非 VERIFIED, 不进入 M4 推荐/INCLUDED（诚实证据边界，未做推断升级）")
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
