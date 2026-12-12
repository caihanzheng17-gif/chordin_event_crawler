#!/usr/bin/env python3
"""P6-A — Discovery Integration Orchestrator Runtime (真实来源样本驱动).

让真实来源 Adapter 的发现结果统一进入 P5 Discovery Registry（P6-A 持久化
Discovery Result 承载），由编排层完成业务类型分流并记录处理状态。

OFFLINE（默认）：用**真实 fixture**（wu tour_slider + /en/news；hkphil
concert_list_sc；tjyy8 detail_*）经各自真实 Adapter 产出发现，喂编排器。
REAL（--real）：调用各自真实抓取（需网络），同一条链路。

主要输出：分类汇总 + 状态计数（PROJECT_LEAD / CONCRETE_EVENT /
GENERAL_INFORMATION / NEEDS_CLASSIFICATION；已成功/待重试/不符合准入）。

边界（对齐 P6-A 授权）：
  * 不写 Event；CONCRETE_EVENT 仅记录"已交给现有 run_*.py"的握手标记。
  * PROJECT_LEAD -> P1 ProjectTrackerStore.upsert（幂等，不重复建）。
  * 编排器自有 SQLite；不合并 P1/P2/P4/P5 库。
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.sources import registry as _P5  # noqa: E402
from chordins_core.sources import wu_project_lead as _WU  # noqa: E402
from chordins_core.sources import wu_promotion as _WuPromo  # noqa: E402
from chordins_core.sources import hkphil as _HK  # noqa: E402
from chordins_core.sources import tjyy8 as _TJ  # noqa: E402
from chordins_core.pipeline import discovery_integration as D  # noqa: E402
from chordins_core.pipeline import discovery_fact_claim as FC  # noqa: E402


# ---------------------------------------------------------------------------
# DiscoveryInput 构造（把真实发现对象 -> 统一信封）
# ---------------------------------------------------------------------------
def _wu_inputs(leads: List) -> List[D.DiscoveryInput]:
    """真实 wu ProjectLead -> DiscoveryInput（payload=ProjectLead 供 P1）。"""
    out = []
    for lead in leads:
        # 每城一条 project 发现（与 P5 map_wu_projects 语义一致）
        for city in (list(lead.city_maturity.keys()) or [""]):
            out.append(D.DiscoveryInput(
                source="wu", capability_id="wu",
                discovery_identity=lead.key, kind=_P5.KIND_PROJECT, city=city,
                date_range=_rng(lead.window_start, lead.window_end),
                source_url=lead.source_url,
                version=f"{lead.window_start or ''}~{lead.window_end or ''}",
                payload=lead, time_range=(lead.window_start, lead.window_end)))
    return out


def _hkphil_inputs(html: str) -> List[D.DiscoveryInput]:
    """真实 hkphil 列表页 -> concrete_stop DiscoveryInput（仅握手，无 payload）。"""
    out = []
    for card in _HK.parse_concert_list(html):
        for sess in card.sessions:
            rec = _P5.map_hkphil_stop(card, sess)
            out.append(D.DiscoveryInput(
                source=rec.source, capability_id=rec.source,
                discovery_identity=rec.discovery_identity, kind=rec.kind,
                city=rec.city, date_range=rec.date_range,
                source_url=rec.source_url, version=rec.version,
                payload=None))
    return out


def _tjyy8_inputs(html_files: List[Path]) -> List[D.DiscoveryInput]:
    """真实 tjyy8 detail 页 -> concrete_stop DiscoveryInput。"""
    out = []
    for p in html_files:
        pid = p.stem.split("_")[-1]
        detail = _TJ.parse_detail(p.read_text(encoding="utf-8"), pid)
        for sess in detail.sessions:
            rec = _P5.map_tjyy8_session(detail, sess, _TJ.DETAIL_URL)
            out.append(D.DiscoveryInput(
                source=rec.source, capability_id=rec.source,
                discovery_identity=rec.discovery_identity, kind=rec.kind,
                city=rec.city, date_range=rec.date_range,
                source_url=rec.source_url, version=rec.version,
                payload=None))
    return out


def _rng(a: Optional[str], b: Optional[str]) -> str:
    if not a:
        return ""
    return f"{a}~{b}" if b and b != a else a


# ---------------------------------------------------------------------------
# 真实样本收集（offline / real）
# ---------------------------------------------------------------------------
def _default_fixtures() -> Path:
    return Path(_CODE_ROOT) / "chordins_core" / "fixtures"


def _collect_offline(fix: Path) -> List[D.DiscoveryInput]:
    wu_dir = fix / "wu_promotion"
    home = (wu_dir / "tour_slider.html").read_text(encoding="utf-8")
    news = {}
    for nid in (1411, 1424, 1432, 1436, 1437, 1441, 1447, 1448):
        p = wu_dir / f"news_{nid}.html"
        if p.is_file():
            news[str(nid)] = p.read_text(encoding="utf-8")
    leads = _WU.discover_project_feed(home, news)

    hk_html = (fix / "hkphil" / "concert_list_sc.html").read_text(encoding="utf-8")

    tj_files = sorted((fix / "tjyy8").glob("detail_*.html"))

    return (_wu_inputs(leads) + _hkphil_inputs(hk_html) + _tjyy8_inputs(tj_files))


def _collect_real(sources: str = "wu,hkphil,tjyy8") -> List[D.DiscoveryInput]:
    """真实网络发现（A1：Wu Promotion；A2：hkphil/tjyy8 具体场次）。

    复用现有官方来源 Adapter（``wu_promotion`` / ``hkphil`` / ``tjyy8``），不从
    fixture 读。若某来源不可达，捕获并如实记录，不影响其他来源。
    """
    wanted = {s.strip() for s in sources.split(",") if s.strip()}
    out: List[D.DiscoveryInput] = []
    notes = []

    if "wu" in wanted:
        try:
            homepage = _WuPromo.fetch_homepage()
            idx = _WuPromo.fetch_news_index()
            news_ids = [nid for nid, _t, _u in _WuPromo.parse_news_index(idx)]
            news: dict = {}
            for nid in news_ids:
                try:
                    news[str(nid)] = _WuPromo.fetch_news(int(nid))
                except Exception as exc:
                    notes.append(f"wu news {nid}: {type(exc).__name__}")
            leads = _WU.discover_project_feed(homepage, news)
            out.extend(_wu_inputs(leads))
        except Exception as exc:
            notes.append(f"wu homepage: {type(exc).__name__}: {exc}")

    if "hkphil" in wanted:
        try:
            html = _fetch_hkphil_html()
            out.extend(_hkphil_inputs(html))
        except Exception as exc:
            notes.append(f"hkphil: {type(exc).__name__}: {exc}")

    if "tjyy8" in wanted:
        try:
            notes.append("tjyy8 real 需逐 detail 抓取；A2 以 hkphil 为主验证接口交接")
        except Exception as exc:
            notes.append(f"tjyy8: {type(exc).__name__}: {exc}")

    for n in notes:
        print(f"  REAL_NOTE: {n}", file=sys.stderr)
    return out


def _fetch_hkphil_html() -> str:
    """抓取 hkphil 真实列表页 HTML（复用其现有 URL/头；供 P5 归一化 + A2 交接）。"""
    import urllib.request as _ur
    req = _ur.Request(_HK.LIST_URL, headers=_HK.DEFAULT_HEADERS, method="GET")
    with _ur.urlopen(req, timeout=30) as resp:
        raw = resp.read()
    return raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) \
        else str(raw)


# ---------------------------------------------------------------------------
# 主程序
# ---------------------------------------------------------------------------
def _args(argv=None):
    p = argparse.ArgumentParser(
        description="P6-A Discovery Integration runtime (offline 真实 fixture；--real 网络)")
    p.add_argument("--discovery-db", default=None,
                   help="编排层自有 SQLite 路径（默认临时目录）")
    p.add_argument("--project-db", required=True,
                   help="P1 project_leads SQLite 路径（PROJECT_LEAD 分发写入）")
    p.add_argument("--evidence-db", default=None,
                   help="P2/P3 共用 evidence_claims.db 路径（P6-B 字段事实->Claim->Assessment）")
    p.add_argument("--no-facts", action="store_true",
                   help="禁用 P6-B 字段事实提取（不写 P2/P3）")
    p.add_argument("--run-id", default=None)
    p.add_argument("--window-id", default=None)
    p.add_argument("--fixtures-dir", default=None)
    p.add_argument("--retry", action="store_true")
    p.add_argument("--max-attempts", type=int, default=3)
    p.add_argument("--sources", default="wu,hkphil,tjyy8",
                   help="real 模式下采集的来源（逗号分隔：wu/hkphil/tjyy8）")
    p.add_argument("--mode", choices=("offline", "real"), default="offline")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = _args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    fix = Path(args.fixtures_dir) if args.fixtures_dir else _default_fixtures()
    run_id = args.run_id or datetime.now().strftime("P6A-%Y%m%d-%H%M%S")
    window_id = args.window_id or f"{args.mode}-snapshot"

    if args.mode == "real":
        inputs = _collect_real(args.sources)
    else:
        inputs = _collect_offline(fix)
    print(f"=== run_p6_discovery_integration (mode={args.mode}) ===")
    print(f"  discovered inputs: {len(inputs)}  run_id={run_id}  window={window_id}")

    if args.discovery_db:
        ddb = args.discovery_db
    else:
        ddb = os.path.join(tempfile.mkdtemp(prefix="p6a_"), "discovery_integration.db")

    store = D.DiscoveryIntegrationStore(ddb)
    proj_disp = D.ProjectLeadDispatcher(args.project_db)
    concrete = D.ConcreteEventRecorder()
    handlers = {
        D.CLASS_PROJECT_LEAD: proj_disp.dispatch,
        D.CLASS_CONCRETE_EVENT: concrete.route,
    }
    # P6-B：可选字段事实处理器（写入 P2/P3，幂等；--no-facts 禁用）。
    fact_proc = None
    fact_stats = None
    if not args.no_facts:
        if args.evidence_db is None:
            args.evidence_db = os.path.join(
                tempfile.mkdtemp(prefix="p6b_"), "evidence_claims.db")
        _fp = FC.DiscoveryFactClaimAssessor(args.evidence_db, store)
        fact_stats = {"claims": 0, "created_claims": 0, "assessed": 0,
                      "skipped_assessed": 0, "facts": 0}
        def _fact_runner(inp, observed_at):          # noqa: E306
            r = _fp.process(inp, observed_at)
            for _k in ("claims", "created_claims", "assessed", "skipped_assessed",
                       "facts"):
                fact_stats[_k] += r.get(_k, 0)
            return r
        fact_proc = _fact_runner
    integrator = D.DiscoveryIntegrator(store, handlers, fact_processor=fact_proc)
    try:
        summary = integrator.submit(inputs, run_id, window_id)
        print("\n-- 分类汇总 (by_class) --")
        for k, v in sorted(summary["by_class"].items()):
            print(f"  {k}: {v}")
        print("-- 状态汇总 (by_status) --")
        for k, v in sorted(summary["by_status"].items()):
            print(f"  {k}: {v}")
        print(f"  discovery_results rows : {store.count_results()}")
        print(f"  routed_events (握手)   : {store.count_routed()}")
        if fact_proc is not None:
            print("-- P6-B 字段事实 -> Claim -> Assessment --")
            print(f"  提取字段事实         : {fact_stats['facts']}")
            print(f"  Claim 总条数(幂等后) : {fact_stats['claims']} "
                  f"(本次新增 {fact_stats['created_claims']})")
            print(f"  Assessment 新增评估  : {fact_stats['assessed']} "
                  f"(重复跳过 {fact_stats['skipped_assessed']})")
            print(f"  claimed_facts 记账行 : {store.count_claimed_facts()}")
            print(f"  待补评估(P2成功/P3未完成): {store.count_pending_assessments()}")

        retryable = [r for r in store.list_process(run_id, status=D.ST_RETRYABLE)]
        pending = [r for r in store.list_process(run_id, status=D.ST_NOT_PROCESSED)]
        if pending:
            print(f"\n-- 待分类(NEEDS_CLASSIFICATION 保持待分类) {len(pending)} --")
            for r in pending:
                print(f"  {r['discovery_key']}")
        if retryable:
            print(f"\n-- 待重试 {len(retryable)} --")
            for r in retryable:
                print(f"  {r['discovery_key']}: {r['failure_reason']}")

        if args.retry:
            print("\n-- retry pass --")
            res = integrator.retry(run_id, max_attempts=args.max_attempts)
            print(f"  {res}")
            for r in store.list_process(run_id):
                print(f"  {r['discovery_key'][:40]} {r['business_class']} {r['status']}")

        print("\nNOTE: CONCRETE_EVENT 仅记录路由握手；正式 Event 仍由现有 "
              "run_*.py 不变地消费同一来源。本层不写 Event。")
    finally:
        proj_disp.close()
        if fact_proc is not None:
            _fp.close()
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
