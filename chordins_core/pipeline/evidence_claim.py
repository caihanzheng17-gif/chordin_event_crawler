"""P2 — Evidence Claim persistence (independent, append-only, immutable).

This is the read-only side-channel Claim layer from
``ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`` (v3), P2. It records what a
source *claims* about a subject, with Discovery Identity / Version / Observation
strictly separated, on its OWN ``evidence_claims.db``. It does NOT join the Event
mainline, ``sqlite_store``, M4, or any Frozen Core file, and it never produces a
"confirmed fact" or touches an Event.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Independence
# ---------------------------------------------------------------------------
INDEPENDENT = "INDEPENDENT"          # an independent statement by this source
DERIVED = "DERIVED"                  # derived within the SAME discovery (multi-field)
UNKNOWN = "UNKNOWN"                  # independence not determinable


# Claim relation kinds (v3 2.5)
RELATION_CORRECTS = "CORRECTS"       # new claim explicitly corrects an old claim's error
RELATION_SUPERSEDES = "SUPERSEDES"   # new claim semantically supersedes an old claim (fact drift)


# Withdrawal scope (v3 2.6 / task)
WITHDRAWAL_LOCAL = "LOCAL"           # withdraws only this source's claim; never propagates
WITHDRAWAL_EXPLICIT = "EXPLICIT"     # an explicit correction/retraction on this claim


_SCHEMA = """
CREATE TABLE IF NOT EXISTS discoveries (
    discovery_id  TEXT PRIMARY KEY,
    source        TEXT NOT NULL,
    canonical_url TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS discovery_versions (
    discovery_id TEXT NOT NULL,
    version_no   INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    captured_at  TEXT NOT NULL,
    PRIMARY KEY (discovery_id, version_no)
);

CREATE TABLE IF NOT EXISTS observations (
    obs_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    discovery_id  TEXT NOT NULL,
    version_no    INTEGER,
    observed_at   TEXT NOT NULL,
    source        TEXT NOT NULL,
    note          TEXT
);

CREATE TABLE IF NOT EXISTS evidence_claims (
    claim_id      TEXT PRIMARY KEY,
    source        TEXT NOT NULL,
    discovery_id  TEXT NOT NULL,
    version_no    INTEGER NOT NULL,
    predicate     TEXT NOT NULL,
    subject_uri   TEXT NOT NULL,
    object_json   TEXT NOT NULL,
    independence  TEXT NOT NULL,
    derived_from  TEXT,
    first_seen    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claim_withdrawals (
    withdrawal_id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id      TEXT NOT NULL,
    reason        TEXT NOT NULL,
    withdrawn_at  TEXT NOT NULL,
    withdrawn_by  TEXT NOT NULL,
    UNIQUE (claim_id, reason, withdrawn_at, withdrawn_by)
);

CREATE TABLE IF NOT EXISTS claim_relations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    from_claim TEXT NOT NULL,
    to_claim   TEXT NOT NULL,
    relation   TEXT NOT NULL,
    reason     TEXT,
    created_at TEXT NOT NULL,
    UNIQUE (from_claim, to_claim, relation)
);

CREATE INDEX IF NOT EXISTS idx_obs_discovery   ON observations(discovery_id);
CREATE INDEX IF NOT EXISTS idx_claims_subject  ON evidence_claims(subject_uri);
CREATE INDEX IF NOT EXISTS idx_withdraw_claim  ON claim_withdrawals(claim_id);
CREATE INDEX IF NOT EXISTS idx_relations_from  ON claim_relations(from_claim);
"""


def content_hash(content: str) -> str:
    """Deterministic fingerprint of a discovery's content (Version-only)."""
    return hashlib.sha1((content or "").encode("utf-8")).hexdigest()


def claim_id(source: str, discovery_id: str, version_no: int,
             predicate: str, subject_uri: str) -> str:
    """Deterministic, canonical claim identity (v3 2.3 §③).

    Identity uses the STABLE discovery_id and the specific version, NEVER
    ``source_url + observed_at``. Two identical (source, discovery_id, version,
    predicate, subject_uri) are therefore the SAME claim (dedupe).
    """
    canon = "|".join([source, discovery_id, str(version_no), predicate, subject_uri])
    return hashlib.sha1(canon.encode("utf-8")).hexdigest()


class EvidenceStore:
    """Owned SQLite persistence for the P2 Evidence Claim layer.

    Append-only and immutable semantics:
      * Identity (``discoveries``) is upserted by stable ``discovery_id``.
      * ``content_hash`` lives ONLY on ``discovery_versions``.
      * A content change creates a NEW version (max+1); identical content reuses
        the latest version (no new version).
      * Every run appends an ``observation``; a repeat observation NEVER rewrites
        history or creates a duplicate Identity/Claim.
      * Claims are created once (deterministic ``claim_id``), then never modified
        in place; withdrawal / correction / supersession are separate records.
    """

    def __init__(self, path: str):
        self.path = str(path)
        if os.path.dirname(self.path):
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # -- discovery / version / observation -----------------------------------

    def record_discovery(
        self,
        source: str,
        discovery_id: str,
        canonical_url: str,
        content: str,
        observed_at: str,
        note: Optional[str] = None,
    ) -> Tuple[bool, int, bool]:
        """Record one observation of a discovery (identity + version + observation).

        Returns ``(identity_created, version_no, version_created)``.

        * Identity created on first sight (idempotent thereafter).
        * If ``content``'s hash matches the latest version, the same version_no is
          reused (no new version). If it differs, a new version (max+1) is created
          and the old version retained.
        * An observation row is always appended for this run.
        """
        ident_created = self._ensure_discovery(discovery_id, source, canonical_url,
                                               observed_at)
        ch = content_hash(content)
        latest = self._conn.execute(
            "SELECT version_no, content_hash FROM discovery_versions "
            "WHERE discovery_id=? ORDER BY version_no DESC LIMIT 1",
            (discovery_id,)).fetchone()
        if latest is not None and latest[1] == ch:
            version_no = latest[0]
            version_created = False
        else:
            version_no = (latest[0] + 1) if latest is not None else 1
            self._conn.execute(
                "INSERT INTO discovery_versions(discovery_id,version_no,"
                "content_hash,captured_at) VALUES(?,?,?,?)",
                (discovery_id, version_no, ch, observed_at))
            version_created = True
        self._append_observation(discovery_id, version_no, observed_at, source, note)
        self._conn.commit()
        return ident_created, version_no, version_created

    def _ensure_discovery(self, discovery_id, source, canonical_url,
                          created_at) -> bool:
        cur = self._conn.execute(
            "INSERT INTO discoveries(discovery_id,source,canonical_url,created_at) "
            "VALUES(?,?,?,?) ON CONFLICT(discovery_id) DO NOTHING",
            (discovery_id, source, canonical_url, created_at))
        return cur.rowcount > 0

    def _append_observation(self, discovery_id, version_no, observed_at,
                            source, note) -> int:
        cur = self._conn.execute(
            "INSERT INTO observations(discovery_id,version_no,observed_at,"
            "source,note) VALUES(?,?,?,?,?)",
            (discovery_id, version_no, observed_at, source, note))
        return int(cur.lastrowid)

    # -- claims --------------------------------------------------------------

    def add_claim(self, source: str, discovery_id: str, version_no: int,
                  predicate: str, subject_uri: str, object_json: str,
                  independence: str = INDEPENDENT, derived_from: Optional[str] = None,
                  first_seen: Optional[str] = None) -> Tuple[str, bool]:
        """Create an immutable claim (dedupe by deterministic ``claim_id``).

        Returns ``(claim_id, created)``. ``created`` is False when an identical
        claim already exists (repeat observation — no duplicate Claim, the caller
        should append an Observation instead).
        """
        if first_seen is None:
            # Callers should always provide the evidence time; an explicit empty
            # marker is safer than inventing a plausible-looking timestamp.
            first_seen = ""
        cid = claim_id(source, discovery_id, version_no, predicate, subject_uri)
        try:
            self._conn.execute(
                "INSERT INTO evidence_claims(claim_id,source,discovery_id,"
                "version_no,predicate,subject_uri,object_json,independence,"
                "derived_from,first_seen) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (cid, source, discovery_id, version_no, predicate, subject_uri,
                 object_json, independence, derived_from, first_seen))
            self._conn.commit()
            return cid, True
        except sqlite3.IntegrityError:
            self._conn.rollback()
            return cid, False

    def add_claim_batch(self, claims: List[dict]) -> List[Tuple[str, bool]]:
        """Create several claims for one discovery in one transaction (multi-fact
        announcement -> multiple distinct Claims sharing the same discovery).
        ``claims`` items carry the same keys as :meth:`add_claim`."""
        out = []
        for c in claims:
            cid, created = self.add_claim(
                c["source"], c["discovery_id"], c["version_no"],
                c["predicate"], c["subject_uri"], c["object_json"],
                independence=c.get("independence", INDEPENDENT),
                derived_from=c.get("derived_from"),
                first_seen=c.get("first_seen"))
            out.append((cid, created))
        return out

    # -- withdrawal / relation (append-only, local) --------------------------

    def withdraw(self, claim_id_: str, reason: str, withdrawn_at: str,
                 withdrawn_by: str = WITHDRAWAL_LOCAL) -> int:
        """Append a withdrawal record for one claim. Never deletes/modifies the
        claim, never propagates to other sources' claims, never touches an Event.
        Returns the number of rows appended (0 if this exact withdrawal already
        exists — idempotent on retry)."""
        cur = self._conn.execute(
            "INSERT INTO claim_withdrawals(claim_id,reason,withdrawn_at,"
            "withdrawn_by) VALUES(?,?,?,?) "
            "ON CONFLICT DO NOTHING",
            (claim_id_, reason, withdrawn_at, withdrawn_by))
        self._conn.commit()
        return cur.rowcount

    def relate(self, from_claim: str, to_claim: str, relation: str,
               created_at: str, reason: Optional[str] = None) -> bool:
        """Record a CORRECTS / SUPERSEDES relation between two claims. Both the
        old and new claim are retained. Idempotent on the exact triple."""
        cur = self._conn.execute(
            "INSERT INTO claim_relations(from_claim,to_claim,relation,reason,"
            "created_at) VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING",
            (from_claim, to_claim, relation, reason, created_at))
        self._conn.commit()
        return cur.rowcount > 0

    # -- reads ----------------------------------------------------------------

    def get_claim(self, claim_id_: str) -> Optional[dict]:
        row = self._conn.execute(
            "SELECT claim_id,source,discovery_id,version_no,predicate,"
            "subject_uri,object_json,independence,derived_from,first_seen "
            "FROM evidence_claims WHERE claim_id=?", (claim_id_,)).fetchone()
        return self._claim_row(row) if row else None

    def claims_for_subject(self, subject_uri: str) -> List[dict]:
        rows = self._conn.execute(
            "SELECT claim_id,source,discovery_id,version_no,predicate,"
            "subject_uri,object_json,independence,derived_from,first_seen "
            "FROM evidence_claims WHERE subject_uri=? ORDER BY first_seen",
            (subject_uri,)).fetchall()
        return [self._claim_row(r) for r in rows]

    def observations_for(self, discovery_id: str) -> List[dict]:
        rows = self._conn.execute(
            "SELECT obs_id,discovery_id,version_no,observed_at,source,note "
            "FROM observations WHERE discovery_id=? ORDER BY obs_id",
            (discovery_id,)).fetchall()
        return [{
            "obs_id": r[0], "discovery_id": r[1], "version_no": r[2],
            "observed_at": r[3], "source": r[4], "note": r[5],
        } for r in rows]

    def versions_for(self, discovery_id: str) -> List[dict]:
        rows = self._conn.execute(
            "SELECT discovery_id,version_no,content_hash,captured_at "
            "FROM discovery_versions WHERE discovery_id=? ORDER BY version_no",
            (discovery_id,)).fetchall()
        return [{"discovery_id": r[0], "version_no": r[1],
                 "content_hash": r[2], "captured_at": r[3]} for r in rows]

    def withdrawals_for(self, claim_id_: str) -> List[dict]:
        rows = self._conn.execute(
            "SELECT withdrawal_id,claim_id,reason,withdrawn_at,withdrawn_by "
            "FROM claim_withdrawals WHERE claim_id=? ORDER BY withdrawal_id",
            (claim_id_,)).fetchall()
        return [{"withdrawal_id": r[0], "claim_id": r[1], "reason": r[2],
                 "withdrawn_at": r[3], "withdrawn_by": r[4]} for r in rows]

    def is_withdrawn(self, claim_id_: str) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM claim_withdrawals WHERE claim_id=? LIMIT 1",
            (claim_id_,)).fetchone()
        return row is not None

    def relations_for(self, claim_id_: str, direction: str = "both") -> List[dict]:
        if direction == "out":
            rows = self._conn.execute(
                "SELECT from_claim,to_claim,relation,reason,created_at "
                "FROM claim_relations WHERE from_claim=? ORDER BY id",
                (claim_id_,)).fetchall()
        elif direction == "in":
            rows = self._conn.execute(
                "SELECT from_claim,to_claim,relation,reason,created_at "
                "FROM claim_relations WHERE to_claim=? ORDER BY id",
                (claim_id_,)).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT from_claim,to_claim,relation,reason,created_at "
                "FROM claim_relations WHERE from_claim=? OR to_claim=? "
                "ORDER BY id", (claim_id_, claim_id_)).fetchall()
        return [{"from_claim": r[0], "to_claim": r[1], "relation": r[2],
                 "reason": r[3], "created_at": r[4]} for r in rows]

    def count_discoveries(self) -> int:
        return int(self._conn.execute("SELECT COUNT(*) FROM discoveries").fetchone()[0])

    def count_claims(self) -> int:
        return int(self._conn.execute("SELECT COUNT(*) FROM evidence_claims").fetchone()[0])

    def _claim_row(self, r: tuple) -> dict:
        return {
            "claim_id": r[0], "source": r[1], "discovery_id": r[2],
            "version_no": r[3], "predicate": r[4], "subject_uri": r[5],
            "object_json": r[6], "independence": r[7],
            "derived_from": r[8], "first_seen": r[9],
        }
