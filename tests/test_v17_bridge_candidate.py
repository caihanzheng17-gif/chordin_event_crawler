"""V1.7-B2: read-only *cross-language bridge candidate* over audit NDJSON runs.

The bridge layer (``pipeline.bridge_candidate``) adds ONE independent candidate
reason — ``BRIDGE_ARTIST_ALIAS`` — on top of the base candidate index. It never
changes base semantics: a bridge candidate is appended only on a pair the base
reported NO EXACT/PROBABLE candidate for, and it is never a merge/confirmation.

Two kinds of tests live here, clearly separated:
  * **real-fixture positive** — the Wu news_1437 stop (EN title) and the
    Xinghai 22010 programme (CN title) for the same real performance
    (2026-11-12 20:00, 星海音乐厅, 广州) are built OFFLINE through the real
    adapters + real fixtures, written to audit runs, and must yield exactly one
    BRIDGE_ARTIST_ALIAS candidate. This is the live-verified Khatia event.
  * **synthetic negatives** — small hand-built Events (via the ``_event`` helper,
    mirroring ``test_v16_candidate_index``) prove each rejection condition
    (wrong slot, missing artist evidence, one-sided alias, presenter-only,
    non-controlled / pinyin alias, time conflict).
"""
import datetime
import hashlib
import json
from pathlib import Path

import pytest

from chordins_core.models.event import Event
from chordins_core.pipeline import audit_log
from chordins_core.pipeline import bridge_candidate as bc
from chordins_core.pipeline.candidate_index import index_runs, PROBABLE_DUPLICATE

FIXTURES = Path(__file__).resolve().parent.parent / "chordins_core" / "fixtures"


# ---------------------------------------------------------------------------
# helpers (mirror test_v16_candidate_index) -----------------------------------
# ---------------------------------------------------------------------------

def _event(event_id="p-1", *, city="广州", event_date="2026-11-12",
           start_time="20:00", venue="星海音乐厅", event_name="音乐会",
           source="xinghai", source_url="", performers=None, soloists=None,
           **overrides):
    values = dict(
        event_id=event_id, event_name=event_name, event_date=event_date,
        start_time=start_time, city=city, venue=venue, source=source,
        source_url=source_url, last_updated="2026-10-16T10:00:00+08:00",
    )
    if performers is not None:
        values["performers"] = performers
    if soloists is not None:
        values["soloists"] = soloists
    values.update(overrides)
    return Event(**values)


def _begin(tmp_path, source="xinghai", app="test@v1.7-b2"):
    return audit_log.start(source, "2026-10-16T10:00:00+08:00", app, tmp_path)


def _write_run(tmp_path, source, events, *, keys=None, meta=True):
    run_id, run = _begin(tmp_path, source)
    for i, ev in enumerate(events):
        key = keys[i] if keys else None
        run.append_event(ev, f"2026-10-16T10:01:0{i}+08:00", source_key=key)
    if meta:
        run.finish("ok_with_output", len(events), 0, "2026-10-16T10:02:00+08:00")
    else:
        run.abort_close()
    return run.path


def _read_bytes(path) -> bytes:
    return path.read_bytes()


def _sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# real-fixture event builders (OFFLINE) ---------------------------------------
# ---------------------------------------------------------------------------

def _real_wu_event():
    """Wu Promotion news_1437 stop built offline from the real fixture.

    EN title: 'Pianist Khatia Buniatishvili’s FIRST Recital Tour in China!',
    performers='Pianist Khatia Buniatishvili', 2026-11-12 20:00 广州 星海音乐厅.
    """
    html = (FIXTURES / "wu_promotion" / "news_1437.html").read_text(encoding="utf-8")
    home = (FIXTURES / "wu_promotion" / "tour_slider.html").read_text(encoding="utf-8")
    from chordins_core.sources import wu_promotion
    wins = wu_promotion.parse_homepage_windows(home)
    win = wins["Khatia Buniatishvili China Tour"]
    evs = wu_promotion.build_events_from_article(
        html, "1437", win, today=datetime.date(2026, 11, 12), cities=("广州",))
    assert len(evs) == 1
    return evs[0]


def _real_xinghai_event():
    """Xinghai 22010 session built offline from the real fixtures.

    CN title: '卡蒂雅·布尼亚季什维莉 钢琴独奏音乐会', soloists=
    '卡蒂雅·布尼亚季什维莉  Khatia Buniatishvili', 2026-11-12 20:00 广州 星海音乐厅.
    """
    from chordins_core.sources import xinghai
    base = FIXTURES / "xinghai"
    detail = json.loads((base / "detail_22010.json").read_text(encoding="utf-8"))
    sess = json.loads((base / "sessions_22010_2026-11-12.json")
                      .read_text(encoding="utf-8"))["data"]
    prog = xinghai.parse_program_info(detail)
    evs = xinghai.build_events(detail_payload=detail, sessions=sess, program=prog)
    assert len(evs) == 1
    return evs[0]


# ---------------------------------------------------------------------------
# real-fixture positive -------------------------------------------------------
# ---------------------------------------------------------------------------

def test_real_wu_xinghai_cross_language_pair_is_bridge_candidate(tmp_path):
    """The live-verified Khatia event, built OFFLINE from the real fixtures on
    both sides, falls through the base index (different-language titles => no
    EXACT/PROBABLE) and is recovered ONLY by the BRIDGE_ARTIST_ALIAS reason."""
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    assert wu.event_id != xh.event_id                       # different F-ids
    pw = _write_run(tmp_path, "wupromotion", [wu])
    px = _write_run(tmp_path, "xinghai", [xh])

    # base index alone: no EXACT/PROBABLE candidate.
    base = index_runs(pw, px)
    assert base.candidates == ()

    bridged = bc.index_runs_with_bridge(pw, px)
    assert bridged.base.candidates == ()                     # base untouched
    bridge = [c for c in bridged.candidates
              if c.reason == bc.BRIDGE_ARTIST_ALIAS]
    assert len(bridge) == 1
    cand = bridge[0]
    # genuinely a proposal, NOT a merge / confirmation.
    assert cand.merged is False
    assert cand.confirmed is False
    assert cand.matched is False
    # no shared-identity anchor is claimed by a bridge candidate.
    assert cand.id == ""
    assert cand.of_id is None
    # auditable bilingual alias evidence is recorded, generated by the real
    # match (nothing appended after the fact) and self-justifying the bilingual
    # condition.
    key = (cand.obs_a, cand.obs_b)
    ev = bridged.bridge_evidence[key]
    assert ev["entity"] == "khatia-buniatishvili"
    assert ev["bilingual"] is True
    assert ev["script_union"] == ["cjk", "en"]
    # per-side matched alias records carry field + alias + script.
    for side in ("side_a", "side_b"):
        assert ev[side], f"expected at least one match on {side}"
        for m in ev[side]:
            assert set(m) == {"field", "alias", "script"}
            assert m["field"] in ("performers", "soloists")
    # the bilingual condition is visible in the evidence itself: across all per-
    # side matched scripts there is a cjk and an en spelling.
    scripts = {m["script"] for m in ev["side_a"] + ev["side_b"]}
    assert "cjk" in scripts and "en" in scripts
    # the two observations are the two real, distinct runs.
    assert {cand.obs_a, cand.obs_b} == {o.obs_id for o in bridged.observations}


def test_bridge_reason_is_independent_and_does_not_masquerade(tmp_path):
    """A bridge candidate is never labeled EXACT_MATCH / PROBABLE_DUPLICATE: its
    reason string is its own, and base verdicts keep their original reasons."""
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    pw = _write_run(tmp_path, "wupromotion", [wu])
    px = _write_run(tmp_path, "xinghai", [xh])
    bridged = bc.index_runs_with_bridge(pw, px)
    reasons = {c.reason for c in bridged.candidates}
    assert reasons == {bc.BRIDGE_ARTIST_ALIAS}


# ---------------------------------------------------------------------------
# base results unchanged & reason distinguishable on a mixed run --------------
# ---------------------------------------------------------------------------

def test_base_exact_candidate_kept_beside_bridge_candidate(tmp_path):
    """A run containing BOTH a base EXACT pair and bridge-only pairs: the base
    pair keeps its original semantics (matched, its own id), the bridge pairs
    are added distinctly, and NO pair is ever reported under two reasons (bridge
    only fills pairs the base left empty)."""
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    # a third event that EXACT-matches the real Xinghai event by F-id.
    tw = _event(event_id="tw-1",
                event_name="卡蒂雅·布尼亚季什维莉 钢琴独奏音乐会",
                source="wupromotion", source_url="https://wu.example/1",
                performers="Khatia Buniatishvili / 布尼亚季什维莉")
    pw = _write_run(tmp_path, "wupromotion", [wu])
    px = _write_run(tmp_path, "xinghai", [xh, tw])

    bridged = bc.index_runs_with_bridge(pw, px)
    # the base EXACT (xh <-> tw) candidate keeps its original semantics.
    exacts = [c for c in bridged.candidates if c.reason == "EXACT_MATCH"]
    assert len(exacts) == 1
    assert exacts[0].matched is True
    assert exacts[0].id != "" and exacts[0].id == exacts[0].of_id
    # at least one genuine bridge (wu <-> xh) is added.
    bridges = [c for c in bridged.candidates if c.reason == bc.BRIDGE_ARTIST_ALIAS]
    assert len(bridges) >= 1
    # NO unordered pair is reported under two different reasons: a pair in the
    # base set is never also bridged.
    by_pair: dict = {}
    for c in bridged.candidates:
        pair = tuple(sorted([c.obs_a, c.obs_b]))
        by_pair.setdefault(pair, set()).add(c.reason)
    for pair, reasons in by_pair.items():
        assert reasons == {"EXACT_MATCH"} or reasons == {bc.BRIDGE_ARTIST_ALIAS}, \
            f"pair {pair} double-labeled {reasons}"


# ---------------------------------------------------------------------------
# negatives: slot gate --------------------------------------------------------
# ---------------------------------------------------------------------------

def test_bridge_rejected_on_different_city(tmp_path):
    """Same artist + same bilingual evidence but a different city -> no bridge."""
    a = _event("n-1", city="广州", venue="星海音乐厅", event_date="2026-11-12",
               performers="卡蒂雅·布尼亚季什维莉")
    b = _event("n-2", city="深圳", venue="星海音乐厅", event_date="2026-11-12",
               performers="Khatia Buniatishvili")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert bridged.candidates == ()


def test_bridge_rejected_on_different_venue(tmp_path):
    a = _event("n-3", city="广州", venue="星海音乐厅", performers="卡蒂雅·布尼亚季什维莉")
    b = _event("n-4", city="广州", venue="广州大剧院", performers="Khatia Buniatishvili")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert bridged.candidates == ()


def test_bridge_rejected_on_explicit_time_conflict(tmp_path):
    """Same slot but one side has an explicit different show time -> reject
    (real conflict, not 'absent')."""
    a = _event("n-5", performers="卡蒂雅·布尼亚季什维莉", start_time="20:00")
    b = _event("n-6", performers="Khatia Buniatishvili", start_time="19:30")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert bridged.candidates == ()


def test_bridge_rejected_when_incomplete_slot_tba_time_only(tmp_path):
    """A side whose time is 待公布 is still F-incomplete -> no bridge (the base
    also reports nothing)."""
    a = _event("n-7", performers="卡蒂雅·布尼亚季什维莉")
    b = _event("n-8", performers="Khatia Buniatishvili", start_time="待公布")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert bridged.candidates == ()


# ---------------------------------------------------------------------------
# negatives: artist alias gate -------------------------------------------------
# ---------------------------------------------------------------------------

def test_bridge_rejected_when_artist_evidence_missing(tmp_path):
    """Untitled artist fields on both sides -> no alias evidence -> no bridge."""
    a = _event("n-9", event_name="钢琴独奏音乐会")
    b = _event("n-10", source="wupromotion", source_url="https://wu.example/2",
               event_name="Piano Recital Tour")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert bridged.candidates == ()


def test_bridge_rejected_when_same_slot_only_no_artist_claim(tmp_path):
    """Same date/city/venue/time is NOT by itself a bridge: there must be
    bilingual-artist evidence, not just presenter/shared-via-slot (constraint:
    NOT by same-date-venue/presenter alone)."""
    a = _event("n-11", event_name="X 音乐厅年度演出", performers=None)
    b = _event("n-12", source="wupromotion", source_url="https://wu.example/3",
               event_name="Annual Gala Concert")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert bridged.candidates == ()


def test_bridge_rejected_when_alias_only_one_sided(tmp_path):
    """Only ONE side carries the artist name -> the other side has no alias
    evidence -> no bridge."""
    a = _event("n-13", performers="卡蒂雅·布尼亚季什维莉")
    b = _event("n-14", source="wupromotion", source_url="https://wu.example/4",
               event_name="Piano Recital", performers=None)
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert bridged.candidates == ()


def test_bridge_rejected_when_alias_not_in_controlled_table(tmp_path):
    """A bilingual-looking pair (CN side + EN side, same slot, distinct titles)
    whose artist is NOT in the controlled alias table -> NO bridge (no fuzzy
    pinyin / ad-hoc synonym expansion)."""
    a = _event("n-15", event_name="郎朗钢琴独奏会", performers="郎朗")
    b = _event("n-16", event_name="Lang Lang Piano Recital",
               source="wupromotion", source_url="https://wu.example/5",
               performers="Lang Lang")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert not any(c.reason == bc.BRIDGE_ARTIST_ALIAS for c in bridged.candidates)


def test_bridge_rejected_pinyin_is_not_an_alias(tmp_path):
    """Pinyin transcription ('Kadiya Buniya') is NOT an English alias in the
    controlled table: a pinyin transcription must not bridge even when the other
    side carries the controlled CN name."""
    a = _event("n-17", event_name="卡蒂雅独奏会", performers="卡蒂雅·布尼亚季什维莉")
    b = _event("n-18", event_name="Kadiya Recital",
               source="wupromotion", source_url="https://wu.example/6",
               performers="Kadiya Buniya")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert not any(c.reason == bc.BRIDGE_ARTIST_ALIAS for c in bridged.candidates)


def test_bridge_rejected_partial_midword_false_positive(tmp_path):
    """A substring embedded inside a single token must not match: the controlled
    alias must appear as a contiguous run of whole tokens. The alias
    'Buniatishvili' embedded in 'XbuniatishviliY' (no separator) is NOT a match —
    so no bridge fires."""
    a = _event("n-19", event_name="卡蒂雅独奏会", performers="卡蒂雅·布尼亚季什维莉")
    b = _event("n-20", event_name="Khatia Recital",
               source="wupromotion", source_url="https://wu.example/7",
               performers="Pianist XbuniatishviliGuest")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert not any(c.reason == bc.BRIDGE_ARTIST_ALIAS for c in bridged.candidates)


def test_registered_alias_variant_matches_synonym_form(tmp_path):
    """(SYNTHETIC) A registered variant spelling bridges: one side carries the CN
    full name, the other the registered EN surname 'Buniatishvili' alone — the
    alias token-run still matches, and the pair is genuinely bilingual across
    the two sides (cjk + en)."""
    a = _event("v-1", event_name="卡蒂雅·布尼亚季什维莉独奏会",
               performers="卡蒂雅·布尼亚季什维莉")
    b = _event("v-2", event_name="Khatia Buniatishvili Recital",
               source="wupromotion", source_url="https://wu.example/12",
               performers="Pianist Buniatishvili")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    bridge = [c for c in bridged.candidates if c.reason == bc.BRIDGE_ARTIST_ALIAS]
    assert len(bridge) == 1


def test_unregistered_spelling_does_not_bridge(tmp_path):
    """(SYNTHETIC) An unregistered spelling (no alias token contiguously present)
    on one side yields no bridge, even at the same slot with a CN side."""
    a = _event("v-3", event_name="卡蒂雅独奏会", performers="卡蒂雅·布尼亚季什维莉")
    b = _event("v-4", event_name="Khatia Jones Recital",
               source="wupromotion", source_url="https://wu.example/13",
               performers="Khatia Jones")           # 'jones' not a registered alias
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert not any(c.reason == bc.BRIDGE_ARTIST_ALIAS for c in bridged.candidates)


def test_same_language_both_sides_does_not_bridge(tmp_path):
    """(SYNTHETIC) Both sides EN-only (or CN-only) do NOT satisfy the bilingual
    gate even though both match the same entity's alias set."""
    a = _event("v-5", event_name="Khatia Recital", performers="Khatia Buniatishvili")
    b = _event("v-6", event_name="Buniatishvili Piano Evening",
               source="wupromotion", source_url="https://wu.example/14",
               performers="Buniatishvili")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert not any(c.reason == bc.BRIDGE_ARTIST_ALIAS for c in bridged.candidates)


def test_bridge_rejected_on_different_date(tmp_path):
    """(SYNTHETIC) Same artist + same venue/city + bilingual evidence but a
    different date -> no bridge (slot gate)."""
    a = _event("n-22", city="广州", venue="星海音乐厅", event_date="2026-11-12",
               performers="卡蒂雅·布尼亚季什维莉")
    b = _event("n-23", city="广州", venue="星海音乐厅", event_date="2026-11-13",
               performers="Khatia Buniatishvili")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert not any(c.reason == bc.BRIDGE_ARTIST_ALIAS for c in bridged.candidates)


def test_same_venue_different_hall_still_bridges_by_declared_rule(tmp_path):
    """(SYNTHETIC) ``venue_hall`` is intentionally NOT part of the slot gate: two
    F-complete observations at the same venue/date/time with bilingual artist
    evidence bridge even when one records a different hall. This documents the
    declared boundary (hall mismatch never disqualifies, and never by itself
    creates a bridge)."""
    a = _event("h-1", event_name="卡蒂雅·布尼亚季什维莉独奏会", venue="星海音乐厅",
               venue_hall="交响乐演奏大厅", performers="卡蒂雅·布尼亚季什维莉")
    b = _event("h-2", event_name="Khatia Buniatishvili Recital", venue="星海音乐厅",
               venue_hall="室内乐厅", performers="Khatia Buniatishvili")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    bridge = [c for c in bridged.candidates if c.reason == bc.BRIDGE_ARTIST_ALIAS]
    assert len(bridge) == 1
    # hall is not an identity anchor and not part of the evidence.
    for c in bridged.candidates:
        assert c.id == "" and c.of_id is None


def test_empty_artist_field_does_not_bridge(tmp_path):
    """(SYNTHETIC) An empty/blank artist field on one side is not alias evidence
    -> no candidate (only a blank string, nothing to match)."""
    a = _event("e-1", event_name="卡蒂雅独奏会", performers="卡蒂雅·布尼亚季什维莉")
    b = _event("e-2", event_name="Khatia Recital",
               source="wupromotion", source_url="https://wu.example/15",
               performers="    ")                    # blank, not evidence
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert not any(c.reason == bc.BRIDGE_ARTIST_ALIAS for c in bridged.candidates)


def test_conductor_only_is_not_artist_evidence(tmp_path):
    """(SYNTHETIC) The artist-alias scan covers ``performers``/``soloists`` only.
    A name that appears ONLY in ``conductor`` is not evidence (documented field
    scope; conductor is not in ``ARTIST_TEXT_FIELDS``)."""
    a = _event("c-1", event_name="卡蒂雅独奏会",
               performers=None, soloists=None,
               conductor="卡蒂雅·布尼亚季什维莉")
    b = _event("c-2", event_name="Khatia Recital",
               source="wupromotion", source_url="https://wu.example/16",
               performers=None, soloists=None, conductor="Khatia Buniatishvili")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    assert not any(c.reason == bc.BRIDGE_ARTIST_ALIAS for c in bridged.candidates)


# ---------------------------------------------------------------------------
# determinism / no duplicate / read-only ---------------------------------------
# ---------------------------------------------------------------------------

def test_bridge_input_order_independence_and_no_duplicates(tmp_path):
    """Bridge result is independent of run ordering and never emits the same
    unordered pair twice (neither within, nor across, (a,b) vs (b,a))."""
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    pw = _write_run(tmp_path, "wupromotion", [wu])
    px = _write_run(tmp_path, "xinghai", [xh])

    r1 = bc.index_runs_with_bridge(pw, px)
    r2 = bc.index_runs_with_bridge(px, pw)

    def _norm(idx):
        return tuple(
            (c.obs_a, c.obs_b, c.reason) for c in idx.candidates
        )

    assert _norm(r1) == _norm(r2)
    pairs = [(c.obs_a, c.obs_b) for c in r1.candidates]
    assert len(pairs) == len(set(pairs))
    for cand in r1.candidates:
        assert cand.obs_a != cand.obs_b


def test_bridge_candidate_never_duplicates_a_base_candidate(tmp_path):
    """A pair the base already reports (EXACT/PROBABLE) is never ALSO emitted as
    a bridge candidate — bridge only fills pairs the base left empty."""
    tw = _event(event_id="dr-1",
                event_name="卡蒂雅·布尼亚季什维莉 钢琴独奏音乐会",
                source="wupromotion", source_url="https://wu.example/9",
                performers="卡蒂雅·布尼亚季什维莉 / Khatia Buniatishvili")
    xh = _real_xinghai_event()
    px = _write_run(tmp_path, "xinghai", [xh])
    pt = _write_run(tmp_path, "wupromotion", [tw])
    bridged = bc.index_runs_with_bridge(px, pt)
    # base EXACT present; no BRIDGE on that same pair.
    assert any(c.reason == "EXACT_MATCH" for c in bridged.candidates)
    bridge = [c for c in bridged.candidates if c.reason == bc.BRIDGE_ARTIST_ALIAS]
    assert bridge == []


def test_input_logs_are_byte_identical_after_bridging(tmp_path):
    """Building the bridged index leaves every input NDJSON byte-for-byte intact."""
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    pw = _write_run(tmp_path, "wupromotion", [wu])
    px = _write_run(tmp_path, "xinghai", [xh])
    before = {p: _sha256(p) for p in (pw, px)}
    bc.index_runs_with_bridge(pw, px)
    for p, h in before.items():
        assert _sha256(p) == h, f"{p} modified by read-only bridging"


def test_bridge_evidence_is_json_serializable(tmp_path):
    """The auditable evidence is plain JSON-serializable data (dict/list/str), so
    it can be logged or inspected directly."""
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    pw = _write_run(tmp_path, "wupromotion", [wu])
    px = _write_run(tmp_path, "xinghai", [xh])
    bridged = bc.index_runs_with_bridge(pw, px)
    cand = next(c for c in bridged.candidates if c.reason == bc.BRIDGE_ARTIST_ALIAS)
    ev = bridged.bridge_evidence[(cand.obs_a, cand.obs_b)]
    json.dumps(ev)                          # must not raise


def test_ambiguous_alias_table_is_refused(tmp_path):
    """(SYNTHETIC) A table with an alias registered under two entities is refused
    upfront rather than silently producing a candidate (ambiguity -> reject)."""
    a = _event("am-1", event_name="演出甲", performers="Khatia Buniatishvili")
    b = _event("am-2", event_name="演出乙",
               source="wupromotion", source_url="https://wu.example/17",
               performers="卡蒂雅·布尼亚季什维莉")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bad = {
        "east": {"Khatia Buniatishvili", "卡蒂雅·布尼亚季什维莉"},
        "west": {"Khatia Buniatishvili", "卡特雅·布尼亚季什维莉"},
    }
    with pytest.raises(ValueError):
        bc.index_runs_with_bridge(pa, pb, alias_table=bad)


# ---------------------------------------------------------------------------
# incomplete run handling ------------------------------------------------------
# ---------------------------------------------------------------------------

def test_incomplete_run_still_reported_and_event_not_cancelled(tmp_path):
    """A run whose header exists but whose final run_meta is missing is still
    'incomplete' in the bridged index; its replayable event row is still indexed
    and must NOT be turned into a cancel/absence. Bridge conclusion is unchanged
    by incompleteness — an incomplete log is not 'the event disappeared'."""
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    pw = _write_run(tmp_path, "wupromotion", [wu], meta=True)
    px = _write_run(tmp_path, "xinghai", [xh], meta=False)   # incomplete
    bridged = bc.index_runs_with_bridge(pw, px)

    xrun = next(r for r in bridged.runs
                if str(Path(px).resolve()) == str(Path(r.path).resolve()))
    assert xrun.status == "incomplete"
    assert xrun.has_meta is False
    # the replayable Xinghai event is NOT cancelled / absent.
    row = next(o for o in bridged.observations if o.run_id == xrun.run_id)
    assert row.event["event_status"] in ("NORMAL", None)
    # the cross-language bridge candidate is still produced from the replayable
    # rows (both sides present and F-complete).
    assert any(c.reason == bc.BRIDGE_ARTIST_ALIAS for c in bridged.candidates)


# static read-only guard -------------------------------------------------------

def test_bridge_module_is_read_only_no_writes_or_network(tmp_path):
    import inspect
    import chordins_core.pipeline.bridge_candidate as mod
    src = inspect.getsource(mod)
    for banned in ("open(", ".write_text", ".write_bytes", "requests.",
                   "urllib", "os.system", "subprocess"):
        assert banned not in src, f"bridge module must be read-only: {banned!r}"
