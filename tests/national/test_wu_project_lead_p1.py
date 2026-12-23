"""P1 — Project Lead lifecycle / migration / observation-separation tests.

These are FIXTURE-based unit tests (task allows fixtures for unit tests; the two
real-sample rounds are validated separately and reported separately). They cover
the 13 acceptance points in the P1 task:

  1. legacy => MIGRATED, new => NEW
  2. migration is idempotent (repeat run: no error, no re-classification)
  3. last_seen alone never yields ACTIVE
  4. verifiable recent actual-activity window yields ACTIVE
  5. non-verifiable actual activity stays NULL
  6. re-crawling an unchanged old announcement does not refresh last_activity
  7. ACTIVE->INACTIVE auto-transition is disabled
  8. CLOSED requires an explicit reason
  9. state-change history is traceable (project_changes)
 10. NOT_OBSERVED does not lower maturity
 11. REGRESS only on explicit counter-evidence
 12. city_maturity merge-update keeps other cities' state
 13. two incremental rounds don't duplicate projects or break history
"""
import gc
import json
import os
import shutil
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import date

import pytest

from chordins_core.sources import wu_project_lead as P

FIX_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "chordins_core",
                       "fixtures", "wu_promotion")


def _load(name):
    with open(os.path.join(FIX_DIR, name), encoding="utf-8") as fh:
        return fh.read()


HOME = _load("tour_slider.html")
_NEWS = {str(nid): _load(f"news_{nid}.html") for nid in
         (1411, 1424, 1432, 1436, 1437, 1441, 1447, 1448)}

TODAY = date(2026, 12, 11)


def _lead(key, group, city=None, ws=None, we=None, url="http://wupromotion.com"):
    return P.ProjectLead(
        key=key, group=group, window_start=ws, window_end=we,
        source_url=url, city_maturity=dict(city or {}))


@contextmanager
def _store():
    """Isolated temp-dir project store; on exit close + drop + GC + remove, so
    Windows releases the file lock before the dir is cleaned (avoids
    PermissionError on rmtree)."""
    td = tempfile.mkdtemp()
    store = P.ProjectTrackerStore(os.path.join(td, "leads.db"))
    try:
        yield store
    finally:
        store.close()
        del store
        gc.collect()
        shutil.rmtree(td, ignore_errors=True)


_LEGACY = """
    CREATE TABLE project_leads (
        key TEXT PRIMARY KEY, group_name TEXT NOT NULL,
        window_start TEXT, window_end TEXT, source_url TEXT,
        first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, current TEXT NOT NULL);
"""


@contextmanager
def _legacy_store(rows):
    """Build a legacy (pre-P1) project_leads table, seed it, then yield a store
    that has run _ensure_columns (lifecycle cols) but NOT yet migrate_legacy."""
    td = tempfile.mkdtemp()
    db = os.path.join(td, "legacy.db")
    conn = sqlite3.connect(db)
    conn.executescript(_LEGACY)
    for r in rows:
        conn.execute("INSERT INTO project_leads VALUES(?,?,?,?,?,?,?,?)", r)
    conn.commit()
    conn.close()
    store = P.ProjectTrackerStore(db)
    try:
        yield store
    finally:
        store.close()
        del store
        gc.collect()
        shutil.rmtree(td, ignore_errors=True)


# 1) legacy -> MIGRATED, new -> NEW
def test_migrated_vs_new_origin():
    with _legacy_store([(
        "wu:legacy@2026-12-01", "Legacy", "2026-12-01", "2026-12-15",
        "http://wupromotion.com", "2026-11-01T00:00:00", "2026-12-08T00:00:00",
        json.dumps({"group": "Legacy", "window_start": "2026-12-01",
                    "window_end": "2026-12-15", "source_url": "http://wupromotion.com",
                    "city_maturity": {"上海": "ANNOUNCED"}})),
    ]) as store:
        store.migrate_legacy("2026-12-11T00:00:00", today=TODAY)
        st = store._conn.execute(
            "SELECT lifecycle_origin FROM project_leads WHERE key=?",
            ("wu:legacy@2026-12-01",)).fetchone()[0]
        assert st == P.ORIGIN_MIGRATED, "legacy must be MIGRATED, not DEFAULT NEW"

        # A NEW project first-seen -> origin NEW.
        lead = next(l for l in P.discover_project_feed(HOME, _NEWS)
                    if "Jan Vogler" in l.group)
        store.upsert(lead, "2026-12-11T00:00:01", today=TODAY)
        st2 = store._conn.execute(
            "SELECT lifecycle_origin FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()[0]
        assert st2 == P.ORIGIN_NEW, "new project must be NEW"


# 2) migration idempotent
def test_migration_idempotent_no_reclassify():
    with _legacy_store([(
        "wu:p@2026-12-01", "P", "2026-12-01", "2026-12-15",
        "http://wupromotion.com", "2026-11-01", "2026-12-08",
        json.dumps({"group": "P", "city_maturity": {}})),
    ]) as store:
        n1 = store.migrate_legacy("2026-12-11T00:00:00", today=TODAY)
        first = store._conn.execute("SELECT COUNT(*) FROM project_changes").fetchone()[0]
        # repeat
        n2 = store.migrate_legacy("2026-12-11T00:00:30", today=TODAY)
        second = store._conn.execute("SELECT COUNT(*) FROM project_changes").fetchone()[0]
        assert n1 == 1 and n2 == 0, "only unclassified rows are touched"
        assert first == second, "no duplicate classification history"


# 3) windowless (no activity-time anchor) -> NULL 待分类, never ACTIVE/INACTIVE.
#    Principle: not being able to confirm activity != confirming inactivity.
def test_windowless_no_anchor_is_pending_null():
    with _store() as store:
        lead = _lead("wu:only-nowindow", "Only", city={"上海": P.STAGE_ANNOUNCED})
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        st = store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key='wu:only-nowindow'"
        ).fetchone()[0]
        # A pure announcement has NO activity-time anchor -> cannot confirm
        # activity, but that is NOT the same as confirming inactivity. Must be NULL.
        assert st is None, "windowless announcement must stay NULL (待分类), got %r" % st


# 3b) a clearly-past verifiable activity window -> INACTIVE
def test_past_window_is_inactive():
    with _store() as store:
        lead = _lead("wu:past@2026-09-16", "Past", ws="2026-09-16", we="2026-09-27")
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        st = store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key=?", (lead.key,)).fetchone()[0]
        assert st == P.LIFECYCLE_INACTIVE, "clearly-past window must be INACTIVE"


# 3c) only last_seen (recent crawl time), no window anchor -> NULL, never ACTIVE
def test_only_last_seen_no_anchor_is_not_active_or_inactive():
    with _store() as store:
        # windowless, no confirmed stop; last_seen is recent.
        lead = _lead("wu:onlyseen@nowindow", "OnlySeen",
                     city={"上海": P.STAGE_ANNOUNCED, "广州": P.STAGE_ANNOUNCED})
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        row = store._conn.execute(
            "SELECT lifecycle,last_seen FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()
        assert row[1].startswith("2026-12-11"), "last_seen is recent"
        # last_seen alone must not classify it ACTIVE or INACTIVE.
        assert row[0] is None, "only last_seen must keep it NULL (待分类)"


# 4) verifiable recent actual-activity window -> ACTIVE
def test_verifiable_window_yields_active():
    with _store() as store:
        lead = _lead("wu:active@2026-12-05", "Active", ws="2026-12-05", we="2026-12-16")
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        row = store._conn.execute(
            "SELECT lifecycle,last_activity FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()
        assert row[0] == P.LIFECYCLE_ACTIVE
        assert row[1] == "2026-12-16", "last_activity = window end (actual activity)"


# 5) non-verifiable actual activity stays NULL
def test_non_verifiable_activity_stays_null():
    with _store() as store:
        # Window whose end was honestly dropped -> not verifiably ongoing.
        lead = _lead("wu:noend@2026-11-29", "NoEnd", ws="2026-11-29", we=None)
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        st = store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key=?", (lead.key,)).fetchone()[0]
        assert st is None, "missing end bound cannot prove recent activity"


# 6) re-crawling an unchanged old announcement does not refresh last_activity
def test_repull_old_announcement_does_not_refresh_last_activity():
    with _store() as store:
        lead = _lead("wu:jv@2026-12-03", "Jan Vogler", ws="2026-12-03", we="2026-12-14")
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        la1 = store._conn.execute(
            "SELECT last_activity FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()[0]
        assert la1 == "2026-12-14"
        # Re-upsert SAME window later (window unchanged): last_activity must NOT move.
        store.upsert(lead, "2026-12-20T00:00:00", today=TODAY)
        la2 = store._conn.execute(
            "SELECT last_activity FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()[0]
        assert la2 == "2026-12-14", "unchanged window must not refresh last_activity"


# 6b) a source-provided REAL new activity window (forward move) correctly updates
#     last_activity to the NEW window's end; the new window is never overwritten
#     by the old one. (Problem-3 targeted test.)
def test_window_forward_update_refreshes_last_activity():
    with _store() as store:
        # First seen with an early window.
        lead = _lead("wu:fw@2026-11-10", "FW", ws="2026-11-10", we="2026-11-20")
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        la1 = store._conn.execute(
            "SELECT last_activity FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()[0]
        assert la1 == "2026-11-20", "initial last_activity = initial window end"
        # Source updates the window FORWARD to a real, later activity window.
        lead2 = _lead(lead.key, "FW", ws="2026-12-05", we="2026-12-16")
        store.upsert(lead2, "2026-12-11T00:00:01", today=TODAY)
        la2 = store._conn.execute(
            "SELECT last_activity FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()[0]
        assert la2 == "2026-12-16", \
            "new real window must move last_activity to the new window end, not keep old"
        # The window itself is the NEW one (old window is not retained).
        w = store._conn.execute(
            "SELECT window_start,window_end FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()
        assert (w[0], w[1]) == ("2026-12-05", "2026-12-16"), \
            "new window must not be overwritten by the old one"


# 6c) a window entirely in the FUTURE is not treated as already-past: it is not
#     INACTIVE (activity has not happened yet) and not ACTIVE (not covering today)
#     — it stays 待分类 until the real activity comes within the recent window.
def test_future_window_is_pending_not_inactive():
    with _store() as store:
        lead = _lead("wu:future@2027-01-05", "Future",
                     ws="2027-01-05", we="2027-01-15")
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        st = store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()[0]
        assert st != P.LIFECYCLE_ACTIVE, "future window is not current activity"
        assert st != P.LIFECYCLE_INACTIVE, \
            "future activity does not mean inactive — keep 待分类"
        assert st is None, "future window without recent anchor -> 待分类"


# 7) ACTIVE -> INACTIVE auto-transition is disabled
def test_no_auto_active_to_inactive():
    with _store() as store:
        lead = _lead("wu:longwindow@2026-12-05", "L", ws="2026-12-05", we="2026-12-16")
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        assert store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()[0] == P.LIFECYCLE_ACTIVE
        # Re-observe far later with SAME ended window: still ACTIVE (no auto degrade).
        store.upsert(lead, "2027-06-01T00:00:00", today=date(2027, 6, 1))
        st = store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()[0]
        assert st == P.LIFECYCLE_ACTIVE, "auto ACTIVE->INACTIVE must stay disabled"


# 8) CLOSED requires explicit reason
def test_closed_requires_explicit_reason():
    with _store() as store:
        lead = _lead("wu:c@2026-12-05", "C", ws="2026-12-05", we="2026-12-16")
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        with pytest.raises(ValueError):
            store.mark_closed(lead.key, "2026-12-11T00:00:00", "  ")
        # Explicit close with reason works and is never automatic.
        store.mark_closed(lead.key, "2026-12-11T00:00:00", "source withdrew the tour")
        st = store._conn.execute(
            "SELECT lifecycle,lifecycle_reason FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()
        assert st[0] == P.LIFECYCLE_CLOSED and st[1] == "source withdrew the tour"
        # A closed project can be reopened with an explicit reason -> REOPENED.
        store.reopen(lead.key, "2026-12-11T00:00:01", "announcement restored")
        st2 = store._conn.execute(
            "SELECT lifecycle,lifecycle_origin FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()
        assert st2[0] == P.LIFECYCLE_ACTIVE and st2[1] == P.ORIGIN_REOPENED
        # Nonexistent project raises.
        with pytest.raises(KeyError):
            store.mark_closed("wu:nope@nowindow", "2026-12-11T00:00:00", "x")


# 9) state-change history is traceable via project_changes
def test_lifecycle_history_traceable():
    with _store() as store:
        lead = _lead("wu:trace@2026-12-05", "Trace", ws="2026-12-05", we="2026-12-16")
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        store.mark_closed(lead.key, "2026-12-11T00:00:00", "cancelled")
        changes = store.changes(lead.key)
        kinds = [c["change_kind"] for c in changes]
        assert P.CHANGE_FIRST_SEEN in kinds
        assert P.LIFECYCLE_ACTIVE in kinds
        assert P.CHANGE_CLOSED in kinds
        # trace detail carries origin / evidence_type / evidence_time / classified_at.
        act = [c for c in changes if c["change_kind"] == P.LIFECYCLE_ACTIVE][0]
        det = json.loads(act["detail"])
        assert det["origin"] == P.ORIGIN_NEW
        assert det["evidence_type"] == "window"
        assert det["evidence_time"] == "2026-12-16"
        assert "classified_at" in det


def test_migrated_classification_trace_has_evidence():
    with _legacy_store([(
        "wu:legacy@2026-12-01", "Legacy", "2026-12-01", "2026-12-15",
        "http://wupromotion.com", "2026-11-01", "2026-12-08",
        json.dumps({"group": "Legacy", "city_maturity": {"上海": "ANNOUNCED"}})),
    ]) as store:
        store.migrate_legacy("2026-12-11T00:00:00", today=TODAY)
        ch = store.changes("wu:legacy@2026-12-01")
        assert any(c["change_kind"] == P.LIFECYCLE_ACTIVE for c in ch)
        act = [c for c in ch if c["change_kind"] == P.LIFECYCLE_ACTIVE][0]
        det = json.loads(act["detail"])
        assert det["origin"] == P.ORIGIN_MIGRATED
        assert det["evidence_type"] == "window"
        assert det["evidence_time"] == "2026-12-15"


# 10) NOT_OBSERVED does not lower maturity
def test_not_observed_keeps_maturity():
    with _store() as store:
        lead = _lead("wu:notobs@2026-12-05", "N", ws="2026-12-05", we="2026-12-16",
                     city={"上海": P.STAGE_STOP_CONFIRMED, "广州": P.STAGE_STOP_CONFIRMED})
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        # Round 2 only confirms 上海 (广州 absent this round -> NOT_OBSERVED).
        lead2 = _lead(lead.key, "N", ws="2026-12-05", we="2026-12-16",
                      city={"上海": P.STAGE_STOP_CONFIRMED})
        store.upsert(lead2, "2026-12-12T00:00:00", today=TODAY)
        merged = store._conn.execute(
            "SELECT current FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()[0]
        cm = json.loads(merged)["city_maturity"]
        assert cm["广州"] == P.STAGE_STOP_CONFIRMED, "absent city keeps its maturity"
        assert cm["上海"] == P.STAGE_STOP_CONFIRMED


# 11) REGRESS only on explicit counter-evidence — no auto REGRESS in upsert
def test_no_auto_regress_without_explicit_counterevidence():
    with _store() as store:
        lead = _lead("wu:reg@2026-12-05", "R", ws="2026-12-05", we="2026-12-16",
                     city={"上海": P.STAGE_STOP_CONFIRMED})
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        # A later round where 上海 is not observed must NOT regress it.
        lead2 = _lead(lead.key, "R", ws="2026-12-05", we="2026-12-16", city={})
        store.upsert(lead2, "2026-12-12T00:00:00", today=TODAY)
        merged = json.loads(store._conn.execute(
            "SELECT current FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()[0])["city_maturity"]
        assert merged["上海"] == P.STAGE_STOP_CONFIRMED
        # No REGRESS change in history.
        assert all(c["change_kind"] != P.CHANGE_REGRESS for c in store.changes(lead.key))


# 12) city_maturity merge-update keeps other cities' state
def test_city_maturity_merge_update_keeps_other_cities():
    with _store() as store:
        lead = _lead("wu:merge@2026-12-05", "M", ws="2026-12-05", we="2026-12-16",
                     city={"上海": P.STAGE_STOP_CONFIRMED,
                           "北京": P.STAGE_STOP_CONFIRMED,
                           "西安": P.STAGE_STOP_CONFIRMED})  # incl. non-primary
        store.upsert(lead, "2026-12-11T00:00:00", today=TODAY)
        # Round 2 only announces 上海; 北京/西安 absent this round.
        lead2 = _lead(lead.key, "M", ws="2026-12-05", we="2026-12-16",
                      city={"上海": P.STAGE_ANNOUNCED})
        store.upsert(lead2, "2026-12-12T00:00:00", today=TODAY)
        cm = json.loads(store._conn.execute(
            "SELECT current FROM project_leads WHERE key=?",
            (lead.key,)).fetchone()[0])["city_maturity"]
        # 上海 had STOP_CONFIRMED and this round only announces it -> per v3 1.4
        # "OBSERVED_ANNOUNCED 维持, 不降低": it stays STOP_CONFIRMED (no downgrade on
        # a single round of weak evidence; only explicit REGRESS lowers).
        assert cm["上海"] == P.STAGE_STOP_CONFIRMED
        # absent cities keep their prior confirmed state (merge, not overwrite).
        assert cm["北京"] == P.STAGE_STOP_CONFIRMED
        assert cm["西安"] == P.STAGE_STOP_CONFIRMED


# 13) two incremental rounds don't duplicate projects or break history
def test_two_rounds_no_duplicate_and_history_continuous():
    with _store() as store:
        for when in ("2026-12-11T00:00:00", "2026-12-12T00:00:00"):
            for lead in P.discover_project_feed(HOME, _NEWS):
                store.upsert(lead, when, today=TODAY)
        n = store.count()
        assert n == len(P.discover_project_feed(HOME, _NEWS)), "no duplicate projects"
        # first_seen preserved, last_seen advanced.
        row = store._conn.execute(
            "SELECT first_seen,last_seen FROM project_leads WHERE key=?",
            ("wu:Jan Vogler@2026-12-03",)).fetchone()
        assert row[0].startswith("2026-12-11") and row[1].startswith("2026-12-12")
        # Per-city observation history is continuous across both rounds.
        obs = store.observations("wu:Jan Vogler@2026-12-03")
        times = {o["observed_at"][:10] for o in obs}
        assert {"2026-12-11", "2026-12-12"} <= times
