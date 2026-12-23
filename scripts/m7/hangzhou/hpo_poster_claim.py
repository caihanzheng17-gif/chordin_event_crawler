#!/usr/bin/env python3
"""HPO 海报结构化视觉核验字段 -> P2 Evidence Claim + P3 Fact Assessment。

把 2026-12-19 独立 Codex 视觉核验结果
（``HPO_POSTER_VISUAL_VERIFICATION_20261219.json``，DP 未读海报图）中**明确确认**
的字段写入 P2 ``evidence_claims.db`` 并调用 P3 ``FactAssessmentStore.assess``，
完全复用既有 P1–P6 证据机制（P2 = ``EvidenceStore``，P3 = ``FactAssessmentStore``，
共用同一 SQLite，不新建独立证据库，不旁路 P1–P6）。

处理范围与数据纪律（对齐 HPO 海报核验交接任务）：
  * 只处理 ``status == "CONFIRMED"`` 的字段（本批为 detail_id 93/96/97 的
    ``start_time`` + ``venue`` 共 6 字段）。
  * ``status == "UNKNOWN"`` 的字段（92/95 的 start_time+venue）**不产生任何 Claim /
    Assessment**——不把 UNKNOWN 转成已确认事实。
  * 证据属性尽量完整保留（见 object_json）：原始 HPO 场次标题 / 官方演出日期 /
    detail_id / 海报原始 URL / 原始字段文字 / 图片位置描述 / 视觉核验状态 CONFIRMED /
    核验来源（独立 Codex 视觉核验）/ 核验日期 2026-12-19。

谓词与主体：
  * predicate = ``poster_start_time`` / ``poster_venue``（海报层字段谓词，区别于
    Event 层事件谓词，显式隔离）。
  * subject_uri = ``hpo:<detail_id>:field:<predicate>``——字段级主体，与既有
    ``program:<scheme>:<pid>:field:<predicate>`` 语义一致。
  * discovery_id = ``hpo-poster:<detail_id>``（按 detail_id 稳定的海报发现身份）。

隔离与安全：
  * ``--db`` 必传，指向具体 EvidenceStore 数据库文件；本阶段运行于**隔离证据库**，
    不触碰正式 ``evidence_claims.db``（正式写入等待 Owner 单独授权）。
  * 需显式 ``--json`` + ``--db`` + ``--now``；缺参不自动扫描/写入。
  * 主流程打印评估记录供人工核对（幂等可重跑）。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import evidence_claim      # noqa: E402  P2
from chordins_core.pipeline import fact_assessment      # noqa: E402  P3

PRED_START_TIME = "poster_start_time"
PRED_VENUE = "poster_venue"
PREDICATES = (PRED_START_TIME, PRED_VENUE)

VERIFICATION_DATE = "2026-12-19"


def field_predicate(field: str) -> str:
    if field == "start_time":
        return PRED_START_TIME
    if field == "venue":
        return PRED_VENUE
    raise ValueError(f"unsupported field: {field}")


def subject_uri(detail_id: str, predicate: str) -> str:
    return f"hpo:{detail_id}:field:{predicate}"


def discovery_id(detail_id: str) -> str:
    return f"hpo-poster:{detail_id}"


def build_claims_for_event(ev: dict, now: str) -> list:
    """为一场返回待写 Claim 参数字典（仅 CONFIRMED 字段；UNKNOWN 不产 Claim）。"""
    did = str(ev["detail_id"])
    title = ev.get("official_title") or ""
    date_ = ev.get("official_date") or ""
    poster_url = ev.get("poster_url") or ""
    claims = []
    for field in ("start_time", "venue"):
        fd = ev.get(field) or {}
        if (fd.get("status") or "") != "CONFIRMED":
            continue                       # UNKNOWN / 其它一律不产 Claim
        value = fd.get("value")
        if value is None or value == "":
            continue
        pred = field_predicate(field)
        obj = {
            "field": field,
            "value": value,
            "status": "CONFIRMED",
            "verification_date": VERIFICATION_DATE,
            "verification_source": "independent_codex_visual",
            "official_title": title,
            "official_date": date_,
            "detail_id": did,
            "poster_url": poster_url,
            "evidence_text": fd.get("evidence_text"),
            "image_location": fd.get("image_location"),
        }
        claims.append({
            "source": "hpo_poster",
            "discovery_id": discovery_id(did),
            "version_no": 1,
            "predicate": pred,
            "subject_uri": subject_uri(did, pred),
            "object_json": obj,
            "independence": "INDEPENDENT",
            "first_seen": now,
        })
    return claims


def dry_run_summary(ver: dict) -> dict:
    """统计将产生多少已确认字段/跳过 UNKNOWN，不写入。"""
    total_confirmed = 0
    pending = []
    last_seen = {}
    for ev in ver.get("events") or []:
        did = str(ev["detail_id"])
        counts = {"confirmed": 0, "unknown": 0}
        for field in ("start_time", "venue"):
            fd = ev.get(field) or {}
            if (fd.get("status") or "") == "CONFIRMED" and fd.get("value"):
                counts["confirmed"] += 1
            else:
                counts["unknown"] += 1
        total_confirmed += counts["confirmed"]
        pending.append((did, counts))
        if not ev.get("poster_url"):
            last_seen[did] = "poster_url missing"
    return {"events": pending, "confirmed_fields": total_confirmed,
            "missing_poster_url": last_seen}


def run_store(store: evidence_claim.EvidenceStore, fa: fact_assessment.FactAssessmentStore,
              ver: dict, now: str) -> dict:
    """把核验 JSON 的已确认字段写入 P2 Claim + P3 Assessment（幂等）。

    返回 {"claims_created", "claims_existing", "assessed"}。
    """
    claims_created = claims_existing = assessed = 0
    for ev in ver.get("events") or []:
        claims = build_claims_for_event(ev, now)
        for c in claims:
            cid, created = store.add_claim(
                source=c["source"], discovery_id=c["discovery_id"],
                version_no=c["version_no"], predicate=c["predicate"],
                subject_uri=c["subject_uri"],
                object_json=json.dumps(c["object_json"], ensure_ascii=False),
                independence=c["independence"],
                first_seen=c["first_seen"])
            if created:
                claims_created += 1
            else:
                claims_existing += 1
            # P3 —— 复用现有评估逻辑，不直接写 P3 表/不重实现规则。
            rec = fa.assess(c["subject_uri"], c["predicate"], assessed_at=now,
                            evidence=json.dumps(c["object_json"], ensure_ascii=False))
            if isinstance(rec, dict) and rec.get("assess_id"):
                assessed += 1
    return {"claims_created": claims_created, "claims_existing": claims_existing,
            "assessed": assessed}


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="hpo_poster_claim",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--json", required=True, help="核验 JSON 路径")
    ap.add_argument("--db", required=True,
                    help="EvidenceStore SQLite 路径（显式指定；正式库待 Owner 授权）")
    ap.add_argument("--now", default=None, help="ISO 观察时间戳")
    ap.add_argument("--dry-run", action="store_true",
                    help="仅统计，不写入")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        with open(args.json, encoding="utf-8") as f:
            ver = json.load(f)
    except OSError as exc:
        print(f"ERROR: cannot read --json {args.json}: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"ERROR: --json {args.json} not valid JSON: {exc}", file=sys.stderr)
        return 2

    summary = dry_run_summary(ver)
    print("=== HPO 海报核验字段 -> P2 Claim / P3 Assessment ===")
    print(f"  json       : {args.json}")
    print(f"  db         : {args.db}")
    print(f"  confirmed_fields (将写入) : {summary['confirmed_fields']}")
    for did, cts in summary["events"]:
        print(f"    detail {did}: confirmed={cts['confirmed']} unknown={cts['unknown']}")
    if summary["missing_poster_url"]:
        print(f"  WARN missing poster_url: {summary['missing_poster_url']}")

    now = args.now or datetime.now().isoformat(timespec="seconds")
    if args.dry_run:
        print(f"  [dry-run] --now={now}  (no write)")
        return 0

    dirn = os.path.dirname(os.path.abspath(args.db))
    if dirn:
        os.makedirs(dirn, exist_ok=True)
    store = evidence_claim.EvidenceStore(args.db)
    fa = fact_assessment.FactAssessmentStore(args.db)
    try:
        res = run_store(store, fa, ver, now)
    finally:
        fa.close()
        store.close()

    print(f"  claims_created={res['claims_created']} "
          f"claims_existing={res['claims_existing']} assessed={res['assessed']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
