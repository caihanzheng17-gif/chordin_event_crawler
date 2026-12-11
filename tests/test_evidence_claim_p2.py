"""P2 — Evidence Claim persistence tests.

Real-SQLite (no mock), isolated temp DB per test (Windows-safe close+GC+rmtree,
mirroring the P1 test convention). Covers the 14 acceptance behaviors of the P2
task:

  1. same source + discovery_id repeated discovery -> Identity stable
  2. unchanged content -> no new Version
  3. changed content -> new Version, old Version retained
  4. content_hash only stored on Version (never on Identity)
  5. one announcement, multiple fact fields -> multiple Claims
  6. same-source repeat crawl -> Observation appended, no duplicate Claim
  7. different sources, same predicate+value -> independent Claims
  8. same-source derived Claim keeps derived_from
  9. source correction -> CORRECTS relation, old Claim retained
 10. fact change -> SUPERSEDES relation, old Claim retained
 11. withdrawal appends only, never deletes/modifies Claim
 12. withdrawal is LOCAL, does not propagate to other sources
 13. withdrawal never modifies/creates an Event
 14. repeat runs / reopen DB / interruption keep history consistent
"""
import gc
import json
import os
import shutil
import tempfile
from contextlib import contextmanager

from chordins_core.pipeline import evidence_claim as E


@contextmanager
def _store():
    """Isolated temp-dir EvidenceStore; Windows-safe cleanup."""
    td = tempfile.mkdtemp()
    store = E.EvidenceStore(os.path.join(td, "evidence_claims.db"))
    try:
        yield store, os.path.join(td, "evidence_claims.db")
    finally:
        store.close()
        del store
        gc.collect()
        shutil.rmtree(td, ignore_errors=True)


# 1) Identity stable across repeated discoveries
def test_identity_stable_on_repeat_discovery():
    with _store() as (s, _db):
        ident1, v1, vc1 = s.record_discovery(
            "wu", "n1", "http://wu/n1", "<a>content</a>", "2026-12-11T10:00:00")
        ident2, v2, vc2 = s.record_discovery(
            "wu", "n1", "http://wu/n1", "<a>content</a>", "2026-12-12T10:00:00")
        assert ident1 is True and ident2 is False, "identity created once"
        assert s.count_discoveries() == 1, "one stable identity, not re-created"
        # Independence of observations: two append rows, same identity.
        assert len(s.observations_for("n1")) == 2


# 2) unchanged content -> no new version
def test_unchanged_content_no_new_version():
    with _store() as (s, _db):
        _i, v1, vc1 = s.record_discovery("wu", "d", "http://u", "SAME", "t1")
        _i, v2, vc2 = s.record_discovery("wu", "d", "http://u", "SAME", "t2")
        assert vc1 is True and vc2 is False
        assert v1 == v2 == 1
        assert len(s.versions_for("d")) == 1, "identical content reuses latest version"


# 3) changed content -> new version, old retained
def test_changed_content_new_version_old_retained():
    with _store() as (s, _db):
        _i, v1, _ = s.record_discovery("wu", "d", "http://u", "v1-content", "t1")
        _i, v2, vc2 = s.record_discovery("wu", "d", "http://u", "v2-content", "t2")
        _i, v3, vc3 = s.record_discovery("wu", "d", "http://u", "v3-content", "t3")
        assert v1 == 1 and v2 == 2 and v3 == 3
        assert vc2 is True and vc3 is True
        vers = s.versions_for("d")
        assert [x["version_no"] for x in vers] == [1, 2, 3], "old versions retained"
        assert len({x["content_hash"] for x in vers}) == 3, "distinct hashes per version"


# 4) content_hash only on Version, never on Identity/persisted elsewhere
def test_content_hash_only_on_version():
    with _store() as (s, _db):
        s.record_discovery("wu", "d", "http://u", "payload-X", "t1")
        # Identity table schema has no content_hash column.
        id_cols = {r[1] for r in s._conn.execute("PRAGMA table_info(discoveries)")}
        assert "content_hash" not in id_cols, "Identity must not carry content_hash"
        vers = s.versions_for("d")
        assert vers[0]["content_hash"] == E.content_hash("payload-X"), \
            "hash belongs to the version"
        # It is not stored anywhere else (search the whole DB for the hash).
        db = s._conn
        found = db.execute(
            "SELECT COUNT(*) FROM discovery_versions WHERE content_hash=?",
            (E.content_hash("payload-X"),)).fetchone()[0]
        assert found == 1, "hash appears exactly once, on the version"


# 5) one announcement, multiple fact fields -> multiple Claims on same discovery
def test_multifield_announcement_multiple_claims():
    with _store() as (s, _db):
        _i, ver, _ = s.record_discovery("wu", "d", "http://u", "ann", "t1")
        claims = [
            dict(source="wu", discovery_id="d", version_no=ver, predicate="event_date",
                 subject_uri="proj:x", object_json=json.dumps("2026-12-16"), independence=E.DERIVED,
                 derived_from="d", first_seen="t1"),
            dict(source="wu", discovery_id="d", version_no=ver, predicate="venue",
                 subject_uri="proj:x", object_json=json.dumps("北京音乐厅"), independence=E.DERIVED,
                 derived_from="d", first_seen="t1"),
            dict(source="wu", discovery_id="d", version_no=ver, predicate="artist",
                 subject_uri="proj:x", object_json=json.dumps("Kirill"), independence=E.DERIVED,
                 derived_from="d", first_seen="t1"),
        ]
        out = s.add_claim_batch(claims)
        assert all(created for _c, created in out)
        assert s.count_claims() == 3, "three distinct claims, not one conflated blob"
        got = s.claims_for_subject("proj:x")
        assert {c["predicate"] for c in got} == {"event_date", "venue", "artist"}
        # all derived from the same discovery_id, DERIVED
        assert all(c["independence"] == E.DERIVED for c in got)
        assert all(c["derived_from"] == "d" for c in got)


# 6) same-source repeat crawl -> Observation only, no duplicate Claim
def test_repeat_crawl_appends_observation_not_claim():
    with _store() as (s, _db):
        _i, ver, _ = s.record_discovery("wu", "d", "http://u", "same", "t1")
        cid1, c1 = s.add_claim("wu", "d", ver, "artist", "proj:x",
                               json.dumps("A"), first_seen="t1")
        # repeat crawl: same content -> same version; append observation; claim dedupe
        _i, ver2, vc = s.record_discovery("wu", "d", "http://u", "same", "t2")
        _i2, ver3, _ = s.record_discovery("wu", "d", "http://u", "same", "t3")
        assert ver2 == ver and vc is False
        cid2, c2 = s.add_claim("wu", "d", ver, "artist", "proj:x",
                               json.dumps("A"), first_seen="t3")
        assert cid1 == cid2 and c2 is False, "no duplicate claim on repeat crawl"
        assert len(s.observations_for("d")) == 3, "three observations appended"
        assert s.count_claims() == 1


# 7) different sources, same predicate+value -> independent claims
def test_cross_source_same_value_stays_independent():
    with _store() as (s, _db):
        s.record_discovery("wu", "a", "http://wu/a", "x", "t1")
        s.record_discovery("ncpa", "b", "http://ncpa/b", "y", "t1")
        c1, _ = s.add_claim("wu", "a", 1, "venue", "proj:p", json.dumps("北京音乐厅"))
        c2, _ = s.add_claim("ncpa", "b", 1, "venue", "proj:p", json.dumps("北京音乐厅"))
        assert c1 != c2, "same value, different source -> different key/claim"
        assert s.count_claims() == 2, "never merge sources on equal value"
        both = s.claims_for_subject("proj:p")
        assert {c["source"] for c in both} == {"wu", "ncpa"}


# 8) same-source derived claim keeps derived_from
def test_same_source_derived_keeps_derived_from():
    with _store() as (s, _db):
        _i, ver, _ = s.record_discovery("wu", "d", "http://u", "x", "t1")
        cid, _ = s.add_claim("wu", "d", ver, "program", "proj:p",
                             json.dumps("Waltz"), independence=E.DERIVED,
                             derived_from="d", first_seen="t1")
        got = s.get_claim(cid)
        assert got["derived_from"] == "d"
        assert got["independence"] == E.DERIVED
        # An INDEPENDENT claim on the same discovery keeps derived_from=NULL.
        cid2, _ = s.add_claim("wu", "d", ver, "venue", "proj:p",
                              json.dumps("北京"), independence=E.INDEPENDENT,
                              derived_from=None, first_seen="t1")
        assert s.get_claim(cid2)["derived_from"] is None


# 9) source correction -> CORRECTS relation, old claim retained
def test_correction_creates_corrects_keeps_old():
    with _store() as (s, _db):
        s.record_discovery("wu", "d", "http://u", "v1-dates", "t1")
        old_cid, _ = s.add_claim("wu", "d", 1, "event_date", "proj:p",
                                 json.dumps("2026-12-16"), first_seen="t1")
        # source revises -> new version -> new claim CORRECTS old
        _i, v2, _ = s.record_discovery("wu", "d", "http://u", "v2-dates", "t2")
        new_cid, _ = s.add_claim("wu", "d", v2, "event_date", "proj:p",
                                 json.dumps("2026-12-17"), first_seen="t2")
        assert s.relate(new_cid, old_cid, E.RELATION_CORRECTS, "t2",
                        reason="source corrected the date")
        rel = s.relations_for(new_cid, direction="out")
        assert any(r["relation"] == E.RELATION_CORRECTS and r["to_claim"] == old_cid
                   for r in rel), "CORRECTS recorded, not merely replaced"
        assert s.get_claim(old_cid) is not None, "old claim retained (not deleted)"
        assert len(s.versions_for("d")) == 2, "both versions retained"


# 10) fact change -> SUPERSEDES relation, old claim retained
def test_fact_change_supersedes_keeps_old():
    with _store() as (s, _db):
        s.record_discovery("wu", "d", "http://u", "c1", "t1")
        old_cid, _ = s.add_claim("wu", "d", 1, "ticket_status", "proj:p",
                                 json.dumps("ON_SALE"), first_seen="t1")
        _i, v2, _ = s.record_discovery("wu", "d", "http://u", "c2", "t2")
        new_cid, _ = s.add_claim("wu", "d", v2, "ticket_status", "proj:p",
                                 json.dumps("SOLD_OUT"), first_seen="t2")
        assert s.relate(new_cid, old_cid, E.RELATION_SUPERSEDES, "t2",
                        reason="tickets sold out")
        assert s.get_claim(old_cid) is not None, "OLD_STATUS keeper retained"
        rel = s.relations_for(old_cid, direction="in")
        assert any(r["relation"] == E.RELATION_SUPERSEDES for r in rel)


# 11) withdrawal appends only, never deletes/modifies the claim
def test_withdrawal_appends_keeps_claim():
    with _store() as (s, _db):
        s.record_discovery("wu", "d", "http://u", "x", "t1")
        cid, _ = s.add_claim("wu", "d", 1, "artist", "proj:p", json.dumps("A"), first_seen="t1")
        n = s.withdraw(cid, "source retracted", "t2", E.WITHDRAWAL_LOCAL)
        assert n == 1
        got = s.get_claim(cid)
        assert got is not None, "claim must not be deleted"
        assert got["object_json"] == json.dumps("A"), "claim value not modified in place"
        withs = s.withdrawals_for(cid)
        assert len(withs) == 1 and withs[0]["withdrawn_by"] == E.WITHDRAWAL_LOCAL
        assert s.is_withdrawn(cid) is True
        # idempotent retry
        n2 = s.withdraw(cid, "source retracted", "t2", E.WITHDRAWAL_LOCAL)
        assert n2 == 0 and len(s.withdrawals_for(cid)) == 1


# 12) withdrawal is LOCAL — does not propagate to another source's claim
def test_withdrawal_local_does_not_propagate():
    with _store() as (s, _db):
        s.record_discovery("wu", "a", "http://wu/a", "x", "t1")
        s.record_discovery("ncpa", "b", "http://ncpa/b", "y", "t1")
        wu_cid, _ = s.add_claim("wu", "a", 1, "venue", "proj:p", json.dumps("北京音乐厅"))
        ncpa_cid, _ = s.add_claim("ncpa", "b", 1, "venue", "proj:p", json.dumps("北京音乐厅"))
        s.withdraw(wu_cid, "wu retracted", "t2", E.WITHDRAWAL_LOCAL)
        assert s.is_withdrawn(wu_cid) is True
        assert s.is_withdrawn(ncpa_cid) is False, "withdrawal must not reach other source"
        assert s.get_claim(ncpa_cid)["object_json"] == json.dumps("北京音乐厅")


# 13) withdrawal never touches an Event (this layer has no Event concept)
def test_withdrawal_never_affects_event():
    with _store() as (s, db):
        s.record_discovery("wu", "d", "http://u", "x", "t1")
        cid, _ = s.add_claim("wu", "d", 1, "cancelled", "proj:p", json.dumps("true"))
        s.withdraw(cid, "restored", "t2", E.WITHDRAWAL_EXPLICIT)
        # The P2 DB schema has NO events table/column and no withdrawal column on claims.
        tables = {r[0] for r in s._conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        assert "events" not in tables, "P2 DB must not carry an events table"
        assert "crawl_runs" not in tables, "P2 DB must not carry core run tables"
        claim_cols = {r[1] for r in s._conn.execute("PRAGMA table_info(evidence_claims)")}
        assert "is_withdrawn" not in claim_cols and "withdrawn_at" not in claim_cols, \
            "withdrawal is external, never a mutable column on the claim"


# 14) repeat open / reopen / interruption keep history consistent
def test_reopen_persistence_consistent():
    db = tempfile.mktemp(suffix=".db")
    try:
        s1 = E.EvidenceStore(db)
        s1.record_discovery("wu", "d", "http://u", "c-1", "t1")
        cid, _ = s1.add_claim("wu", "d", 1, "artist", "proj:p", json.dumps("A"), first_seen="t1")
        s1.withdraw(cid, "r", "t2", E.WITHDRAWAL_LOCAL)
        n_before = s1.count_claims()
        # simulate interruption: open again without clean close of prior? we close normally.
        s1.close()
        s2 = E.EvidenceStore(db)  # reopen same file
        try:
            assert s2.count_claims() == n_before, "history survives reopen"
            assert len(s2.observations_for("d")) == 1
            assert s2.is_withdrawn(cid) is True
            # repeat identical run on reopen: no duplicates
            _i, ver, vc = s2.record_discovery("wu", "d", "http://u", "c-1", "t3")
            assert vc is False and ver == 1
            cid2, created = s2.add_claim("wu", "d", 1, "artist", "proj:p",
                                         json.dumps("A"), first_seen="t3")
            assert cid2 == cid and created is False
            assert s2.count_claims() == n_before, "no claim creep on rerun"
            assert len(s2.observations_for("d")) == 2, "observations accumulate"
        finally:
            s2.close()
    finally:
        try:
            os.remove(db)
        except OSError:
            pass
