"""Phase 2 H1-C1 — A1 placeholder + C1 registered-promo cleanup (offline).

Covers the mandatory scenarios from the H1-C1 minimal production request:
  A1: every observed "曲目…为准" placeholder variant is dropped, incl. the
      现场 / 当日 / 与顺序 wordings, a leading 注：, and a trailing ！; real
      program lines and opus numbers must be preserved (esp. 作品21).
  C1: the single registered Schiff promotional sentence (with the space that
      appears in the S6 data) is dropped exactly; the 12-25 Vienna promo
      (NOT registered) must survive; dual-tab duplicated program blocks must
      stay (A2' dedup is explicitly out of scope).

Fully offline: synthetic `_program` inputs only, no network, no fixtures, no
durable data, no rebuild.
"""
from chordins_core.sources import szyyt


# ---------------------------------------------------------------------------
# A1 — placeholder variants are dropped; real program / opus preserved
# ---------------------------------------------------------------------------

def _prog(block_text: str) -> str:
    # Small helper: a single program block bounded by </div> so _program's
    # look-ahead captures exactly the given body.
    return szyyt._program(f"演出曲目：</strong>{block_text}</div>") or ""


def test_a1_removes_shichang_placeholder():
    prog = _prog("莫扎特：A大调第二十三钢琴协奏曲，K.488 （曲目以现场演出为准）")
    assert "曲目以现场演出为准" not in prog
    assert "莫扎特：A大调第二十三钢琴协奏曲，K.488" in prog


def test_a1_removes_yushunxu_placeholder_with_exclamation():
    prog = _prog("贝多芬：C大调第一交响曲，作品21 曲目与顺序以当日演出为准！")
    assert "曲目与顺序以当日演出为准" not in prog
    assert "作品21" in prog


def test_a1_removes_zhu_colon_placeholder():
    prog = _prog("《我的太阳》 注：曲目与顺序以当日演出为准！")
    assert "注：曲目与顺序以当日演出为准" not in prog
    assert "《我的太阳》" in prog


def test_a1_removes_all_five_observed_variants():
    variants = [
        "曲目以现场演出为准",
        "（曲目以现场演出为准）",
        "曲目与顺序以当日演出为准",
        "曲目与顺序以当日演出为准！",
        "注：曲目与顺序以当日演出为准！",
    ]
    for v in variants:
        prog = _prog(f"舒曼：d小调第四交响曲，Op.120 {v}")
        assert v not in prog, f"placeholder not removed: {v!r}"
        assert "舒曼：d小调第四交响曲，Op.120" in prog


def test_a1_preserves_opus_number_21():
    prog = _prog("贝多芬：C大调第一交响曲，作品21")
    assert prog == "贝多芬：C大调第一交响曲，作品21"


def test_a1_placeholder_only_block_is_none():
    # A block reduced to only a placeholder must not be kept as a program item.
    html = "演出曲目：</strong><br />（曲目以现场演出为准）"
    assert szyyt._program(html) is None


# ---------------------------------------------------------------------------
# C1 — registered Schiff promo removed exactly; unregistered Vienna promo kept
# ---------------------------------------------------------------------------

SCHIFF_PROMO = "享誉世界的钢琴家、指挥家、教育家和学术名家 携手世界上历史最悠久的交响乐团之一"
VIENNA_PROMO = "荟萃奥地利交响乐团精英倾力组建 当华丽咏叹调遇上多瑙河畔的圆舞曲 共赴一场维也纳式的辞旧迎新"


def test_c1_registered_schiff_promo_removed():
    # Mimic the S6 Schiff program: two duplicated blocks, promo between them.
    # After the registered promo is dropped, the two halves become byte-identical
    # and the PRE-EXISTING byte-exact dedup (`text not in lines`) collapses them
    # to one clean program (no A2' substring-dedup was added).
    html = (
        "演出曲目：</strong>莫扎特：《费加罗的婚礼》序曲，K.492 舒曼：d小调第四交响曲，Op.120 "
        f"{SCHIFF_PROMO}</div>"
        "演出曲目：</strong>莫扎特：《费加罗的婚礼》序曲，K.492 舒曼：d小调第四交响曲，Op.120"
        "</div>"
    )
    prog = szyyt._program(html)
    assert "享誉世界" not in prog
    assert "携手世界上历史最悠久的交响乐团" not in prog
    # real program preserved; duplicate halves byte-collapse to a single clean line
    assert "费加罗的婚礼" in prog
    assert "舒曼：d小调第四交响曲，Op.120" in prog


def test_c1_unregistered_vienna_promo_preserved():
    # The 12-25 Vienna promo is NOT a registered C1 target -> must survive.
    html = (
        "演出曲目：</strong>施多尔茨：维也纳的问候进行曲 "
        f"{VIENNA_PROMO}</div>"
        "演出曲目：</strong>施多尔茨：维也纳的问候进行曲</div>"
    )
    prog = szyyt._program(html)
    assert "荟萃奥地利交响乐团精英倾力组建" in prog
    assert "辞旧迎新" in prog


def test_c1_dual_tab_substring_blocks_not_substring_deduped():
    # D.5: A2' (substring/containment dedup) is explicitly OUT of scope. Two
    # blocks where one is a substring of the other must BOTH survive — proving
    # the H1-C1 change adds NO dedup beyond the pre-existing byte-exact filter.
    html = (
        "演出曲目：</strong>莫扎特：《费加罗的婚礼》序曲，K.492</div>"
        "演出曲目：</strong>莫扎特：《费加罗的婚礼》序曲，K.492 舒曼：d小调第四交响曲，Op.120</div>"
    )
    prog = szyyt._program(html)
    # both blocks kept (short one is a substring of the long one, yet not merged)
    assert prog.count("费加罗的婚礼") == 2
    # byte-different blocks are not deduped; no A2' introduced
    assert "舒曼：d小调第四交响曲，Op.120" in prog


def test_c1_byte_identical_dual_tab_uses_preexisting_byte_exact_dedup():
    # Byte-identical duplicated blocks collapse only via the PRE-EXISTING
    # `text not in lines` byte-exact filter — not via any new A2' logic.
    html = (
        "演出曲目：</strong>莫扎特：《魔笛》序曲，K.620</div>"
        "演出曲目：</strong>莫扎特：《魔笛》序曲，K.620</div>"
    )
    prog = szyyt._program(html)
    assert prog.count("魔笛") == 1
