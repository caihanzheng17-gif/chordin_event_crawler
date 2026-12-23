"""SnPAC OCR → P2 候选 Evidence Claim 生产者测试（无网络，临时库）。

覆盖 DP 任务五的 12 项要求：
  1. 合法 OCR 结构化输入可生成候选 Claim
  2. manual_confirmed=false 恒默认
  3. decorative 页面不生成字段 Claim
  4. poster / role_card 不会被自动确认
  5. 同一页面同一字段重复执行幂等
  6. 同一字段在不同页面出现时保留独立 Claim
  7. 图片内容变化形成独立证据版本
  8. 跨页关联不覆盖/不合并原始 Claim
  9. 不调用 P3 Assessment
  10. 不产生 VERIFIED / CONFIRMED
  11. 无 OCR 可选依赖时（本模块不加载 OCR）不报需 OCR；试点 OCR 缺依赖时显式报错
  12. 默认 Runner 路径不加载 OCR、不下载图片、不写 Claim

对谓词/页面类型启发式，用受控简单块输入断言确定性行为；不依赖真实网络。
"""
import json
import os
import sqlite3
import sys
import tempfile

import pytest

from chordins_core.pipeline import evidence_claim as E
from chordins_core.sources import snpac_ocr as O


# ---------------------------------------------------------------------------
# 受控输入构造
# ---------------------------------------------------------------------------
def _page(page_idx: int, blocks: list, page_type=None) -> dict:
    pg = {"page": page_idx, "file": f"p{page_idx}.png", "dims": "800x600",
          "blocks": blocks}
    if page_type is not None:
        pg["page_type"] = page_type
    return pg


def _img(page_idx: int, url=None, content_hash=None) -> dict:
    return {"idx": page_idx, "url": url or f"https://img/p{page_idx}.png",
            "file": f"p{page_idx}.png", "dims": "800x600", "bytes": 100,
            "content_type": "image/png",
            **({"content_hash": content_hash} if content_hash else {})}


def _ocr(pid=6235, pages=None, images=None) -> dict:
    if images is None:
        images = [_img(p["page"]) for p in pages]
    return {"program_id": pid, "program_code": "CODE", "name": "t",
            "official_detail": "https://detail",
            "cnName": "t", "images": images,
            "ocr_pages": pages, "engine": "rapidocr-onnxruntime"}


def _b(text, score=0.90):
    return {"text": text, "score": score, "box": [[0, 0], [1, 1]]}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
@pytest.fixture()
def store():
    s = E.EvidenceStore(os.path.join(tempfile.mkdtemp(), "ev.db"))
    yield s
    s.close()


def _db_path(store):
    return store.path


# ---------------------------------------------------------------------------
# 1. 合法输入生成候选 Claim；2. manual_confirmed=false 恒默认
# ---------------------------------------------------------------------------
def test_legal_input_produces_candidate_and_manual_confirmed_false(store):
    pg = _page(1, [     # program_sheet（含曲目/作品标记 + 角色/指挥）
        _b("《漫步街上》选自歌剧《艺术家的生涯》", 0.89),   # ocr_repertoire_zh
        _b("指挥 张国勇", 0.86),                            # ocr_conductor
        _b("男高音 薛皓垠", 0.81),                            # ocr_performer
    ], page_type=O.PT_PROGRAM_SHEET)
    res = O.produce(store, _ocr(pages=[pg]), now="2026-12-17T09:00:00")
    assert res.errors == []
    assert res.created >= 3
    assert res.excluded == 0

    # 每一条都是候选：manual_confirmed=false，且谓词都是 ocr_*
    rows = store._conn.execute(
        "SELECT predicate, subject_uri, object_json FROM evidence_claims").fetchall()
    assert len(rows) >= 3
    for pred, subj, obj in rows:
        assert pred in O.OCR_PREDICATES
        assert O.PRED_PERFORMER in subj or O.PRED_CONDUCTOR in subj \
            or O.PRED_REPERTOIRE_ZH in subj or O.PRED_REPERTOIRE_EN in subj \
            or O.PRED_NOTE in subj
        d = json.loads(obj)
        assert d["manual_confirmed"] is False
        assert d["page_type"] == O.PT_PROGRAM_SHEET


# ---------------------------------------------------------------------------
# 3. decorative 页面不生成字段 Claim
# ---------------------------------------------------------------------------
def test_decorative_page_excluded(store):
    pg = _page(1, [_b("PROGRA", 0.55), _b("曲自", 0.65)], page_type=O.PT_DECORATIVE)
    res = O.produce(store, _ocr(pages=[pg]), now="2026-12-17T09:00:00")
    assert res.excluded == 1
    assert res.created == 0
    assert store.count_claims() == 0


def test_decorative_autodetected_when_few_garbled_blocks(store):
    pg = _page(1, [_b("STAeony", 0.55), _b("Orchasts", 0.54)])  # 无 page_type，启发式→decorative
    assert O.page_type_for_blocks(pg["blocks"]) == O.PT_DECORATIVE
    res = O.produce(store, _ocr(pages=[pg]), now="2026-12-17T09:00:00")
    assert res.created == 0
    assert store.count_claims() == 0


# ---------------------------------------------------------------------------
# 4. poster / role_card 不会被自动确认（仍产候选，但 manual_confirmed=false）
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("pt", [O.PT_POSTER, O.PT_ROLE_CARD])
def test_poster_role_card_not_auto_confirmed(store, pt):
    pg = _page(1, [_b("小号 安德烈·朱弗莱迪", 0.87),
                   _b("唢呐 张倩渊", 0.74),
                   _b("指挥 林大叶", 0.74)], page_type=pt)
    res = O.produce(store, _ocr(pages=[pg]), now="2026-12-17T09:00:00")
    assert res.created >= 3
    rows = store._conn.execute("SELECT object_json FROM evidence_claims").fetchall()
    for (obj,) in rows:
        assert json.loads(obj)["manual_confirmed"] is False


# ---------------------------------------------------------------------------
# 5. 同页面同字段重复执行幂等
# ---------------------------------------------------------------------------
def test_same_page_same_field_idempotent(store):
    pg = _page(1, [_b("指挥 张国勇", 0.86)])
    o1 = O.produce(store, _ocr(pages=[pg]), now="2026-12-17T09:00:00")
    assert o1.created == 1
    o2 = O.produce(store, _ocr(pages=[pg]), now="2026-12-17T09:00:00")
    assert o2.created == 0
    assert o2.idempotent_skipped == 1
    assert store.count_claims() == 1


# ---------------------------------------------------------------------------
# 6. 同一字段在不同页面出现保留独立 Claim
# ---------------------------------------------------------------------------
def test_same_field_across_pages_independent(store):
    p1 = _page(1, [_b("男高音 薛皓垠", 0.81)])
    p2 = _page(2, [_b("男高音 薛皓垠", 0.91)])
    res = O.produce(store, _ocr(pages=[p1, p2]), now="2026-12-17T09:00:00")
    assert res.created == 2  # 两页各一条，独立
    assert store.count_claims() == 2
    # 两个 Claim 的 discovery_id 不同（页面身份不同）
    rows = store._conn.execute(
        "SELECT discovery_id FROM evidence_claims ORDER BY discovery_id").fetchall()
    assert rows[0][0] != rows[1][0]


# ---------------------------------------------------------------------------
# 7. 图片内容变化形成独立证据版本
# ---------------------------------------------------------------------------
def test_image_content_change_is_isolated_version(store):
    # 页1 两条不同图片内容快照（模拟图片/OCR 变化），通过 images[].content_hash 传递
    snap1 = _page(1, [_b("交响组曲《飞天》曲目", 0.90)],
                  page_type=O.PT_PROGRAM_SHEET)
    res1 = O.produce(store, _ocr(pages=[snap1],
                                 images=[_img(1, content_hash="HASH_A")]),
                     now="2026-12-17T09:00:00")
    assert res1.created == 1

    snap2 = _page(1, [_b("交响组曲《飞天》曲目", 0.90)],
                  page_type=O.PT_PROGRAM_SHEET)
    res2 = O.produce(store, _ocr(pages=[snap2],
                                 images=[_img(1, content_hash="HASH_B")]),
                     now="2026-12-17T09:10:00")
    # 内容（含图指纹 image_content_hash）变化 => 新版本 => 新 Claim；旧 Claim 保留
    assert res2.created == 1
    assert store.count_claims() == 2
    vers = store._conn.execute(
        "SELECT DISTINCT version_no FROM evidence_claims ORDER BY version_no").fetchall()
    assert [v[0] for v in vers] == [1, 2]  # 两个版本并存（版本隔离）


# ---------------------------------------------------------------------------
# 8. 跨页关联不覆盖/不合并原始 Claim
# ---------------------------------------------------------------------------
def test_cross_page_metadata_no_merge(store):
    p1 = _page(1, [_b("男高音 薛皓垠", 0.81)])
    p2 = _page(2, [_b("男高音 薛皓垠", 0.91)])
    res = O.produce(store, _ocr(pages=[p1, p2]), now="2026-12-17T09:00:00")
    assert res.created == 2
    # 每条 Claim 仍是独立（未被合并）；claim_id 按 discovery_id(页面) 区分
    rows = store._conn.execute(
        "SELECT claim_id, discovery_id, object_json FROM evidence_claims").fetchall()
    cids = {r[0] for r in rows}
    disc_ids = {r[1] for r in rows}
    assert len(cids) == 2          # 两条独立 Claim
    assert len(disc_ids) == 2      # 分属两个页面 discovery
    objs = [json.loads(r[2]) for r in rows]
    # 跨页元信息只列"其它页"（含自身页），供交叉核验；不合并/不覆盖原始 Claim
    for d in objs:
        assert d["cross_page"] is True
        assert d["cross_page_pages"] == ([2] if d["page"] == 1 else [1])


# ---------------------------------------------------------------------------
# 9. 不调用 P3 Assessment；10. 不产生 VERIFIED / CONFIRMED
# ---------------------------------------------------------------------------
def test_no_p3_assessment_no_verified(store):
    pg = _page(1, [_b("指挥 张国勇", 0.90), _b("《安魂曲》作品48", 0.92)])
    O.produce(store, _ocr(pages=[pg]), now="2026-12-17T09:00:00")
    # 只写了 evidence_claims，无 P3 fact_assessments 表/行
    tables = [r[0] for r in store._conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    assert "fact_assessments" not in tables
    assert "confirmation_rules" not in tables
    rows = store._conn.execute(
        "SELECT object_json FROM evidence_claims").fetchall()
    for (obj,) in rows:
        d = json.loads(obj)
        assert d["manual_confirmed"] is False
        assert "VERIFIED" not in json.dumps(d, ensure_ascii=False)
        assert "CONFIRMED" not in d["raw_text"].upper()


# ---------------------------------------------------------------------------
# 10b. now（first_seen 出处）须显式提供：拒绝发明看似合理的观察时间
# ---------------------------------------------------------------------------
def test_produce_requires_explicit_now(store):
    pg = _page(1, [_b("指挥 张国勇", 0.90)], page_type=O.PT_PROGRAM_SHEET)
    res = O.produce(store, _ocr(pages=[pg]))  # now=None
    assert res.errors == ["`now` (ISO observed_at) is required (first_seen provenance)"]
    assert store.count_claims() == 0


# ---------------------------------------------------------------------------
# 11. 无 OCR 可选依赖：本模块不加载 OCR（不报需 OCR）；试点 OCR 缺依赖显式报错
# ---------------------------------------------------------------------------
def test_claim_producer_does_not_require_ocr_dependency():
    src = open(os.path.join(os.path.dirname(__file__), "..",
                            "..", "..", "chordins_core", "sources", "snpac_ocr.py"),
               encoding="utf-8").read()
    # 只检查 import 语句层面：本模块不 import 任何 OCR 引擎（常量里只是字符串名）
    import re
    for pat in (r"^import rapidocr", r"^from rapidocr", r"^import onnxruntime",
                r"^from onnxruntime", r"^import PIL", r"^from PIL"):
        assert not re.search(pat, src, re.M), f"{pat} present"


def test_pilot_ocr_missing_dep_raises_systemexit(monkeypatch):
    """试点 OCR 引擎（snpac_ocr_pilot._require_ocr）缺依赖时显式 SystemExit。"""
    import scripts.m7.xian.snpac_ocr_pilot as pilot

    def boom(*_a, **_k):
        raise ImportError("No module named 'rapidocr_onnxruntime'")
    monkeypatch.setattr("builtins.__import__", boom)
    with pytest.raises(SystemExit) as ei:
        pilot._require_ocr()
    assert "OCR 依赖未安装" in str(ei.value)


# ---------------------------------------------------------------------------
# 12. 默认 Runner 路径不加载 OCR、不下载图片、不写 Claim
# ---------------------------------------------------------------------------
def test_snpac_default_path_does_not_import_ocr_producer():
    # 默认来源模块 s是比较.snpac.py 不依赖 snpac_ocr（旁路隔离，不进默认 Runner）
    import chordins_core.sources.snpac as snpac
    assert "snpac_ocr" not in snpac.__dict__


def test_produce_requires_explicit_call_not_auto(store):
    # 单页但只有无关块 -> 不自动写任何 Claim（不产字段）
    pg = _page(1, [_b("XSO", 0.68), _b("2027", 0.80)])  # 无谓词关键词
    res = O.produce(store, _ocr(pages=[pg]), now="2026-12-17T09:00:00")
    assert res.created == 0
    assert store.count_claims() == 0


# ---------------------------------------------------------------------------
# CLI 冒烟：dry-run 统计 + 需要显式参数
# ---------------------------------------------------------------------------
def test_cli_requires_explicit_args():
    from scripts.m7.xian.snpac_ocr_claim import build_parser
    ap = build_parser()
    # 缺 command -> 参数错误
    with pytest.raises(SystemExit):
        ap.parse_args([])


def test_cli_dry_run(tmp_path):
    import scripts.m7.xian.snpac_ocr_claim as cli
    pg = _page(1, [_b("指挥 张国勇", 0.90)])
    ocr = _ocr(pages=[pg])
    jf = tmp_path / "ocr.json"
    jf.write_text(json.dumps(ocr, ensure_ascii=False), encoding="utf-8")
    db = tmp_path / "ev.db"
    rc = cli.main(["importer", "--program", "6235", "--json", str(jf),
                   "--db", str(db), "--dry-run"])
    assert rc == 0
    assert not db.exists()  # dry-run 不写库
