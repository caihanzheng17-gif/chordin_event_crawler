"""
SHOAC program enrichment tests (M6).

Covers the project-detail -> Event.program enrichment added for SHOAC:

  * extract_program() pulls ONLY the repertoire (曲目) block from the
    project-detail ``data.projectDesp`` HTML — real fixtures, both the
    bare-曲目 shape (星河旅馆) and the cast-led 演出曲目 shape (探索俄罗斯).
  * It never grabs 作品简介 / 艺术家简介 prose, cast/artist labels, notices,
    or trailing marketing prose.
  * It degrades to None on missing/malformed input (empty project-detail, no
    data, null projectDesp, no repertoire heading, notice-only projectDesp).
  * The program param flows through parse_show_detail_to_events -> Event
    without changing event_id / F-id / dedup / recommendation (program is not
    part of the identity fingerprint).
  * The run-chain (offline seam) wires project-detail -> program -> event, and
    a missing/empty project-detail still yields events (program stays empty).

Network is NEVER touched (fixture-based only).
"""
import json
import os
from pathlib import Path

from chordins_core.models.event import DataStatus
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import is_probable_duplicate, make_event_id
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.sources.shoac import (
    DiscoveredShow, discover, extract_program, parse_show_detail_to_events,
)

FIXTURE_DIR = Path(__file__).parents[3] / "chordins_core" / "fixtures"


def _load(*parts):
    with open(FIXTURE_DIR.joinpath(*parts), encoding="utf-8") as f:
        return json.load(f)


# Real project-detail responses (saved from the live SHOAC API).
PROJ_XINGHE = _load("shoac", "project_detail_1324677180130902016.json")      # 星河旅馆 (bare 曲目)
PROJ_TCHAIKOVSKY = _load("shoac", "project_detail_1317843831251361792.json") # 探索俄罗斯 (演出曲目, cast-led)
PROJ_NO_PROGRAM = _load("shoac", "project_detail_1291426021638946816.json")  # 跨年专场 (notice-only, no 曲目)
DETAIL_SINGLE = _load("shoac_detail_single.json")
DISCOVERY = _load("shoac_discovery.json")

# Discovery rows: [0] = 跨年专场 (project 1291426021638946816), [1] = 舞姬 ballet.
DISCOVERED_0 = discover(DISCOVERY)[0]


# --- extract_program: positive, bare-曲目 shape ------------------------------

def test_extract_program_repertoire_heading():
    prog = extract_program(PROJ_XINGHE)
    assert prog is not None
    # Core repertoire is present.
    assert "《星河旅馆》套曲" in prog
    assert "词曲：金承志" in prog
    assert "十三 星河" in prog
    assert "序章 路途" in prog


def test_extract_program_excludes_intro_and_artist_sections():
    prog = extract_program(PROJ_XINGHE)
    assert prog is not None
    # The repertoire block must NOT bleed into 作品简介 / 艺术家简介.
    assert "作品简介" not in prog
    assert "艺术家简介" not in prog
    # No artist-bio / marketing prose / notices.
    assert "彩虹合唱团" not in prog
    assert "喜欢彩虹的朋友们" not in prog
    assert "醉鬼的敬酒曲》那支全网千万播放的视频" not in prog
    assert "*曲目以现场实际演唱为准" not in prog
    # After the 曲目 heading only the list remains (no 简介 tail).
    assert not prog.strip().endswith("简介")


# --- extract_program: positive, cast-led 演出曲目 shape ----------------------

def test_extract_program_cast_led_repertoire():
    prog = extract_program(PROJ_TCHAIKOVSKY)
    assert prog is not None
    # The real repertoire (3 concertos + composer) is present.
    assert "柴科夫斯基" in prog
    assert "D大调小提琴协奏曲，Op. 35" in prog
    assert "洛可可主题变奏曲，Op.33" in prog
    assert "降B小调第一钢琴协奏曲，Op.23" in prog


def test_extract_program_cast_led_excludes_cast_and_prose():
    """In the cast-led project, the cast/artist role-lines and the orchestra
    prose appear BEFORE/AROUND the repertoire and must NOT be captured. (Bare
    words like 小提琴 legitimately appear inside "小提琴协奏曲" — we assert the
    role-label lines and the artist names are excluded, not the generic word.)"""
    prog = extract_program(PROJ_TCHAIKOVSKY)
    assert prog is not None
    for token in ("艺术总监", "指挥：张亮", "孔祥东", "小提琴：", "大提琴：",
                  "钢琴：", "上海爱乐乐团", "演出时长", "主办方", "音乐节"):
        assert token not in prog, f"cast/prose leaked into program: {token!r}"


# --- extract_program: degradation --------------------------------------------

def test_extract_program_notice_only_returns_none():
    # projectDesp with only asterisked notices, no repertoire heading.
    assert extract_program(PROJ_NO_PROGRAM) is None


def test_extract_program_missing_or_malformed_returns_none():
    for inp in (None, {}, {"data": {}}, {"data": {"projectDesp": None}},
                {"data": {"projectDesp": ""}},
                {"data": {"projectDesp": "<p>only prose, no repertoire heading</p>"}},
                {"data": {"projectDesp": "<p>曲目</p>"}}):  # heading but empty list
        assert extract_program(inp) is None, f"expected None for {inp!r}"


# --- wiring: program param -> Event, identity invariant -----------------------

def test_program_param_sets_event_program():
    e = parse_show_detail_to_events(
        DETAIL_SINGLE, DISCOVERED_0, program="曲目A\n曲目B")
    assert len(e) == 1
    # collapse_whitespace joins the newline-separated block with spaces.
    assert e[0].program == "曲目A 曲目B"


def test_program_default_keeps_empty():
    e = parse_show_detail_to_events(DETAIL_SINGLE, DISCOVERED_0)
    assert e[0].program in (None, "")


def test_program_does_not_change_identity_or_dedup():
    base = parse_show_detail_to_events(DETAIL_SINGLE, DISCOVERED_0)[0]
    enriched = parse_show_detail_to_events(
        DETAIL_SINGLE, DISCOVERED_0, program="《星河旅馆》套曲 序章 路途")[0]
    # F-id/P-id fingerprint is program-agnostic.
    assert enriched.event_id == base.event_id
    # Same identity value re-derived explicitly.
    assert enriched.event_id == make_event_id(
        base.city or "", base.event_date or "", base.start_time or "",
        base.venue or "", base.event_name or "",
        source=base.source or "", source_url=base.source_url or "")
    # dedup unchanged.
    assert is_probable_duplicate(base.to_dict(), enriched.to_dict())
    # Only program changed.
    assert enriched.program not in (None, "")
    assert base.program in (None, "")


def test_program_elevates_needs_check_to_verified_honestly():
    """A base event with no program has no classification evidence (NEEDS_CHECK);
    adding real repertoire content that genuinely proves CLASSICAL may elevate it
    to VERIFIED. This is the intended, HONEST enrichment benefit (driven by real
    program text, never fabrication). The strict identity/dedup invariants hold
    (test_program_does_not_change_identity_or_dedup). ticket_status is untouched.
    """
    base = parse_show_detail_to_events(DETAIL_SINGLE, DISCOVERED_0)[0]
    assert base.program in (None, "")
    enriched = parse_show_detail_to_events(
        DETAIL_SINGLE, DISCOVERED_0,
        program="彼得·伊里奇·柴科夫斯基 D大调小提琴协奏曲，Op. 35")[0]
    # Genuine repertoire content -> CLASSICAL -> VERIFIED (honest elevation).
    assert enriched.music_scope == "CLASSICAL"
    assert enriched.data_status == DataStatus.VERIFIED
    # Identity is NOT perturbed by the enrichment.
    assert enriched.event_id == base.event_id
    # ticket_status is untouched by program enrichment.
    assert enriched.ticket_status == base.ticket_status


# --- run-level: offline seam wires project-detail -> program ------------------

def test_offline_run_program_enrichment(tmp_path):
    """A project with BOTH show-detail and a program-bearing project-detail must
    emit events carrying that program through the offline run seam."""
    import sys
    sys.path.insert(0, str(Path(__file__).parents[3] / "scripts"))
    sys.path.insert(0, str(Path(__file__).parents[3] / "scripts" / "m6" / "shanghai"))
    from run_shoac import _OfflineFixtures, _collect_events

    fid = tmp_path / "fix"
    fid.mkdir()
    # discovery.json references project 1291426021638946816 (index 0) + 舞姬.
    (fid / "discovery.json").write_text(
        json.dumps(DISCOVERY, ensure_ascii=False), encoding="utf-8")
    # Reuse the existing show-detail fixture as that project's session detail.
    (fid / "detail_1291426021638946816.json").write_text(
        json.dumps(DETAIL_SINGLE, ensure_ascii=False), encoding="utf-8")
    # Attach a program-bearing project-detail for that project (星河 uses the same
    # projectId namespace; serving a synthetic-but-real 曲目 block to prove wiring).
    proj = {"code": "200", "data": {"projectDesp":
            "<p><strong>曲目</strong></p><p>《星河旅馆》套曲</p>"
            "<p>序章 路途</p><p>*曲目以现场实际演唱为准</p>"
            "<p><strong>作品简介</strong></p><p>不要误入 program。</p>"}}
    (fid / "project_detail_1291426021638946816.json").write_text(
        json.dumps(proj, ensure_ascii=False), encoding="utf-8")

    seams = _OfflineFixtures(fid)
    events = _collect_events(seams)
    assert events, "project with show-detail must still emit events"
    for e in events:
        assert e.program and "《星河旅馆》套曲" in e.program
        assert "作品简介" not in e.program
        assert "不要误入" not in e.program


def test_offline_run_project_detail_missing_keeps_events(tmp_path):
    """A project with show-detail but NO project-detail fixture must still emit
    events, with program empty (honest degradation — no fabricated program)."""
    import sys
    sys.path.insert(0, str(Path(__file__).parents[3] / "scripts"))
    sys.path.insert(0, str(Path(__file__).parents[3] / "scripts" / "m6" / "shanghai"))
    from run_shoac import _OfflineFixtures, _collect_events

    fid = tmp_path / "fix2"
    fid.mkdir()
    (fid / "discovery.json").write_text(
        json.dumps(DISCOVERY, ensure_ascii=False), encoding="utf-8")
    (fid / "detail_1291426021638946816.json").write_text(
        json.dumps(DETAIL_SINGLE, ensure_ascii=False), encoding="utf-8")
    # No project_detail_*.json here.

    seams = _OfflineFixtures(fid)
    events = _collect_events(seams)
    assert events
    for e in events:
        assert e.program in (None, "")
