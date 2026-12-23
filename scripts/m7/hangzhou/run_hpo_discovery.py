#!/usr/bin/env python3
"""A2 — HPO 杭州爱乐官网乐季页 Discovery / 核验通道.

对杭州爱乐乐团官网乐季演出页（``www.hzpo.org/plan.html``，SSR 结构化、含分页）做
**乐季排期发现 + 日期核验**，并把发现结果接入现有 **P6 Discovery** 流程。

OFFLINE（默认）：从 fixture（``chordins_core/fixtures/hpo/plan*.html``）解析。
REAL（--real）：抓取官网 plan.html + 分页（沿 href 递归，防御死循环）。

输出：
  * **乐季场次清单**（标题 + 完整绝对日期 + 详情/来源元数据）—— 一条 NDJSON 台账。
  * **HZPH-1 核验**：把 HZPH-1 已发现的演出关键词对到官网日期 -> VERIFIED /
    NEEDS_REVIEW（不推断、不补全）。
  * **P6 Discovery 接入**：每条场次 -> ``DiscoveryInput(concrete_stop)`` ->
    P6 ``DiscoveryIntegrationStore`` -> CONCRETE_EVENT（**仅记录握手，不写 Event / 不产推荐**）。

冻结边界（对齐 A2 授权）：不改 Core/Event V1.1/classify/validate/sqlite_store；
只有标题+日期的记录**不强行转成完整推荐 Event**；缺失字段（时间/场馆/指挥/曲目）
如实保留缺失。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import List

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.sources import hpo_discovery as HPO        # noqa: E402
from chordins_core.pipeline import discovery_integration as D  # noqa: E402


def _fixtures() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures" / "hpo"


def _collect_offline(fix: Path, season_label: str = "") -> List[HPO.SeasonEvent]:
    events: List[HPO.SeasonEvent] = []
    for p in sorted(fix.glob("plan*.html")):
        events.extend(HPO.parse_plan_page(
            p.read_text(encoding="utf-8", errors="replace"), base_url=HPO.PLAN_URL,
            season_label=season_label))
    # 全局去重
    seen, dedup = set(), []
    for e in events:
        k = (e.full_date, e.title)
        if k in seen:
            continue
        seen.add(k)
        dedup.append(e)
    return dedup


def _hpo_inputs(events: List[HPO.SeasonEvent]) -> List[D.DiscoveryInput]:
    """SeasonEvent -> concrete_stop DiscoveryInput（payload=None，仅握手）。"""
    out = []
    for ev in events:
        rec = HPO.map_hpo_stop(ev)
        out.append(D.DiscoveryInput(
            source=rec.source, capability_id=rec.source,
            discovery_identity=rec.discovery_identity, kind=rec.kind,
            city=rec.city, date_range=rec.date_range,
            source_url=rec.source_url, version=rec.version,
            payload=None))
    return out


def _main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description="HPO 杭州爱乐乐季页 Discovery/核验（A2；P6 接入，不写 Event）")
    p.add_argument("--mode", choices=("offline", "real"), default="offline")
    p.add_argument("--fixtures-dir", default=None)
    p.add_argument("--discovery-db", default=None,
                   help="P6 DiscoveryIntegrationStore SQLite 路径（默认临时目录）")
    p.add_argument("--out", default=None, help="乐季场次台账 NDJSON 输出路径")
    p.add_argument("--run-id", default=None)
    p.add_argument("--season-label", default="2026-2027音乐季")
    args = p.parse_args(argv)

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    fix = Path(args.fixtures_dir) if args.fixtures_dir else _fixtures()

    if args.mode == "real":
        events = HPO.discover(season_label=args.season_label)
        print(f"=== run_hpo_discovery (mode=real) ===")
    else:
        events = _collect_offline(fix, season_label=args.season_label)
        print(f"=== run_hpo_discovery (mode=offline, fixtures={fix}) ===")
    print(f"  乐季场次数: {len(events)}")

    # 1) 乐季场次台账（NDJSON）—— 只含官网直接可见字段 + 来源元数据
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            for ev in events:
                fh.write(json.dumps({
                    "title": ev.title,
                    "full_date": ev.full_date,
                    "season_label": ev.season_label,
                    "source": HPO.HPO_SOURCE,
                    "source_url": ev.source_url,
                    "detail_url": ev.detail_url,
                    "start_time": ev.start_time,   # 本层不推断 -> 恒 None
                    "venue": ev.venue,             # 本层不推断 -> 恒 None
                    "conductor": ev.conductor,
                    "program": ev.program,
                }, ensure_ascii=False) + "\n")
        print(f"  台账已写: {args.out}")

    # 2) HZPH-1 官方日期核验（不推断/不补全）
    print("\n-- HZPH-1 核验 --")
    for item in HPO.verify_hzph1(events):
        print(f"  {item['hzph1_key']:<12} status={item['status']:<28} "
              f"{item['official_date'] or ''} {item['official_title'] or ''}")

    # 3) P6 Discovery 接入（concrete_stop -> CONCRETE_EVENT 握手，不写 Event）
    run_id = args.run_id or datetime.now().strftime("HPO-%Y%m%d-%H%M%S")
    window_id = f"{args.mode}-season-{args.season_label}"
    if args.discovery_db:
        ddb = args.discovery_db
    else:
        ddb = os.path.join(tempfile.mkdtemp(prefix="hpo_p6_"),
                           "hpo_discovery_integration.db")
    store = D.DiscoveryIntegrationStore(ddb)
    integrator = D.DiscoveryIntegrator(
        store, {D.CLASS_CONCRETE_EVENT: D.ConcreteEventRecorder().route})
    try:
        summary = integrator.submit(_hpo_inputs(events), run_id, window_id)
        print("\n-- P6 Discovery 接入 --")
        for k in ("total", "created_results"):
            print(f"  {k}: {summary[k]}")
        for k, v in sorted(summary["by_class"].items()):
            print(f"  by_class {k}: {v}")
        for k, v in sorted(summary["by_status"].items()):
            print(f"  by_status {k}: {v}")
        print(f"  discovery_results rows: {store.count_results()}")
        print(f"  routed_events (握手): {store.count_routed()}")
        print("  discovery_db:", ddb)
    finally:
        store.close()

    note = ("NOTE: HPO 为 Discovery/核验层。乐季场次仅标题+完整日期(缺时间/场馆/"
            "指挥/曲目)，按 A2 约束只接入 P6 CONCRETE_EVENT 握手，不写 Event、"
            "不产推荐；缺失字段如实保留。")
    print("\n" + note)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
