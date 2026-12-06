"""Phase 2 S5 — SZSO program-extraction offline minimal-fix experiment.

Covers the mandatory fixture scenarios from PHASE2_S5:
  1. SZSO 海之交响 fixture, full-width-colon form (the real page that failed).
  2. no-colon form (synthetic — the real SZSO fixture has only the colon form).
  3. program spanned across multiple <strong> tags.
  4. previously-working personal-page template must not regress.
  5. no-program page stays None.
  6. placeholder text ("曲目以演出当日为准/现场为准") must NOT be kept as program.

Downstream (S5 §5): the recovered program must flow into Event.program and
classify() as CLASSICAL; an EMPTY program must stay None (rule unchanged;
classify.py is NOT modified by this experiment).

Fully offline: real fixtures only; no network, no rebuild, no durable data.
"""
from pathlib import Path

from chordins_core.models.event import MusicScope
from chordins_core.sources import szyyt


ROOT = Path(__file__).parents[1]
FIXTURES = ROOT / "chordins_core" / "fixtures" / "szyyt"


def _fixture(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def _real(name):
    return szyyt.parse_detail(
        _fixture(name), f"https://www.szyyt.com/performance/{name}"
    )


def _event(name):
    return szyyt.build_event(
        _real(name), fetched_at="2026-11-07T00:00:00+00:00"
    )


# ---------------------------------------------------------------------------
# 1 & 3. The real SZSO season page (海之交响): full-width colon + many <strong>
# ---------------------------------------------------------------------------

def test_szso_hai_program_recovered_from_colon_form():
    parsed = _real("show_100000988433573.html")
    assert parsed.program is not None
    assert "海之交响" in parsed.program
    assert "艾尔玛·兰普森" in parsed.program
    assert "克洛德·德彪西：《大海》" in parsed.program
    assert "中场休息" in parsed.program


def test_szso_hai_program_spans_multiple_strong_tags():
    # "艾尔玛·兰普森：《海之交响I》" is split across <strong>...</strong>
    # boundaries in the raw page; the fix must span them.
    raw = _fixture("show_100000988433573.html")
    assert "<strong>艾尔玛" in raw  # confirm multi-<strong> wrap exists
    parsed = _real("show_100000988433573.html")
    assert "海之交响 I 》" in parsed.program or "海之交响I" in parsed.program.replace(" ", "")


def test_szso_hai_funding_note_not_kept_as_program():
    # The SZSO page appends a venue funding-attribution sentence after the
    # program; it must NOT be treated as a program item.
    parsed = _real("show_100000988433573.html")
    assert "专项资金" not in parsed.program
    assert "专项基金" not in parsed.program
    assert "资助" not in parsed.program


def test_szso_hai_placeholder_not_kept_as_program():
    # "*曲目以演出当日为准" is a disclaimer, not a program item.
    parsed = _real("show_100000988433573.html")
    assert "曲目以演出" not in parsed.program


def test_szso_hai_classifies_classical_downstream():
    # S5 §5: recovered program flows into Event.program and classify() -> CLASSICAL.
    ev = _event("show_100000988433573.html")
    assert ev.program is not None
    assert ev.music_scope == MusicScope.CLASSICAL


def test_empty_program_stays_unknown_scope():
    # S5 §5: with EMPTY program the conservative rule must be preserved
    # (classify.py is NOT modified here).
    parsed = _real("show_100000988433573.html")
    parsed.program = None
    ev = szyyt.build_event(parsed, fetched_at="2026-11-07T00:00:00+00:00")
    assert ev.music_scope is None


# ---------------------------------------------------------------------------
# 2. No-colon form + multi-<strong> (synthetic; the real SZSO fixture has only
#    the full-width-colon form, so the colon-optional branch is tested here)
# ---------------------------------------------------------------------------

_MULTI_STRONG_NOCOLON = (
    "演出曲目</strong><br />"
    "<strong>贝多芬：第</strong><strong>五</strong><strong>交响曲</strong><br />"
    "*曲目以演出当日为准<br />"
    "本项目由深圳市宣传文化事业发展专项基金资助<br />"
    "</div>"
)


def test_nocolon_multi_strong_extracted():
    prog = szyyt._program(_MULTI_STRONG_NOCOLON)
    assert prog is not None
    assert "贝多芬" in prog
    assert "曲目以演出" not in prog


def test_colon_form_multi_strong_extracted():
    html = _MULTI_STRONG_NOCOLON.replace("演出曲目</strong>", "演出曲目：</strong>")
    prog = szyyt._program(html)
    assert prog is not None
    assert "贝多芬" in prog


# ---------------------------------------------------------------------------
# 4. Previously-working personal-page templates must not regress
# ---------------------------------------------------------------------------

def test_gerstein_personal_page_regression():
    parsed = _real("show_100001012253485.html")
    assert "李斯特" in parsed.program
    assert parsed.program.count("李斯特：") >= 1
    ev = _event("show_100001012253485.html")
    assert ev.music_scope == MusicScope.CLASSICAL


def test_khatia_personal_page_regression():
    ev = _event("show_100001043029457.html")
    assert "舒伯特" in ev.program
    assert ev.music_scope == MusicScope.CLASSICAL


def test_fazil_personal_page_full_program_now_spans_internal_strong():
    # The old look-ahead stopped at "<strong>中场休息</strong>", truncating the
    # second half; the fix spans internal <strong> and recovers the full program.
    parsed = _real("show_100001034626716.html")
    assert "中场休息" in parsed.program
    assert "法佐•塞依：克拉罗斯" in parsed.program


# ---------------------------------------------------------------------------
# 5. No-program page stays None
# ---------------------------------------------------------------------------

def test_no_program_page_stays_none():
    parsed = _real("show_sold_out.html")
    assert parsed.program is None


# ---------------------------------------------------------------------------
# 6. Placeholder-only block is NOT misidentified as a real program
# ---------------------------------------------------------------------------

def test_placeholder_only_is_not_a_program():
    html = "演出曲目：</strong><br />（曲目以演出现场为准）"
    assert szyyt._program(html) is None


def test_placeholder_dangri_variant_is_not_a_program():
    html = "演出曲目</strong><br />*曲目以演出当日为准"
    assert szyyt._program(html) is None
