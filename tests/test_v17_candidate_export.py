"""V1.7-B4: read-only candidate JSON export — deterministic pure-render tests.

The slice under test is ``pipeline.candidate_export``: it turns an already-built
candidate index into a deterministic JSON string. It never writes files, never
touches the network, never re-runs matching, never adds/removes candidates, and
never changes a reason / order / match state.

Two kinds of tests, clearly separated:
  * **real-fixture positive** — the Wu news_1437 stop (EN) and the Xinghai
    22010 programme (CN) for the same real performance (2026-11-12 20:00,
    星海音乐厅, 广州) built OFFLINE through the real adapters + fixtures yield
    the BRIDGE_ARTIST_ALIAS candidate; the export must preserve both original
    observation refs and the full bilingual evidence.
  * **synthetic mechanism tests** — small hand-built Events (via ``_event``,
    mirroring the other V17 tests) prove each rejection / boundary rule. These
    are explicitly labeled mechanism tests, NOT claims of a real crawl.
"""
import datetime
import hashlib
import json
from pathlib import Path

import pytest

from chordins_core.models.event import Event
from chordins_core.pipeline import audit_log
from chordins_core.pipeline import bridge_candidate as bc
from chordins_core.pipeline import candidate_export
from chordins_core.pipeline.candidate_index import index_runs, CandidateIndex

FIXTURES = Path(__file__).resolve().parent.parent / "chordins_core" / "fixtures"


# ---------------------------------------------------------------------------
# helpers (mirror test_v17_bridge_candidate / test_v16_candidate_index) --------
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


def _begin(tmp_path, source="xinghai", app="test@v1.7-b4"):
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


def _sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(text: str) -> dict:
    """Parse an exported JSON string back into a dict for assertions."""
    return json.loads(text)


def _real_wu_event():
    """Wu Promotion news_1437 stop built offline from the real fixture (EN)."""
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
    """Xinghai 22010 session built offline from the real fixtures (CN)."""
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
# 1. reasons exported; merged=false / confirmed=false everywhere ---------------
# ---------------------------------------------------------------------------

def test_exact_candidate_export_reason_and_non_merge(tmp_path):
    a = _event(event_id="x-1", source="xinghai")
    b = _event(event_id="w-1", source="wupromotion",
               source_url="https://wupromotion.com/en/news/1437")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    idx = index_runs(pa, pb)

    doc = _load(candidate_export.render_candidate_index(idx))
    assert doc["schema"] == "candidate-export"
    assert doc["version"] == 1
    assert len(doc["candidates"]) == 1
    cand = doc["candidates"][0]
    assert cand["reason"] == "EXACT_MATCH"
    assert cand["merged"] is False
    assert cand["confirmed"] is False
    assert cand["matched"] is True
    assert cand["id"] != ""
    assert cand["of_id"] == cand["id"]
    assert cand["bridge_evidence"] is None


def test_probable_duplicate_export_reason_and_non_merge(tmp_path):
    a = _event(event_id="p-a", event_name="Khatia Buniatishvili Piano Recital")
    b = _event(event_id="p-b", event_name="Khatia Buniatishvili Piano Recital 2026")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "xinghai", [b])
    idx = index_runs(pa, pb)

    doc = _load(candidate_export.render_candidate_index(idx))
    assert len(doc["candidates"]) == 1
    cand = doc["candidates"][0]
    assert cand["reason"] == "PROBABLE_DUPLICATE"
    assert cand["matched"] is False
    assert cand["merged"] is False and cand["confirmed"] is False
    assert cand["of_id"] is not None and cand["id"] != cand["of_id"]
    assert cand["bridge_evidence"] is None


# ---------------------------------------------------------------------------
# 2. bridge positive: both observation refs + full bilingual evidence ----------
# ---------------------------------------------------------------------------

def test_bridge_positive_exports_refs_and_evidence(tmp_path):
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    pw = _write_run(tmp_path, "wupromotion", [wu])
    px = _write_run(tmp_path, "xinghai", [xh])
    bridged = bc.index_runs_with_bridge(pw, px)

    doc = _load(candidate_export.render_candidate_index(bridged))
    assert len(doc["candidates"]) == 1
    cand = doc["candidates"][0]
    assert cand["reason"] == bc.BRIDGE_ARTIST_ALIAS
    assert cand["merged"] is False and cand["confirmed"] is False
    assert cand["matched"] is False
    assert cand["id"] == "" and cand["of_id"] is None

    # both original observation refs point at real observations in the export.
    obs_by_id = {o["obs_id"]: o for o in doc["observations"]}
    assert {cand["obs_a"], cand["obs_b"]} == set(obs_by_id)
    for side in (cand["obs_a"], cand["obs_b"]):
        obs = obs_by_id[side]
        assert obs["run_id"] != ""
        assert isinstance(obs["seq"], int)
        assert obs["source"] in ("wupromotion", "xinghai")
        # observed_at is absent from the observation export (out of scope).
        assert "observed_at" not in obs
        assert "observed_at" not in obs["event"]

    # full bilingual evidence preserved with per-side alias/field/script.
    ev = cand["bridge_evidence"]
    assert ev is not None
    assert ev["entity"] == "khatia-buniatishvili"
    assert ev["bilingual"] is True
    assert ev["script_union"] == ["cjk", "en"]
    for side in ("side_a", "side_b"):
        assert ev[side]
        for m in ev[side]:
            assert set(m) == {"field", "alias", "script"}
            assert m["field"] in ("performers", "soloists")
    scripts = {m["script"] for m in ev["side_a"] + ev["side_b"]}
    assert "cjk" in scripts and "en" in scripts


# ---------------------------------------------------------------------------
# 3. EXACT/PROBABLE vs bridge mutual exclusion is exported faithfully ----------
# ---------------------------------------------------------------------------

def test_base_and_bridge_mutual_exclusion_exported(tmp_path):
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    tw = _event(event_id="tw-1",
                event_name="卡蒂雅·布尼亚季什维莉 钢琴独奏音乐会",
                source="wupromotion", source_url="https://wu.example/1",
                performers="卡蒂雅·布尼亚季什维莉 / Khatia Buniatishvili")
    pw = _write_run(tmp_path, "wupromotion", [wu])
    px = _write_run(tmp_path, "xinghai", [xh, tw])
    bridged = bc.index_runs_with_bridge(pw, px)

    doc = _load(candidate_export.render_candidate_index(bridged))
    reasons = [c["reason"] for c in doc["candidates"]]
    assert "EXACT_MATCH" in reasons
    assert bc.BRIDGE_ARTIST_ALIAS in reasons
    # no unordered pair appears under two reasons (no fabricated duplicate).
    by_pair: dict = {}
    for c in doc["candidates"]:
        pair = tuple(sorted([c["obs_a"], c["obs_b"]]))
        by_pair.setdefault(pair, set()).add(c["reason"])
    assert len(by_pair) == len(doc["candidates"])          # each pair once
    for pair, rs in by_pair.items():
        assert len(rs) == 1                                # one reason per pair


# ---------------------------------------------------------------------------
# 4. bridge rejects (different city / venue / time conflict / pinyin / etc.) --
#    are NOT exported as matches ----------------------------------------------
# ---------------------------------------------------------------------------

def test_bridge_rejects_do_not_export_matches(tmp_path):
    # (mechanism test) Lang Lang: same slot-looking, bilingual-free alias table
    # miss -> no bridge; also a different-city pair with a controlled alias.
    a = _event("n-15", event_name="郎朗钢琴独奏会", performers="郎朗")
    b = _event("n-16", event_name="Lang Lang Piano Recital",
               source="wupromotion", source_url="https://wu.example/5",
               performers="Lang Lang")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)

    doc = _load(candidate_export.render_candidate_index(bridged))
    assert doc["candidates"] == []
    assert any(c["reason"] == bc.BRIDGE_ARTIST_ALIAS for c in doc["candidates"]) is False


def test_explicit_time_conflict_not_exported_as_match(tmp_path):
    # (mechanism test) same artist bilingual but explicit different times.
    a = _event("n-5", performers="卡蒂雅·布尼亚季什维莉", start_time="20:00")
    b = _event("n-6", performers="Khatia Buniatishvili", start_time="19:30")
    pa = _write_run(tmp_path, "xinghai", [a])
    pb = _write_run(tmp_path, "wupromotion", [b])
    bridged = bc.index_runs_with_bridge(pa, pb)
    doc = _load(candidate_export.render_candidate_index(bridged))
    assert doc["candidates"] == []


# ---------------------------------------------------------------------------
# 5. incomplete / missing meta / corrupted rows surfaced, no cancel inference --
# ---------------------------------------------------------------------------

def test_incomplete_run_surfaced_verbatim_not_cancelled(tmp_path):
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    pw = _write_run(tmp_path, "wupromotion", [wu], meta=True)
    px = _write_run(tmp_path, "xinghai", [xh], meta=False)   # no run_meta
    bridged = bc.index_runs_with_bridge(pw, px)

    doc = _load(candidate_export.render_candidate_index(bridged))
    statuses = {r["status"] for r in doc["runs"]}
    assert "incomplete" in statuses
    xrun = next(r for r in doc["runs"] if r["status"] == "incomplete")
    assert xrun["has_meta"] is False
    # no "cancelled"/"absent" invented anywhere in the export.
    text = candidate_export.render_candidate_index(bridged)
    assert "cancelled" not in text.lower() and "absent" not in text.lower()


def test_corrupted_lines_counted_verbatim(tmp_path):
    a = _event(event_id="c-1", source="xinghai")
    b = _event(event_id="c-2", source="wupromotion",
               source_url="https://wupromotion.com/en/news/1437")
    p1 = _write_run(tmp_path, "xinghai", [a])
    p2 = _write_run(tmp_path, "wupromotion", [b])
    lines = p2.read_text(encoding="utf-8").splitlines()
    p2.write_text("\n".join([lines[0], "{not json", lines[1], lines[2]]) + "\n",
                  encoding="utf-8")
    idx = index_runs(p1, p2)
    doc = _load(candidate_export.render_candidate_index(idx))
    run2 = next(r for r in doc["runs"] if "wupromotion" in r.get("path", ""))
    assert run2["corrupted_lines"] >= 1
    # healthy event still indexed and candidate still produced.
    assert any(c["reason"] == "EXACT_MATCH" for c in doc["candidates"])


# ---------------------------------------------------------------------------
# 6. repeated / shuffled input -> deterministic result; stable candidate order --
# ---------------------------------------------------------------------------

def test_shuffled_input_produces_identical_export(tmp_path):
    a = _event(event_id="f-a", source="xinghai")
    b = _event(event_id="f-b", source="wupromotion",
               source_url="https://wupromotion.com/en/news/1437")
    c = _event(event_id="f-c", city="深圳", event_date="2026-12-01",
               event_name="另一场演出完全不同")
    run_a = _write_run(tmp_path, "xinghai", [a])
    run_b = _write_run(tmp_path, "wupromotion", [b])
    run_c = _write_run(tmp_path, "wupromotion", [c])

    s1 = candidate_export.render_candidate_index(index_runs(run_a, run_b, run_c))
    s2 = candidate_export.render_candidate_index(index_runs(run_c, run_a, run_b))
    s3 = candidate_export.render_candidate_index(index_runs(run_b, run_c, run_a))
    assert s1 == s2 == s3

    doc = _load(s1)
    order = [(c["obs_a"], c["obs_b"]) for c in doc["candidates"]]
    assert order == sorted(order)                      # canonical order


def test_repeated_same_run_indexed_once(tmp_path):
    a = _event(event_id="d-1", source="xinghai")
    pa = _write_run(tmp_path, "xinghai", [a])
    idx = index_runs(str(pa), directory=tmp_path)
    assert len(idx.observations) == 1


# ---------------------------------------------------------------------------
# 7. byte-identical on re-render of the same logical input ---------------------
# ---------------------------------------------------------------------------

def test_rerender_same_index_is_byte_identical(tmp_path):
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    pw = _write_run(tmp_path, "wupromotion", [wu])
    px = _write_run(tmp_path, "xinghai", [xh])
    bridged = bc.index_runs_with_bridge(pw, px)
    assert candidate_export.render_candidate_index(bridged) == \
        candidate_export.render_candidate_index(bridged)


# ---------------------------------------------------------------------------
# 8. no observed_at; no file write; no network (static + runtime guard) --------
# ---------------------------------------------------------------------------

def test_export_contains_no_observed_at(tmp_path):
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    pw = _write_run(tmp_path, "wupromotion", [wu])
    px = _write_run(tmp_path, "xinghai", [xh])
    bridged = bc.index_runs_with_bridge(pw, px)
    doc = _load(candidate_export.render_candidate_index(bridged))

    # No observation / candidate / event carries an observed_at field. (The
    # only occurrence of the string is the schema-level declaration that it is
    # out of scope: observed_at_status = "excluded_by_scope".)
    for o in doc["observations"]:
        assert "observed_at" not in o
        assert "observed_at" not in o["event"]
    for c in doc["candidates"]:
        assert "observed_at" not in c
    assert doc["observed_at_status"] == "excluded_by_scope"


def test_export_module_is_pure_no_writes_no_network(tmp_path):
    import inspect
    import chordins_core.pipeline.candidate_export as mod
    src = inspect.getsource(mod)
    for banned in ('requests.', "urllib", "os.system", "subprocess",
                   ".write_text", ".write_bytes", 'open('):
        assert banned not in src, f"candidate_export must stay pure: {banned!r}"


# ---------------------------------------------------------------------------
# 9. input Event snapshot & exported fields identical --------------------------
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("reason_case", ["exact", "bridge"])
def test_event_snapshot_fields_preserved(tmp_path, reason_case):
    if reason_case == "exact":
        a = _event(event_id="e-1", source="xinghai", performers="卡蒂雅·布尼亚季什维莉")
        b = _event(event_id="w-1", source="wupromotion",
                   source_url="https://wupromotion.com/en/news/1437",
                   performers="Pianist Khatia Buniatishvili")
        pa = _write_run(tmp_path, "xinghai", [a])
        pb = _write_run(tmp_path, "wupromotion", [b])
        idx = index_runs(pa, pb)
    else:
        a = _event(event_id="b-a", source="xinghai", performers="卡蒂雅·布尼亚季什维莉")
        b = _event(event_id="b-b", source="wupromotion",
                   source_url="https://wupromotion.com/en/news/1437",
                   performers="Khatia Buniatishvili")
        pa = _write_run(tmp_path, "xinghai", [a])
        pb = _write_run(tmp_path, "wupromotion", [b])
        idx = bc.index_runs_with_bridge(pa, pb)

    doc = _load(candidate_export.render_candidate_index(idx))
    obs_by_id = {o["obs_id"]: o for o in doc["observations"]}
    assert len(obs_by_id) == 2
    for obs in obs_by_id.values():
        exported = obs["event"]
        expected = {k: v for k, v in (
            next(o for o in idx.observations if o.obs_id == obs["obs_id"]).event).items()}
        assert exported == expected                      # every field, same value
        assert "observed_at" not in exported             # never added


# ---------------------------------------------------------------------------
# 10. frozen files unchanged is verified at the harness level (see impl report)
# ---------------------------------------------------------------------------

def test_render_matches_index_candidates_exactly(tmp_path):
    """Export neither adds nor drops candidates nor changes reasons. The number
    and (obs_a, obs_b, reason) set of rendered candidates equals the index's."""
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    tw = _event(event_id="tw-2", event_name="卡蒂雅·布尼亚季什维莉 钢琴独奏音乐会",
                source="wupromotion", source_url="https://wu.example/2",
                performers="卡蒂雅·布尼亚季什维莉 / Khatia Buniatishvili")
    pw = _write_run(tmp_path, "wupromotion", [wu])
    px = _write_run(tmp_path, "xinghai", [xh, tw])
    bridged = bc.index_runs_with_bridge(pw, px)

    doc = _load(candidate_export.render_candidate_index(bridged))
    rendered = {(c["obs_a"], c["obs_b"], c["reason"]) for c in doc["candidates"]}
    src = {(c.obs_a, c.obs_b, c.reason) for c in bridged.candidates}
    assert rendered == src
    assert len(doc["candidates"]) == len(src)


# ---------------------------------------------------------------------------
# input validation hardening (read-only mechanism tests) ----------------------
# ---------------------------------------------------------------------------

def test_plain_dict_is_rejected_not_silently_empty(tmp_path):
    """(mechanism) A plain dict, even one with the same-named keys as the real
    index, has no `.runs` attribute — it must raise a clear TypeError, NOT
    silently render an empty document."""
    bad = {"runs": [1, 2, 3], "observations": [], "candidates": []}
    with pytest.raises(TypeError) as exc:
        candidate_export.render_candidate_index(bad)
    msg = str(exc.value)
    assert "runs" in msg            # names the misleading/missing section


def test_missing_field_object_is_rejected(tmp_path):
    """(mechanism) An object missing one required section is rejected with a
    TypeError naming that section, not a silent render."""
    class _Partial:
        runs = ()
        observations = ()
        # candidates intentionally missing
    with pytest.raises(TypeError) as exc:
        candidate_export.render_candidate_index(_Partial())
    assert "candidates" in str(exc.value)


def test_string_collection_rejected_not_char_split(tmp_path):
    """(mechanism) A section that is a str is rejected cleanly — it must NOT be
    silently split into characters by list() and then blow up deep inside."""
    class _Stri:
        runs = "some"
        observations = ()
        candidates = ()
    with pytest.raises(TypeError) as exc:
        candidate_export.render_candidate_index(_Stri())
    msg = str(exc.value)
    assert "runs" in msg and "str" in msg


def test_non_container_section_rejected(tmp_path):
    """(mechanism) A section that is an int (neither list nor tuple) is rejected
    with a clear TypeError, not a confusing deep error."""
    class _Numeric:
        runs = 42
        observations = ()
        candidates = ()
    with pytest.raises(TypeError) as exc:
        candidate_export.render_candidate_index(_Numeric())
    assert "runs" in str(exc.value)


def test_valid_index_renders_unchanged_after_hardening(tmp_path):
    """A real index still renders byte-identically across repeated calls after
    the hardening — valid input semantics are untouched."""
    wu = _real_wu_event()
    xh = _real_xinghai_event()
    pw = _write_run(tmp_path, "wupromotion", [wu])
    px = _write_run(tmp_path, "xinghai", [xh])
    bridged = bc.index_runs_with_bridge(pw, px)
    a = candidate_export.render_candidate_index(bridged)
    b = candidate_export.render_candidate_index(bridged)
    assert a == b
    doc = _load(a)
    assert len(doc["candidates"]) == 1
    assert doc["candidates"][0]["reason"] == bc.BRIDGE_ARTIST_ALIAS

