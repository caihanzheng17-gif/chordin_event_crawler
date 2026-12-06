# -*- coding: utf-8 -*-
"""Phase 2 H1-V2 A2' — normalized-equality program dedup (offline).

A2' collapses ONLY full program segments that are equal after normalization,
where normalization = fold consecutive whitespace to a single space + strip +
map middle-dot glyph variants (• U+2022 / ・ U+30FB / ∙ U+2219) to · U+00B7
(候选 B: whitespace is collapsed, never deleted).

Mandatory scenarios covered (see the H1-V2 A2' request, §三):
  1. 翩跹琴舞 middle-dot glyph difference collapses.
  2. leading/trailing + consecutive whitespace normalization.
  3. spaced vs non-spaced distinct text must stay 2 segments.
  4. `K. 492` vs `K.492` must stay 2 segments.
  5. performer-info spacing difference must stay 2 segments.
  6. partially-overlapping segments each with unique real tracks must stay 2.
  7. a true substring relation must NOT trigger a merge.
  8. different order must NOT merge.
  9. legitimate duplicated movements must not be dropped for local text match.
  10. final `_program` output keeps the FIRST segment's original display text.
  11. A1/C1 existing behavior does not regress.

Tests distinguish the `_norm` independent property from the real
`_clean -> _norm` production call path (`szyyt._program`).
"""
import re

from chordins_core.sources import szyyt


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _norm(s: str) -> str:
    """Reference implementation of candidate-B normalization (mirrors
    sources/szyyt.py::_norm; used only to cross-check the production one)."""
    _BULLET = {ord("•"): "·", ord("・"): "·", ord("∙"): "·"}
    return re.sub(r"\s+", " ", s).strip().translate(_BULLET)


def _prog(block_text: str) -> str:
    """Single program block bounded by </div> so _program's look-ahead
    captures exactly the given body."""
    return szyyt._program(f"演出曲目：</strong>{block_text}</div>") or ""


def _dual(*blocks: str) -> str:
    """Two or more independent program blocks (mimics dual-tab / multiple
    `演出曲目：</strong>…</div>` captures)."""
    return "".join(f"演出曲目：</strong>{b}</div>" for b in blocks)


# ---------------------------------------------------------------------------
# A. `_norm` independent properties (候选 B semantics)
# ---------------------------------------------------------------------------

def test_norm_collapses_consecutive_whitespace_and_strips():
    assert szyyt._norm("曼·法雅   火祭舞\n中场休息  ") == "曼·法雅 火祭舞 中场休息"
    # whitespace must be FOLDED, not deleted
    assert " " in szyyt._norm("曲目A 曲目B")


def test_norm_collapses_not_deletes_whitespace():
    # 候选 B: whitespace is never deleted — a real space survives.
    assert _norm("柴可夫斯基 天鹅湖") == "柴可夫斯基 天鹅湖"
    _b = {ord("•"): "·", ord("・"): "·", ord("∙"): "·"}
    assert re.sub(r"\s+", " ", "柴可夫斯基 天鹅湖").strip().translate(_b) != "柴可夫斯基天鹅湖"


def test_norm_maps_middle_dot_glyphs():
    for glyph in ("•", "・", "∙"):
        assert szyyt._norm(f"肖{glyph}邦") == "肖·邦"


def test_norm_eq_dists_second_space_differs():
    # spaced vs non-spaced are NOT normalized-equal (候选 B preserves the space)
    assert not szyyt._norm_eq("柴可夫斯基 天鹅湖", "柴可夫斯基天鹅湖")
    assert not szyyt._norm_eq("K. 492", "K.492")


# ---------------------------------------------------------------------------
# B. production path: `_clean` -> `_norm` inside `szyyt._program`
# ---------------------------------------------------------------------------

def test_prog_pianxian_middle_dot_collapses():
    # 翩跹琴舞: two copies differ only by `·` vs `•` -> collapse to one
    prog = _prog("曼·法雅 火祭舞 法雅·三角帽 希曼诺夫斯基：第一钢琴奏鸣曲")
    dual = _dual(
        "曼·法雅 火祭舞 法雅·三角帽 希曼诺夫斯基：第一钢琴奏鸣曲",
        "曼•法雅 火祭舞 法雅•三角帽 希曼诺夫斯基：第一钢琴奏鸣曲",
    )
    result = szyyt._program(dual) or ""
    # collapsed to a single full segment (no ； separator)
    assert result.count("；") == 0
    assert result == prog


def test_prog_consecutive_whitespace_variants_collapse():
    # same content, different internal whitespace / leading-trailing -> 1 segment
    dual = _dual("莫扎特：《费加罗的婚礼》序曲  K.492  ",
                 "  莫扎特：《费加罗的婚礼》序曲 K.492")
    result = szyyt._program(dual) or ""
    assert result.count("；") == 0
    assert "费加罗的婚礼" in result


def test_prog_spaced_vs_unspaced_stay_two():
    # spaces distinguish content -> both segments must survive (no whitespace delete)
    dual = _dual("柴可夫斯基 天鹅湖", "柴可夫斯基天鹅湖")
    result = szyyt._program(dual) or ""
    assert result.count("；") == 1
    assert "柴可夫斯基 天鹅湖" in result
    assert "柴可夫斯基天鹅湖" in result


def test_prog_k492_spacing_stays_two():
    dual = _dual("莫扎特：A大调第二十三钢琴协奏曲，K. 492",
                 "莫扎特：A大调第二十三钢琴协奏曲，K.492")
    result = szyyt._program(dual) or ""
    assert result.count("；") == 1
    assert "K. 492" in result
    assert "K.492" in result


def test_prog_performer_spacing_stays_two():
    dual = _dual("钢琴 王羽佳", "钢琴王羽佳")
    result = szyyt._program(dual) or ""
    assert result.count("；") == 1
    assert "钢琴 王羽佳" in result
    assert "钢琴王羽佳" in result


def test_prog_partial_overlap_unique_tracks_preserved():
    # partial overlap, each with unique real track -> BOTH survive
    p1 = "贝多芬：《第五交响曲》Op.67 勃拉姆斯：《第一交响曲》"
    p2 = "勃拉姆斯：《第一交响曲》 马勒：《第五交响曲》"
    result = szyyt._program(_dual(p1, p2)) or ""
    assert result.count("；") == 1
    assert "贝多芬" in result and "马勒" in result
    assert "勃拉姆斯" in result


def test_prog_true_substring_not_merged():
    # blk2 is a strict substring of blk1 but carries distinct content -> both kept
    blk1 = "莫扎特：费加罗序曲 K.492 贝多芬：第五交响曲 Op.67"
    blk2 = "莫扎特：费加罗序曲 K.492"
    result = szyyt._program(_dual(blk1, blk2)) or ""
    assert "贝多芬" in result          # unique content of the long block preserved
    assert result.count("费加罗序曲") == 2


def test_prog_different_order_not_merged():
    r = szyyt._program(_dual("莫扎特《魔笛》 门德尔松《苏格兰》",
                             "门德尔松《苏格兰》 莫扎特《魔笛》")) or ""
    assert r.count("；") == 1


def test_prog_legitimate_duplicated_movement_not_dropped_for_local_match():
    # A legitimate repeated movement (e.g. same piece listed in two distinct
    # longer programs) must not be dropped merely because a local substring is
    # shared; distinct full segments stay.
    p1 = "拉威尔：波莱罗 德彪西：《大海》Ⅰ. 在海上"
    p2 = "德彪西：《大海》Ⅰ. 在海上 拉威尔：帕凡舞曲"
    r = szyyt._program(_dual(p1, p2)) or ""
    assert "波莱罗" in r and "帕凡舞曲" in r
    assert r.count("德彪西") == 2


def test_prog_keeps_first_segment_original_display_text():
    # After collapse, output must be the FIRST segment's original text as it
    # entered the dedup (post-_clean), NOT a normalized rewrite.  _clean already
    # folds internal whitespace to single spaces, so the surviving segment keeps
    # its literal characters (canonical `·`, no bullet-glyph rewriting is written
    # back into `lines` — we append `text`, never `_norm(text)`).
    first = "曼·法雅 火祭舞 中场休息"      # canonical · is the surviving display form
    second = "曼•法雅 火祭舞 中场休息"     # bullet-different twin must be dropped
    result = szyyt._program(_dual(first, second)) or ""
    assert result == first                     # first display text kept verbatim
    assert result.count("；") == 0
    assert "•" not in result                   # normalized glyph never written back


# ---------------------------------------------------------------------------
# C. A1 / C1 no-regression
# ---------------------------------------------------------------------------

def test_a1_placeholder_variants_still_removed():
    prog = _prog("萧邦：降E大调华丽辉煌圆舞曲 Op.18 （曲目以现场演出为准）")
    assert "曲目以现场演出为准" not in prog
    assert "Op.18" in prog


def test_c1_registered_schiff_promo_still_removed():
    promo = "享誉世界的钢琴家、指挥家、教育家和学术名家 携手世界上历史最悠久的交响乐团之一"
    html = (
        "演出曲目：</strong>莫扎特：《费加罗的婚礼》序曲，K.492 舒曼：d小调第四交响曲，Op.120 "
        f"{promo}</div>"
        "演出曲目：</strong>莫扎特：《费加罗的婚礼》序曲，K.492 舒曼：d小调第四交响曲，Op.120</div>"
    )
    prog = szyyt._program(html)
    assert "享誉世界" not in prog
    assert "费加罗的婚礼" in prog
