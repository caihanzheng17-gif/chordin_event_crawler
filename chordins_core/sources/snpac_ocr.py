"""SnPAC OCR → P2 候选 Evidence Claim 生产者（最小实现，旁路）。

把 SnPAC OCR 试点生成的结构化结果（``._snpac_ocr_pilot/out/{pid}.json`` 形状）
映射为 P2 ``evidence_claims.db`` 中的**候选** Evidence Claim。本阶段只打通：

    OCR 结构化结果 → OCR 候选字段 → EvidenceStore.add_claim()

不重新实现 OCR 引擎、不下载图片、不接入 Event 主链、不自动事实确认。

架构边界（DP Task）：
  * 复用既有 ``EvidenceStore``（``evidence_claims.db``），零新增 DB/基础设施。
  * ``object_json.manual_confirmed`` **恒为 false**。
  * **不进入** P6-B 自动 Assessment 路径，**不调用** ``FactAssessmentStore.assess``，
    不产生 P3 VERIFIED / CONFIRMED。
  * 不参与 ``classify``、不判 CLASSICAL；不改 Event/推荐/M4/current_run；不改 Frozen Core。
  * 旁路模块：不被 SnPAC 默认 Runner / Adapter / Registry 调用（按需显式触发）。

页面级身份（沿用既有 P2 确定性机制，不改 P2 全局语义）：
  * P2 ``claim_id = sha1(source|discovery_id|version_no|predicate|subject_uri)`` 不含
    object_json 内容。为满足"同页面同字段幂等 + 跨页独立 + 字段内容独立"，按如下分配：
      - ``source``          = "snpac_ocr"（本模块固定）
      - ``discovery_id``    = f"snpac-ocr:<program_id>:page:<page_idx>"（页面身份）
      - ``version_no``      = ``record_discovery`` 按页内容（image_content_hash + 该页
        原始 OCR 块）指纹得到 —— 图片/OCR 内容变化 => 新版本 => 旧版本 Claim 保留、新版本
        独立（图片变化版本隔离）。
      - ``predicate``       = 字段类型（ocr_repertoire_zh / _en / ocr_performer /
        ocr_conductor / ocr_note）
      - ``subject_uri``     = f"program:snpac:<program_id>:field:<predicate>:<sha1(entry_key)>"
        —— entry_key = 该字段块的原文，使同页多个同谓词不同内容 -> 不同 subject_uri ->
        不同 claim_id（不互相覆盖）。
  * 幂等：重跑同页面同字段同内容 -> 同 claim_id -> ``add_claim`` 返回 created=False
    （跳过），不重复写入。
  * 跨页只作为 ``cross_page`` 交叉核验元信息加入 object_json，**不合并/不覆盖**原始 Claim。

页面分级（沿用人工核验结论）：
  * program_sheet / intro_text：证据优先（产候选）。
  * poster / role_card：保留候选（低采信/高风险），带 page_type 标记，**不自动确认**。
  * decorative：**排除**，不生成字段 Claim。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from chordins_core.pipeline import evidence_claim as _E

SOURCE = "snpac_ocr"
PROGRAM_SCHEME = "snpac"

# P2 候选谓词（OCR 专属，显式与 Event 层/discovery 层谓词隔离）
PRED_REPERTOIRE_ZH = "ocr_repertoire_zh"
PRED_REPERTOIRE_EN = "ocr_repertoire_en"
PRED_PERFORMER = "ocr_performer"
PRED_CONDUCTOR = "ocr_conductor"
PRED_NOTE = "ocr_note"
OCR_PREDICATES = (PRED_REPERTOIRE_ZH, PRED_REPERTOIRE_EN, PRED_PERFORMER,
                  PRED_CONDUCTOR, PRED_NOTE)

# 页面类型
PT_PROGRAM_SHEET = "program_sheet"
PT_INTRO_TEXT = "intro_text"
PT_POSTER = "poster"
PT_ROLE_CARD = "role_card"
PT_DECORATIVE = "decorative"

# 排除型页面：decorative 不生成字段 Claim
EXCLUDED_PAGE_TYPES = (PT_DECORATIVE,)

ENGINE = "rapidocr-onnxruntime"

# ---- 小型关键词规则（用于最小谓词/页面类型启发式） -------------------------
_CONDUCTOR_ZH = ("指挥", "执棒", "音乐总监", "常任指挥")
_CONDUCTOR_EN = ("conductor", "music director")
_ROLE_ZH = ("女高音", "男高音", "女中音", "男中音", "低男中音", "唢呐", "小号",
            "演奏家", "小提琴", "大提琴", "钢琴家", "歌唱家", "独唱", "独奏")
_ROLE_EN = ("soprano", "tenor", "mezzo", "baritone", "bass", "suona", "trumpet",
            "pianist", "violin", "cello")
_REP_ZH_MARK = ("《", "选自", "作品", "乐章", "曲目", "歌剧", "交响曲", "协奏曲", "组曲")
_REP_EN_MARK = ("op.", "opus", "symphony", "concerto", "suite", "movement", "no. ", " in ",
                "from ", "intermezzo", "aria")
_SHEET_MARK = ("曲目单", "曲目", "乐章", "作品", "中场休息", "intermission", "programme",
               "program")
_INTRO_MARK = ("本场", "音乐季", "执棒", "带来", "呈现", "由")

_CHINESE_RE = re.compile(r"[\u4e00-\u9fff]")


# ---------------------------------------------------------------------------
# 页面类型启发式（最小、确定性、可测）
# ---------------------------------------------------------------------------
def _block_text(block: dict) -> str:
    return (block.get("text") or "").strip()


def _block_score(block: dict) -> float:
    s = block.get("score")
    try:
        return float(s)
    except (TypeError, ValueError):
        return 0.0


def page_type_for_blocks(blocks: List[dict]) -> str:
    """判别一页的页面类型（program_sheet / intro_text / poster / role_card / decorative）。

    启发式、确定性、可单测；不追求语义完美，只保证 decorative 能可靠排除、并给
    role_card/poster 打上低采信标记。调用方可覆盖。
    """
    texts = [_block_text(b) for b in blocks]
    nonempty = [t for t in texts if t]
    if not nonempty:
        return PT_DECORATIVE
    joined = "".join(nonempty)
    total_len = len(joined)
    block_count = len(blocks)
    mean_score = (sum(_block_score(b) for b in blocks) / block_count
                  if block_count else 0.0)

    low_conf = [t for b, t in zip(blocks, texts)
                if t and _block_score(b) < 0.60]
    zhong = len(_CHINESE_RE.findall(joined))

    # 1) 曲目单页：出现曲目/乐章/作品标记，并有足够中文（核心曲目证据页）
    if any(m in joined.lower() for m in _SHEET_MARK) and zhong >= 6:
        return PT_PROGRAM_SHEET
    # 2) 简介/说明正文：长文本、中文占比高、非角色卡
    if total_len >= 120 and zhong >= 60 and block_count <= 12:
        return PT_INTRO_TEXT
    # 3) 角色卡：短块、含角色标识
    if any(any(m in t for m in (_ROLE_ZH + _ROLE_EN + _CONDUCTOR_ZH +
                                _CONDUCTOR_EN)) for t in texts):
        return PT_ROLE_CARD
    # 4) 海报封面：短文本为主、低置信块多
    if block_count > 4 and len(low_conf) >= 2:
        return PT_POSTER
    # 5) 兜底：内容过少或乱码 -> 装饰性
    if block_count <= 3 and total_len < 20:
        return PT_DECORATIVE
    return PT_POSTER


# ---------------------------------------------------------------------------
# 字段候选提取（最小谓词启发式）
# ---------------------------------------------------------------------------
def _predict_predicate(text: str, page_type: str) -> Optional[str]:
    """给一个文本块猜一个最小谓词；无法归类则 None（不改写原文）。

    不参与语义"确认"，只把块按其形态归到候选谓词；page_type 为 role_card/poster 时
    仅标记低采信（仍产候选）。decorative 页在调用处已被排除。
    """
    t = text.strip()
    if not t or len(t) < 2:
        return None
    tl = t.lower()
    # 指挥
    if any(m in t for m in _CONDUCTOR_ZH) or any(m in tl for m in _CONDUCTOR_EN):
        return PRED_CONDUCTOR
    # 角色/演出者
    if any(m in t for m in _ROLE_ZH) or any(m in tl for m in _ROLE_EN):
        return PRED_PERFORMER
    # 曲目（优先中文，其次英文）
    if any(m in t for m in _REP_ZH_MARK):
        return PRED_REPERTOIRE_ZH
    if any(m in tl for m in _REP_EN_MARK):
        return PRED_REPERTOIRE_EN
    # 正文长句 -> note
    if page_type == PT_INTRO_TEXT and len(t) >= 24 and _CHINESE_RE.search(t):
        return PRED_NOTE
    return None


@dataclass
class FieldCandidate:
    """一页里被归类的一个候选字段（原始证据，未确认）。"""
    predicate: str
    raw_text: str
    score: float
    entry_key: str            # 字段内容身份（用于 subject_uri，保持同页多值独立）


def extract_field_candidates(page: dict) -> List[FieldCandidate]:
    """把一页 OCR 块归为候选字段列表（忽略无法归类的块）。

    不产字段 Claim 的例外由调用方（page_type == decorative）处理。
    """
    page_type = page.get("page_type") or page_type_for_blocks(page.get("blocks") or [])
    out: List[FieldCandidate] = []
    for b in page.get("blocks") or []:
        text = _block_text(b)
        pred = _predict_predicate(text, page_type)
        if not pred:
            continue
        out.append(FieldCandidate(
            predicate=pred, raw_text=text, score=_block_score(b),
            entry_key=text))
    return out


# ---------------------------------------------------------------------------
# P2 身份构造（沿用既有 claim_id 语义，页面级出处由 discovery_id + subject_uri 承载）
# ---------------------------------------------------------------------------
def page_discovery_id(program_id, page_idx: int) -> str:
    return f"snpac-ocr:{program_id}:page:{page_idx}"


def page_content(img_hash: str, blocks: List[dict]) -> str:
    """页级内容指纹（供 record_discovery 版本判断）：图指纹 + 该页原始 OCR 块。

    图片/OCR 文本变化 => 内容变化 => 新版本号 => 旧版本 Claim 保留（版本隔离）。
    """
    parts = [img_hash or ""]
    for b in blocks:
        parts.append(f"{_block_text(b)}\x1f{_block_score(b):.4f}")
    return "\x1e".join(parts)


def entry_hash(entry_key: str) -> str:
    return hashlib.sha1((entry_key or "").encode("utf-8")).hexdigest()


def field_subject_uri(program_id: int, predicate: str, entry_key: str) -> str:
    """字段主体 URI：节目 + 谓词 + 字段内容指纹。

    使同页多个同谓词不同内容 -> 不同 subject_uri -> 不同 claim_id（不互相覆盖）。
    """
    return (f"program:{PROGRAM_SCHEME}:{program_id}:field:{predicate}:"
            f"{entry_hash(entry_key)}")


def claim_kwargs(program_id: int, discovery_id: str, version_no: int,
                 cand: FieldCandidate, *, page_idx: int, page_type: str,
                 evidence_img_url: str, image_content_hash: str,
                 cross_page: List[str], first_seen: str) -> dict:
    """构造 P2 add_claim 参数字典。``manual_confirmed`` 恒 false。"""
    obj = {
        "kind": "ocr",
        "engine": ENGINE,
        "program_id": program_id,
        "page": page_idx,
        "page_type": page_type,
        "raw_text": cand.raw_text,
        "score": cand.score,
        "evidence_img_url": evidence_img_url,
        "image_content_hash": image_content_hash,
        "cross_page": bool(cross_page),
        "cross_page_pages": cross_page,
        "manual_confirmed": False,
    }
    return {
        "source": SOURCE,
        "discovery_id": discovery_id,
        "version_no": version_no,
        "predicate": cand.predicate,
        "subject_uri": field_subject_uri(program_id, cand.predicate, cand.entry_key),
        "object_json": json.dumps(obj, ensure_ascii=False),
        "independence": _E.INDEPENDENT,
        "first_seen": first_seen,
    }


# ---------------------------------------------------------------------------
# 批处理结果
# ---------------------------------------------------------------------------
@dataclass
class BatchResult:
    created: int = 0
    idempotent_skipped: int = 0
    excluded: int = 0
    errors: List[str] = field(default_factory=list)
    pages: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 主入口：OCR 结构化结果 -> P2 候选 Claim
# ---------------------------------------------------------------------------
def produce(store: "_E.EvidenceStore", ocr_json: dict,
            img_dir: Optional[str] = None, now: Optional[str] = None) -> BatchResult:
    """把一档节目的 OCR 结构化结果写入候选 Claims。

    ``ocr_json`` 形状与 ``._snpac_ocr_pilot/out/{pid}.json`` 一致：
      program_id / program_code / name / official_detail / cnName / smallCategory /
      images[] (idx,url,file,..) / ocr_pages[] (page,file,dims,blocks[]).
    ``img_dir`` 指向本地图片目录（如 ._snpac_ocr_pilot/img），用于在输入缺少
    ``image_content_hash`` 时按图片字节计算指纹；缺省时退化为按图片 URL 稳定哈希。
    ``now`` ISO 时间戳（亦用于 first_seen）；**必须显式提供**（P2 语义：不自行发明
    看似合理的观察时间）。

    返回 ``BatchResult``（created / idempotent_skipped / excluded / errors / pages）。

    边界：只写 P2 claims；不调用 P3 assessment；不写 Event/M4。
    """
    result = BatchResult()
    program_id = ocr_json.get("program_id")
    if program_id is None:
        result.errors.append("missing program_id")
        return result
    if not now:
        result.errors.append("`now` (ISO observed_at) is required (first_seen provenance)")
        return result
    images = {im.get("idx"): im for im in (ocr_json.get("images") or [])}

    for page in ocr_json.get("ocr_pages") or []:
        page_idx = page.get("page")
        img = images.get(page_idx) or {}
        blocks = page.get("blocks") or []
        page_type = page.get("page_type") or page_type_for_blocks(blocks)
        # 图片指纹：优先输入自带 -> 本地图片字节 -> 图片 URL 稳定哈希
        img_hash = img.get("content_hash") or _resolve_img_hash(img, img_dir, program_id)
        evidence_img_url = img.get("url") or ""
        page_uri = page_discovery_id(program_id, page_idx)
        result.pages.append(page_uri)

        # decorative 页排除，不产字段 Claim
        if page_type in EXCLUDED_PAGE_TYPES:
            result.excluded += 1
            continue

        cands = extract_field_candidates(page)
        if not cands:
            # 有页但无归类字段：不产 Claim，也不记为错误
            continue
        # 跨页关联元信息：同一字段(内容)在其它页面也出现 -> 供交叉核验，不合并
        cross_pages = _cross_page_map(ocr_json, cands, page_idx)
        # 记录 discovery 版本（content 含图指纹+页 OCR -> 版本隔离）
        _ident, version_no, _vc = store.record_discovery(
            source=SOURCE, discovery_id=page_uri,
            canonical_url=evidence_img_url or page_uri,
            content=page_content(img_hash, blocks), observed_at=now,
            note=f"ocr page {page_idx} of program {program_id}",
        )
        claims = [
            claim_kwargs(
                program_id, page_uri, version_no, c, page_idx=page_idx,
                page_type=page_type, evidence_img_url=evidence_img_url,
                image_content_hash=img_hash, cross_page=cross_pages.get(c.entry_key, []),
                first_seen=now,
            )
            for c in cands
        ]
        for cid, created in store.add_claim_batch(claims):
            if created:
                result.created += 1
            else:
                result.idempotent_skipped += 1
    return result


def _resolve_img_hash(img: dict, img_dir: Optional[str], program_id) -> str:
    """图片内容指纹解析顺序：输入自带 content_hash -> 本地图片字节 -> URL 稳定哈希。"""
    local = _local_img_abspath(img, img_dir, program_id)
    if local and os.path.exists(local):
        try:
            with open(local, "rb") as f:
                return hashlib.sha1(f.read()).hexdigest()
        except OSError:
            pass
    # 退化为稳定 URL 哈希（内容不可知，但版本隔离仍以 record_discovery 页内容为准）
    return hashlib.sha1((img.get("url") or "").encode("utf-8")).hexdigest()


def _local_img_abspath(img: dict, img_dir: Optional[str], program_id) -> Optional[str]:
    fname = img.get("file")
    if not fname or not img_dir:
        return None
    return os.path.join(img_dir, str(program_id), fname)


def _cross_page_map(ocr_json: dict, cands: List[FieldCandidate],
                    self_page_idx: int) -> Dict[str, List[str]]:
    """页间交叉核验元信息：某字段内容在其它哪些页出现（仅元信息，不合并/不覆盖）。"""
    # 收集各页归类字段（内容 -> 页）
    buckets: Dict[str, Dict[str, List[int]]] = {}  # entry_key -> predicate -> pages
    for pg in ocr_json.get("ocr_pages") or []:
        if pg.get("page") == self_page_idx:
            continue
        pts = pg.get("page_type") or page_type_for_blocks(pg.get("blocks") or [])
        for b in pg.get("blocks") or []:
            text = _block_text(b)
            pred = _predict_predicate(text, pts)
            if not pred:
                continue
            buckets.setdefault(text, {}).setdefault(pred, []).append(pg.get("page"))
    out: Dict[str, List[str]] = {}
    for c in cands:
        pages = buckets.get(c.entry_key, {}).get(c.predicate, [])
        out[c.entry_key] = sorted(int(p) for p in set(pages))
    return out
