#!/usr/bin/env python3
"""SnPAC OCR �?P2 候�?Evidence Claim 的显�?CLI（旁路，按需触发）�?
�?SnPAC OCR 试点结构化结果（``.{pid}.json``）写�?P2 ``evidence_claims.db``�?只作**候�?* Claim（``manual_confirmed=false`` 恒默认），不触发 P3 assessment�?不影�?Event/推荐/M4�?
用法
----
  # 指定一个节�?+ 输入 JSON + 明确�?EvidenceStore 数据库路�?  python -m scripts.m7.xian.snpac_ocr_claim importer --program 6235 \
      --json ../chordin_event_crawler_archive/city_investigations/._snpac_ocr_pilot/out/6235.json \
      --db /path/to/evidence_claims.db \
      --img-dir ../chordin_event_crawler_archive/city_investigations/._snpac_ocr_pilot/img \
      --now 2026-12-17T09:00:00

  # 校验但不写入（dry-run，用于核对将产生多少候�?跳过/排除�?  python -m scripts.m7.xian.snpac_ocr_claim importer --program 6235 \
      --json ../chordin_event_crawler_archive/city_investigations/._snpac_ocr_pilot/out/6235.json --db /tmp/ev.db --dry-run

约束
----
  * **必须** 显式�?``--program`` + ``--json`` + ``--db``；无参数执行**�?*自动扫描/写入�?  * ``--db`` 指向具体 EvidenceStore 数据库文件；**本阶段不执行正式批量写入**�?    正式运行方式（写正式 evidence_claims.db）等待后续单独授权；测试用临时库�?  * �?OCR 可选依赖不影响�?CLI（本 CLI 不加�?OCR 引擎，只消费已有结构化结果）�?    但会明确说明"仅消费既�?OCR 结果，不重新运行 OCR"�?"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

_CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)

from chordins_core.pipeline import evidence_claim     # noqa: E402
from chordins_core.sources import snpac_ocr           # noqa: E402


def _default_now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="snpac_ocr_claim",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="command", required=True)

    imp = sub.add_parser(
        "importer",
        help="把单个节�?OCR 结构化结果写�?P2 候�?Evidence Claims�?)
    imp.add_argument("--program", type=int, required=True,
                     help="SnPAC program_id（节目身份）")
    imp.add_argument("--json", required=True,
                     help="OCR 结构�?JSON 文件路径�?{pid}.json�?)
    imp.add_argument("--db", required=True,
                     help="EvidenceStore SQLite 数据库文件路径（显式指定，正式库待授权）")
    imp.add_argument("--img-dir", default=None,
                     help="本地图片目录（用于按图片字节�?image_content_hash，可选）")
    imp.add_argument("--now", default=None,
                     help="ISO 观察时间戳（默认取当前时间）")
    imp.add_argument("--dry-run", action="store_true",
                     help="校验结构并统计，但不写入数据�?)
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.command != "importer":
        ap.error(f"unknown command: {args.command}")

    # �?dry-run 也会先校验输入，避免读坏文件
    try:
        with open(args.json, encoding="utf-8") as f:
            ocr = json.load(f)
    except OSError as exc:
        print(f"ERROR: cannot read --json {args.json}: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"ERROR: --json {args.json} not valid JSON: {exc}", file=sys.stderr)
        return 2

    if int(ocr.get("program_id", -1)) != int(args.program):
        print(f"ERROR: --program {args.program} != JSON program_id "
              f"{ocr.get('program_id')}", file=sys.stderr)
        return 2

    now = args.now or _default_now()

    syn = snpac_ocr.BatchResult()
    # 先做结构预检（页类型/候选数），dry-run 时即可汇�?    n_pages = len(ocr.get("ocr_pages") or [])
    n_cand = 0
    n_dec = 0
    for pg in ocr.get("ocr_pages") or []:
        pt = pg.get("page_type") or snpac_ocr.page_type_for_blocks(pg.get("blocks") or [])
        if pt in snpac_ocr.EXCLUDED_PAGE_TYPES:
            n_dec += 1
        else:
            n_cand += len(snpac_ocr.extract_field_candidates(pg))

    if args.dry_run:
        print(f"[dry-run] program={args.program} pages={n_pages} "
              f"candidate_blocks={n_cand} decorative_pages_excluded={n_dec} "
              f"db={args.db} (no write)")
        return 0

    # 正式写路径（本阶段：测试/临时库；正式库等待单独授权）
    db_dir = os.path.dirname(os.path.abspath(args.db))
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    store = evidence_claim.EvidenceStore(args.db)
    try:
        res = snpac_ocr.produce(store, ocr, img_dir=args.img_dir, now=now)
    finally:
        store.close()

    print(f"program={args.program} pages={n_pages} "
          f"created={res.created} idempotent_skipped={res.idempotent_skipped} "
          f"excluded={res.excluded} errors={res.errors} db={args.db}")
    for e in res.errors:
        print(f"  ERROR: {e}", file=sys.stderr)
    return 0 if not res.errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
