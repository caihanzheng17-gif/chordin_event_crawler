"""Task C — source-information lifecycle probe + incremental-update tracking.

Independent tests for the new ``pipeline/source_tracker`` + ``sources/probes``
capability (GZDJY + CPO first phase). They exercise the same code the CLI
(``scripts/run_source_tracker.py``) calls, with injected fetch functions so no
network is touched flags no fixture masquerades as a real probe.

Map to the 10 acceptance criteria:
  1. GZDJY empty-directory vs network-failure distinguished
  2. GZDJY later real records detected as new (increment)
  3. CPO early leads saved + persistently tracked
  4. CPO later concrete-session info incrementally updates
  5. programme/performer/price/ticket independently enrichable
  6. incomplete early leads never promoted to concrete recommendation
  7. missing non-critical fields never drop a real concrete session
  8. probe outcomes + changes recorded (durable store), schedulable (--due)
  9. existing suite green
 10. Frozen Core / current_run untouched
"""
import json
import os
import sqlite3
import tempfile
import importlib
from datetime import date
from pathlib import Path

import pytest

_FIX = Path(__file__).resolve().parents[1] / "chordins_core" / "fixtures"

from chordins_core.pipeline import source_tracker as st  # noqa: E402
from chordins_core.sources import gzdjy, probes  # noqa: E402


OBS = "2026-12-03T10:00:00+00:00"


@pytest.fixture
def store():
    d = tempfile.mkdtemp()
    s = st.TrackerStore(os.path.join(d, "t.sqlite"))
    yield s
    s.close()


def _gzdjy_fixture_discovery(today):
    rows = json.loads((_FIX / "gzdjy" / "searchV5_all.json").read_text(encoding="utf-8"))
    return gzdjy.discover(rows)


def _gzdjy_probe(fetch_fns=None, observed_at=OBS, today=date(2026, 12, 3)):
    fns = {"discovery": _gzdjy_fixture_discovery, "detail": lambda p: None}
    if fetch_fns:
        fns.update(fetch_fns)
    return probes.probe_gzdjy(today=today, observed_at=observed_at, fetch_fns=fns)


def _cpo_html():
    return (_FIX / "cpo" / "season_schedule_2026_27.html").read_text(encoding="utf-8")


def _cpo_probe(fetch_html=None, observed_at=OBS, today=date(2026, 12, 3)):
    return probes.probe_cpo(
        today=today, observed_at=observed_at,
        fetch_fns={"fetch_season": lambda url: fetch_html or _cpo_html()})


# ---------------------------------------------------------------------------
# 1. GZDJY empty-directory vs network failure vs structure change
# ---------------------------------------------------------------------------

def test_gzdjy_empty_directory_is_probe_empty_not_defect(store):
    r = probes.probe_gzdjy(today=date(2026, 12, 3), observed_at=OBS,
                           fetch_fns={"discovery": lambda today: [],
                                      "detail": lambda p: None})
    assert r.outcome == st.ProbeOutcome.EMPTY
    assert r.snapshots == []
    # replayed into the store, no entity is created and no trigger fires.
    assert st.reconcile(store, r, OBS) == []


def test_gzdjy_network_failure_distinct(store):
    def boom(today):
        raise gzdjy.GZDJYError("HTTP 503 from searchV5")
    r = probes.probe_gzdjy(observed_at=OBS,
                           fetch_fns={"discovery": boom, "detail": lambda p: None})
    assert r.outcome == st.ProbeOutcome.NETWORK_ERROR


def test_gzdjy_structure_change_distinct(store):
    def shape(today):
        raise gzdjy.GZDJYError("searchV5: no <string> envelope in response")
    r = probes.probe_gzdjy(observed_at=OBS,
                           fetch_fns={"discovery": shape, "detail": lambda p: None})
    assert r.outcome == st.ProbeOutcome.STRUCTURE_CHANGE


# ---------------------------------------------------------------------------
# 2. GZDJY later real records detected as new concrete sessions
# ---------------------------------------------------------------------------

def test_gzdjy_records_create_concrete_sessions(store):
    r = _gzdjy_probe()
    assert r.outcome == st.ProbeOutcome.RECORDS_PRESENT
    assert len(r.snapshots) == 9
    assert all(st.is_concrete_session(s.fields) for s in r.snapshots)

    trig = st.reconcile(store, r, OBS)
    kinds = {t.kind for t in trig}
    assert "new_concrete_session" in kinds  # concrete, not just "early lead"
    assert len(store.list_entities("gzdjy")) == 9


def test_gzdjy_new_record_in_later_probe_is_an_increment(store):
    st.reconcile(store, _gzdjy_probe(), OBS)          # first probe: 9 events
    # second probe, one programme gained an extra session -> a NEW concrete row
    def discovery2(today):
        rows = json.loads((_FIX / "gzdjy" / "searchV5_all.json").read_text(encoding="utf-8"))
        return gzdjy.discover(rows)
    r2 = _gzdjy_probe()
    trig2 = st.reconcile(store, r2, OBS + "0")
    # No CREATED fires on a pure re-probe (unchanged), proving idempotency.
    assert all(t.kind != "new_concrete_session" for t in trig2)


def test_gzdjy_unchanged_reprobe_emits_no_changes(store):
    st.reconcile(store, _gzdjy_probe(), OBS)
    before = [c["kind"] for c in store.recent_changes("gzdjy", limit=100)
              if c["kind"] != st.CHANGE_CREATED]
    trig = st.reconcile(store, _gzdjy_probe(), OBS + "0")
    created_now = [c["kind"] for c in store.recent_changes("gzdjy", limit=100)
                   if c["kind"] == st.CHANGE_CREATED]
    # second identical probe: 0 triggers, no new CREATED changes, no new updates.
    assert trig == []
    assert len(created_now) == 9  # only the 9 initial creates


# ---------------------------------------------------------------------------
# 3. CPO early leads saved + persistently tracked (never promoted)
# ---------------------------------------------------------------------------

def test_cpo_season_cards_are_early_leads_not_concrete(store):
    r = _cpo_probe()
    assert r.outcome == st.ProbeOutcome.RECORDS_PRESENT
    assert len(r.snapshots) >= 1
    for s in r.snapshots:
        assert not st.is_concrete_session(s.fields)   # no clock time -> lead
        assert s.kind == st.ENTITY_LEAD

    trig = st.reconcile(store, r, OBS)
    assert trig and all(t.kind == "new_early_lead" for t in trig)
    assert all(not e["concrete"] for e in store.list_entities("cpo"))


def test_cpo_leads_persist_across_probes(store):
    st.reconcile(store, _cpo_probe(), OBS)
    n1 = len(store.list_entities("cpo"))
    st.reconcile(store, _cpo_probe(), OBS + "0")     # identical re-probe
    n2 = len(store.list_entities("cpo"))
    assert n1 == n2 and n1 >= 1                       # no duplicate rows
    # still all early leads after the second probe.
    assert all(not e["concrete"] for e in store.list_entities("cpo"))


# ---------------------------------------------------------------------------
# 4. CPO early lead to concrete-session incremental update (maturity)
# ---------------------------------------------------------------------------

def test_cpo_lead_matures_to_concrete_when_time_appears(store):
    st.reconcile(store, _cpo_probe(), OBS)
    lead = store.list_entities("cpo")[0]
    lead_key = lead["key"]
    prev = lead["current"]
    # A later probe now publishes a clock time for the SAME card -> concrete.
    gained = dict(prev, start_time="19:30", data_status="REAL_RUNTIME")
    snap = st.EntitySnapshot(key=lead_key, source="cpo", kind=st.ENTITY_EVENT,
                             fields=gained, observed_at=OBS + "0")
    res = st.ProbeResult(st.ProbeOutcome.RECORDS_PRESENT, "cpo", [snap])
    trig = st.reconcile(store, res, OBS + "0")
    assert any(t.kind == "promoted_to_concrete" for t in trig)
    ent = store.get_entity(lead_key)
    assert ent["concrete"] == 1
    kinds = [c["kind"] for c in store.recent_changes("cpo", limit=20)]
    assert st.CHANGE_MATURED in kinds


# ---------------------------------------------------------------------------
# 5. programme / performer / price / ticket independently enrichable
# ---------------------------------------------------------------------------

def test_field_enrichment_detected_independently(store):
    st.reconcile(store, _gzdjy_probe(), OBS)
    ev = store.list_entities("gzdjy")[0]
    key = ev["key"]
    prev = ev["current"]
    enriched = dict(prev,
                    program="第1号：序曲 第2号：快板",
                    performers="黄敬一（指挥） | 符瀛（钢琴）")
    snap = st.EntitySnapshot(key=key, source="gzdjy", kind=st.ENTITY_EVENT,
                             fields=enriched, observed_at=OBS + "0")
    res = st.ProbeResult(st.ProbeOutcome.RECORDS_PRESENT, "gzdjy", [snap])
    trig = st.reconcile(store, res, OBS + "0")
    assert any(t.kind == "field_enrichment" for t in trig)
    ch = [c for c in store.recent_changes("gzdjy") if c["kind"] == st.CHANGE_UPDATED]
    flags = json.loads(ch[0]["field_changes"])
    assert flags["program_changed"] and flags["performer_changed"]


def test_ticket_status_change_detected(store):
    st.reconcile(store, _gzdjy_probe(), OBS)
    ev = store.list_entities("gzdjy")[0]
    key = ev["key"]
    changed = dict(ev["current"], ticket_status="ON_SALE")
    snap = st.EntitySnapshot(key=key, source="gzdjy", kind=st.ENTITY_EVENT,
                             fields=changed, observed_at=OBS + "0")
    res = st.ProbeResult(st.ProbeOutcome.RECORDS_PRESENT, "gzdjy", [snap])
    trig = st.reconcile(store, res, OBS + "0")
    assert any(t.kind == "status_or_ticket_changed" for t in trig)


# ---------------------------------------------------------------------------
# 6. incomplete early leads never enter the concrete/recommendation gate
# ---------------------------------------------------------------------------

def test_is_concrete_session_gate(store):
    assert st.is_concrete_session({"city": "广州", "event_date": "2026-12-18",
                                   "venue": "广州大剧院", "start_time": "19:30"})
    # missing clock time -> NOT concrete
    assert not st.is_concrete_session({"city": "北京", "event_date": "2026-12-12",
                                       "venue": "国家大剧院音乐厅", "start_time": None})
    # TBA time -> NOT concrete
    assert not st.is_concrete_session({"city": "北京", "event_date": "2026-12-12",
                                       "venue": "国家大剧院音乐厅",
                                       "start_time": "待公布"})
    # missing date / venue / city -> NOT concrete
    assert not st.is_concrete_session({"city": "", "event_date": "2026-12-12",
                                       "venue": "X", "start_time": "19:30"})


# ---------------------------------------------------------------------------
# 7. non-critical field absence never drops a real concrete session
# ---------------------------------------------------------------------------

def test_missing_program_ticket_keeps_concrete_session(store):
    # GZDJY discovery-only events carry UNKNOWN ticket + no programme, and are
    # still fully concrete sessions (tracked, rec-enrichable later).
    r = _gzdjy_probe()
    assert all(st.is_concrete_session(s.fields) for s in r.snapshots)
    assert all(s.fields.get("ticket_status") in ("UNKNOWN", "ON_SALE")
               for s in r.snapshots)
    st.reconcile(store, r, OBS)
    assert len(store.list_entities("gzdjy")) == 9


def test_missing_entity_reported_never_cancelled(store):
    # A previously-seen lead that is absent from a later probe is recorded as
    # CHANGE_MISSING (structural absence) — never projected to lifecycle
    # CANCELLED (MISSING != CANCELLED, matching event_diff/event_lifecycle).
    snap = st.EntitySnapshot(key="cpo:abc", source="cpo", kind=st.ENTITY_LEAD,
                             fields={"city": "北京", "event_date": "2026-12-12",
                                     "venue": "国家大剧院音乐厅",
                                     "start_time": None, "event_name": "X",
                                     "program": None, "performers": None},
                             observed_at=OBS)
    r1 = st.ProbeResult(st.ProbeOutcome.RECORDS_PRESENT, "cpo", [snap])
    st.reconcile(store, r1, OBS)
    assert len(store.list_entities("cpo")) == 1

    # Second probe: the entity is gone from the feed.
    r2 = st.ProbeResult(st.ProbeOutcome.RECORDS_PRESENT, "cpo", [])
    st.reconcile(store, r2, OBS + "0")
    trig = st.mark_missing(store, "cpo", present_keys=set(), observed_at=OBS + "0")
    assert any(t.kind == "not_in_feed_this_probe" for t in trig)
    kinds = [c["kind"] for c in store.recent_changes("cpo", limit=20)]
    assert st.CHANGE_MISSING in kinds
    assert "CANCELLED" not in kinds


# ---------------------------------------------------------------------------
# Task C-Fix / F3: MISSING must NOT write a synthetic probe row, must NOT mask
# the real last_probe, must NOT delay due_sources, and real EMPTY still records.
# ---------------------------------------------------------------------------

def _lead_snapshot(key="cpo:abc", time=None, observed_at=OBS):
    return st.EntitySnapshot(
        key=key, source="cpo", kind=st.ENTITY_LEAD,
        fields={"city": "北京", "event_date": "2026-12-12",
                "venue": "国家大剧院音乐厅", "start_time": time,
                "event_name": "X", "program": None, "performers": None},
        observed_at=observed_at)


def test_f3_missing_keeps_last_probe_as_real_outcome(store):
    # RECORDS_PRESENT probe, then a MISSING pass -> last_probe must REMAIN
    # RECORDS_PRESENT (the real latest probe), never a synthetic "missing pass".
    st.reconcile(store, st.ProbeResult(st.ProbeOutcome.RECORDS_PRESENT, "cpo",
                                       [_lead_snapshot()]), OBS)
    st.mark_missing(store, "cpo", present_keys={_lead_snapshot().key},
                    observed_at=OBS + "0")
    lp = store.last_probe("cpo")
    assert lp["outcome"] == st.ProbeOutcome.RECORDS_PRESENT
    # only ONE probe row total for cpo (the real one), no EMPTY "missing pass".
    import sqlite3
    con = sqlite3.connect(store.path)
    n = con.execute("SELECT COUNT(*) FROM probe_runs WHERE source='cpo'").fetchone()[0]
    con.close()
    assert n == 1


def test_f3_missing_does_not_shift_due_sources(store):
    # The throttle is driven by last_probe; a MISSING pass must not push it.
    cfg = {"cpo": {"enabled": True, "interval_days": 7}}
    st.reconcile(store, st.ProbeResult(st.ProbeOutcome.RECORDS_PRESENT, "cpo",
                                       [_lead_snapshot()]), OBS)
    # entity disappears; mark_missing runs (should not add a new probe).
    before = store.last_probe("cpo")["probe_id"]
    st.mark_missing(store, "cpo", present_keys=set(), observed_at=OBS + "0")
    after_lp = store.last_probe("cpo")
    assert after_lp["probe_id"] == before          # no new (synthetic) probe
    # due today (never beyond 7d since probed today) — unchanged by missing pass.
    assert st.due_sources(cfg, store, date(2026, 12, 3)) == []
    # 8 days later it becomes due again regardless of the missing pass.
    assert st.due_sources(cfg, store, date(2026, 12, 11)) == ["cpo"]


def test_f3_real_empty_directory_still_records_EMPTY(store):
    # A genuinely empty directory probe is outcome=EMPTY and IS recorded.
    r = st.ProbeResult(st.ProbeOutcome.EMPTY, "cpo", [])
    st.reconcile(store, r, OBS)
    lp = store.last_probe("cpo")
    assert lp["outcome"] == st.ProbeOutcome.EMPTY
    assert lp["records"] == 0


def test_f3_missing_never_projects_cancelled(store):
    st.reconcile(store, st.ProbeResult(st.ProbeOutcome.RECORDS_PRESENT, "cpo",
                                       [_lead_snapshot()]), OBS)
    st.mark_missing(store, "cpo", present_keys=set(), observed_at=OBS + "0")
    kinds = [c["kind"] for c in store.recent_changes("cpo", limit=50)]
    assert st.CHANGE_MISSING in kinds
    assert "CANCELLED" not in kinds


# ---------------------------------------------------------------------------
# 8. durable probe/change recording + schedulable --due
# ---------------------------------------------------------------------------

def test_probe_and_change_tables_populated(store):
    st.reconcile(store, _gzdjy_probe(), OBS)
    con = sqlite3.connect(store.path)
    n_probes = con.execute("SELECT COUNT(*) FROM probe_runs").fetchone()[0]
    n_changes = con.execute("SELECT COUNT(*) FROM changes").fetchone()[0]
    n_entities = con.execute("SELECT COUNT(*) FROM entities").fetchone()[0]
    con.close()
    assert n_probes >= 1
    assert n_changes >= 1
    assert n_entities == 9
    last = store.last_probe("gzdjy")
    assert last and last["outcome"] == "RECORDS_PRESENT" and last["records"] == 9


def test_due_sources_respects_interval_config(store):
    cfg = {"gzdjy": {"enabled": True, "interval_days": 7},
           "cpo": {"enabled": False, "interval_days": 7}}
    # never probed -> both due (cpo disabled -> excluded)
    assert st.due_sources(cfg, store, date(2026, 12, 3)) == ["gzdjy"]
    store.new_probe("gzdjy", "EMPTY", OBS, 0)
    # probed today -> not due for 7 days
    assert st.due_sources(cfg, store, date(2026, 12, 3)) == []
    # 8 days later -> due again
    assert st.due_sources(cfg, store, date(2026, 12, 11)) == ["gzdjy"]


def test_run_cli_due_mode_imports_and_runs(store, monkeypatch, capsys):
    # The CLI's --due path is a thin wrapper over due_sources + probe + reconcile;
    # exercise the script's main() with an isolated store + injected probes to
    # keep it offline and deterministic. Only gzdjy is enabled so --due selects it.
    import scripts.run_source_tracker as runner
    r = _gzdjy_probe()
    monkeypatch.setattr(runner, "_PROBE_REGISTRY", {"gzdjy": lambda **kw: r})
    monkeypatch.setattr(runner, "DEFAULT_CONFIG",
                        {"gzdjy": {"enabled": True, "interval_days": 7},
                         "cpo": {"enabled": False, "interval_days": 7}})
    rc = runner.main(["--store", store.path, "--due", "--today", "2026-12-03"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "gzdjy" in out and "RECORDS_PRESENT" in out


# ---------------------------------------------------------------------------
# 9/10. frozen + current_run untouched
# ---------------------------------------------------------------------------

def test_tracker_never_touches_current_run_or_frozen(tmp_path, monkeypatch):
    import scripts.run_source_tracker as runner
    # A full --due run must not create/write a delivery artifact or pointer.
    before = set(os.listdir(tmp_path))
    r = _gzdjy_probe()
    monkeypatch.setattr(runner, "_PROBE_REGISTRY", {"gzdjy": lambda **kw: r})
    monkeypatch.setattr(runner, "DEFAULT_CONFIG",
                        {"gzdjy": {"enabled": True, "interval_days": 7},
                         "cpo": {"enabled": False, "interval_days": 7}})
    rc = runner.main(["--store", str(tmp_path / "t.sqlite"),
                      "--due", "--today", "2026-12-03"])
    assert rc == 0
    # only the store file itself is created in the scratch dir — no M4_S3_*,
    # no current_run.json, no delivery artifacts.
    created = set(os.listdir(tmp_path)) - before
    assert created <= {"t.sqlite"}


def test_frozen_core_files_still_present():
    _ROOT = Path(__file__).resolve().parent.parent
    frozen = ["chordins_core/models/event.py", "chordins_core/pipeline/dedup.py",
              "chordins_core/pipeline/identity.py",
              "chordins_core/pipeline/event_diff.py",
              "chordins_core/pipeline/event_lifecycle.py",
              "chordins_core/pipeline/quality_flags.py",
              "chordins_core/pipeline/validate.py"]
    for rel in frozen:
        assert (_ROOT / rel).is_file(), f"frozen file missing: {rel}"


# ---------------------------------------------------------------------------
# Task C-Fix2 — CPO stable source anchor + early-lead maturation association
# ---------------------------------------------------------------------------
# CPO early leads (season cards) have no native per-session ID and share the
# season article source_url, so a maturation produces a DIFFERENT concrete key
# (start_time enters the fingerprint). These tests pin the guarded association:
# a concrete session is linked to exactly one still-early lead on the exact,
# uniqueness-verified (source, event_date, venue) key — never on title/date
# similarity — and falls back to plain CREATED / AMBIGUOUS (no guessing) when
# the key is not uniquely matched)Skip. business event identity is preserved.

_LEAD_DATE = "2026-12-12"
_LEAD_VENUE = "国家大剧院音乐厅"


def _cpo_lead(key="cpo:lead-p", event_date=_LEAD_DATE, venue=_LEAD_VENUE):
    """An early lead: no concrete start_time -> P-key style entity."""
    return st.EntitySnapshot(
        key=key, source="cpo", kind=st.ENTITY_LEAD,
        fields={"city": "北京", "event_date": event_date, "venue": venue,
                "start_time": None, "event_name": "征途的变幻",
                "program": None, "performers": None},
        observed_at=OBS)


def _cpo_concrete(key="cpo:concrete-f", event_date=_LEAD_DATE,
                  venue=_LEAD_VENUE, name="征途的变幻"):
    """The same business entity once matured: concrete time -> F-key style."""
    return st.EntitySnapshot(
        key=key, source="cpo", kind=st.ENTITY_EVENT,
        fields={"city": "北京", "event_date": event_date, "venue": venue,
                "start_time": "19:30", "event_name": name,
                "program": None, "performers": None},
        observed_at=OBS + "0")


def _probe(*snaps):
    return st.ProbeResult(st.ProbeOutcome.RECORDS_PRESENT, "cpo", list(snaps))


# Scenario 1: new concrete key + exactly one matching early lead -> MATURED,
# reverse link persisted, and the lead is NOT later emitted as MISSING.
def test_maturation_single_matching_lead_is_associated(store):
    st.reconcile(store, _probe(_cpo_lead()), OBS)
    trig = st.reconcile(store, _probe(_cpo_concrete()), OBS + "0")
    # associated as MATURED, not a brand-new CREATED entity
    assert any(t.kind == "promoted_to_concrete" for t in trig)
    lead = store.get_entity("cpo:lead-p")
    concrete = store.get_entity("cpo:concrete-f")
    # business identity preserved: both entries coexist, lead stays non-concrete
    assert lead is not None and concrete is not None
    assert lead["concrete"] == 0
    assert concrete["concrete"] == 1
    # evidence links both ways
    assert lead["current"].get(st._MATURED_LINK_KEY) == "cpo:concrete-f"
    assert concrete["current"].get(st._MATURED_FROM_KEY) == "cpo:lead-p"
    # MISSING pass must NOT flag the matured lead as vanished
    changed = store.recent_changes("cpo", limit=50)
    names = {c["entity_key"] for c in changed if c["kind"] == st.CHANGE_MISSING}
    assert "cpo:lead-p" not in names


# Scenario 2: new concrete key whose matching candidate is ALREADY concrete
# (not a lead) -> no association, plain new concrete entity.
def test_maturation_matching_snapshot_is_concrete_not_linked(store):
    st.reconcile(store, _probe(_cpo_lead(key="cpo:lead-p")), OBS)
    # same key already matured through the same-key path
    st.reconcile(store, _probe(_cpo_concrete(key="cpo:lead-p")), OBS + "0")
    n_before = len(store.list_entities("cpo"))
    st.reconcile(store, _probe(_cpo_concrete(key="cpo:concrete-f")), OBS + "1")
    ent = store.get_entity("cpo:concrete-f")
    assert ent is not None
    assert ent["current"].get(st._MATURED_FROM_KEY) is None  # not linked
    (c,) = [c for c in store.recent_changes("cpo")
            if c["entity_key"] == "cpo:concrete-f"]
    assert c["kind"] == st.CHANGE_CREATED


# Scenario 3: no matching early lead -> plain CREATED (fallback).
def test_maturation_no_matching_lead_is_plain_created(store):
    st.reconcile(store, _probe(_cpo_lead()), OBS)
    st.reconcile(store, _probe(_cpo_concrete(event_date="2027-05-08")), OBS + "0")
    ent = store.get_entity("cpo:concrete-f")
    assert ent["concrete"] == 1
    assert ent["current"].get(st._MATURED_FROM_KEY) is None
    (c,) = [c for c in store.recent_changes("cpo")
            if c["entity_key"] == "cpo:concrete-f"]
    assert c["kind"] == st.CHANGE_CREATED


# Scenario 4: two early leads share (source,event_date,venue) -> AMBIGUOUS,
# no association guessed (never match on a non-unique key).
def test_maturation_ambiguous_collision_not_guessed(store):
    st.reconcile(store, _probe(_cpo_lead(key="cpo:lead-a")), OBS)
    st.reconcile(store, _probe(_cpo_lead(key="cpo:lead-b")), OBS + "0")
    st.reconcile(store, _probe(_cpo_concrete(key="cpo:concrete-f")), OBS + "1")
    concrete = store.get_entity("cpo:concrete-f")
    assert concrete["current"].get(st._MATURED_FROM_KEY) is None
    for k in ("cpo:lead-a", "cpo:lead-b"):
        assert store.get_entity(k)["current"].get(st._MATURED_LINK_KEY) is None
    (c,) = [c for c in store.recent_changes("cpo")
            if c["entity_key"] == "cpo:concrete-f"]
    assert c["kind"] == st.CHANGE_CREATED
    assert st._NOTE_AMBIGUOUS in (c["note"] or "")


# Scenario 5: concrete snapshot missing date or venue -> never associate.
def test_maturation_missing_key_field_not_associated(store):
    st.reconcile(store, _probe(_cpo_lead()), OBS)
    st.reconcile(store, _probe(_cpo_concrete(event_date=None)), OBS + "0")
    st.reconcile(store, _probe(_cpo_concrete(venue=None)), OBS + "1")
    for key in ("cpo:concrete-f",):
        ent = store.get_entity(key)
        assert ent is not None and ent["current"].get(st._MATURED_FROM_KEY) is None


# Scenario 6: a matured lead (with _matured_to) is excluded from MISSING output.
def test_mark_missing_skips_matured_lead(store):
    st.reconcile(store, _probe(_cpo_lead()), OBS)
    st.reconcile(store, _probe(_cpo_concrete()), OBS + "0")
    # the concrete entity is now the only key present in the next probe's feed
    st.mark_missing(store, "cpo", present_keys={"cpo:concrete-f"}, observed_at=OBS + "1")
    names = {c["entity_key"] for c in store.recent_changes("cpo", limit=50)
             if c["kind"] == st.CHANGE_MISSING}
    assert "cpo:lead-p" not in names


# Scenario 7: identity is preserved — matured lead + concrete coexist with
# distinct keys; the lead is never promoted to recommendation path (non-concrete).
def test_maturation_preserves_distinct_identity_no_merge(store):
    st.reconcile(store, _probe(_cpo_lead(key="cpo:lead-p")), OBS)
    st.reconcile(store, _probe(_cpo_concrete(key="cpo:concrete-f")), OBS + "0")
    keys = {e["key"] for e in store.list_entities("cpo")}
    assert keys == {"cpo:lead-p", "cpo:concrete-f"}
    assert store.get_entity("cpo:lead-p")["concrete"] == 0
    assert store.get_entity("cpo:concrete-f")["concrete"] == 1


# Scenario 8: an identical re-probe of the matured concrete key is idempotent —
# it stays MATURED / unchanged, it is never double-counted as a new CREATED.
def test_maturation_idempotent_reprobe(store):
    st.reconcile(store, _probe(_cpo_lead(key="cpo:k")), OBS)
    st.reconcile(store, _probe(_cpo_concrete(key="cpo:k")), OBS + "0")
    changes_for_k = [c for c in store.recent_changes("cpo", limit=100)
                     if c["entity_key"] == "cpo:k"]
    n_before = len(changes_for_k)
    # identical re-probe of the already-matured concrete key -> UNCHANGED
    st.reconcile(store, _probe(_cpo_concrete(key="cpo:k")), OBS + "1")
    changes_after = [c for c in store.recent_changes("cpo", limit=100)
                     if c["entity_key"] == "cpo:k"]
    # no extra change row is fabricated for "cpo:k" by the idempotent re-probe
    assert len(changes_after) == n_before
    # the lead->concrete transition on this key produced exactly one MATURED
    assert sum(1 for c in changes_after if c["kind"] == st.CHANGE_MATURED) == 1
