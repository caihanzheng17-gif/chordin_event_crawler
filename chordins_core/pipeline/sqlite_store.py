"""Runtime Data Layer — V1 Phase 1: SQLite storage + audit_log NDJSON full rebuild.

This module is a NEW, self-contained add-on to the V1 frozen pipeline. It:

  * rebuilds a query projection (SQLite) from the authoritative audit_log NDJSON
    on disk (Phase 1 scope: SQLite storage layer + full rebuild only);
  * reuses the frozen ``audit_log.replay()`` as the ONLY NDJSON parser — it never
    re-implements parsing, never infers ``run_id`` from a filename, and never
    modifies ``audit_log`` / ``replay()``;
  * writes to a same-volume temp file and atomically ``os.replace``-swaps it over
    the target DB (crash-safe: the target is only ever the previous complete DB
    or the new complete DB; a broken temp is simply deleted).

The NDJSON remains the single authoritative audit evidence; the SQLite file is a
recomputable query projection (D-2).

Phase 1 deliberately does NOT include: a query API, a runtime crawler/
orchestrator, a scheduler, cross-source merging, lifecycle adjudication, or any
source adapter wiring.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from chordins_core.models.event import Event
from chordins_core.pipeline import audit_log
from chordins_core.pipeline import recommend


# ---- Serialization: MUST match audit_log._snapshot_hash exactly (N2 / §3.6) ----
def _serialize(obj: Any) -> str:
    """Serialize an object with the SAME params as ``audit_log._snapshot_hash``.

    ``audit_log._snapshot_hash`` (audit_log.py:101-104) hashes
    ``json.dumps(event_json, ensure_ascii=False, separators=(",", ":"),
    sort_keys=True).encode("utf-8")``. Storing the event_json with these exact
    params is what lets us recompute the snapshot hash from the stored cell.
    """
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


# ---- Exact Phase 1 DDL (design §2.2 final: N1 single-PK, C1 run_id NOT NULL) ----
_DDL = """
CREATE TABLE IF NOT EXISTS crawl_runs (
    run_id          TEXT PRIMARY KEY NOT NULL,
    source          TEXT,
    ndjson_path     TEXT NOT NULL,
    run_started_at  TEXT,
    run_finished_at TEXT,
    outcome         TEXT,
    events_emitted  INTEGER,
    page_errors     INTEGER,
    audit_status    TEXT NOT NULL,
    query_eligible  INTEGER NOT NULL,
    header_json     TEXT,
    meta_json       TEXT,
    corrupted_lines INTEGER,
    rebuilt_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS observations (
    obs_id        TEXT PRIMARY KEY,
    run_id        TEXT NOT NULL REFERENCES crawl_runs(run_id),
    seq           INTEGER NOT NULL,
    observed_at   TEXT,
    source        TEXT,
    source_url    TEXT,
    source_key    TEXT,
    event_json    TEXT NOT NULL,
    snapshot_hash TEXT NOT NULL,
    event_id      TEXT,
    event_name    TEXT,
    city          TEXT,
    venue         TEXT,
    event_date    TEXT,
    start_time    TEXT,
    music_scope   TEXT,
    data_status   TEXT,
    event_status  TEXT,
    ticket_status TEXT,
    is_recommendable INTEGER NOT NULL,
    UNIQUE (run_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_obs_event_id   ON observations(event_id);
CREATE INDEX IF NOT EXISTS idx_obs_city_date  ON observations(city, event_date);
CREATE INDEX IF NOT EXISTS idx_obs_scope      ON observations(music_scope, data_status);

CREATE TABLE IF NOT EXISTS events (
    event_id      TEXT PRIMARY KEY,
    latest_obs_id TEXT NOT NULL REFERENCES observations(obs_id),
    event_json    TEXT NOT NULL,
    event_name    TEXT, city TEXT, venue TEXT,
    event_date    TEXT, start_time TEXT,
    music_scope   TEXT, data_status TEXT,
    event_status  TEXT, ticket_status TEXT,
    is_recommendable INTEGER NOT NULL,
    last_updated  TEXT
);
CREATE INDEX IF NOT EXISTS idx_ev_recommend ON events(city, event_date, is_recommendable);
"""


class RebuildWarning:
    """A diagnostic note for a file that was intentionally skipped / downgraded.

    These are audit/status-by-reference records only; they never alter the
    authoritative NDJSON and never block the overall rebuild (E-1 principles
    9-10)."""
    __slots__ = ("ndjson_path", "reason")

    def __init__(self, ndjson_path: str, reason: str) -> None:
        self.ndjson_path = ndjson_path
        self.reason = reason

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"RebuildWarning({self.ndjson_path!r}: {self.reason})"


class RebuildResult:
    """Summary of one rebuild run (diagnostics, not a persistence guarantee)."""

    def __init__(self) -> None:
        self.runs_rebuilt = 0
        self.observations = 0
        self.events_projected = 0
        self.files_skipped = 0
        self.warnings: list[RebuildWarning] = []


def _obs_query_columns(event_json: dict[str, Any]) -> dict[str, Any]:
    """Project the observation query columns from the frozen event_json (D-3)."""
    return {
        "event_id": event_json.get("event_id"),
        "event_name": event_json.get("event_name"),
        "city": event_json.get("city"),
        "venue": event_json.get("venue"),
        "event_date": event_json.get("event_date"),
        "start_time": event_json.get("start_time"),
        "music_scope": event_json.get("music_scope"),
        "data_status": event_json.get("data_status"),
        "event_status": event_json.get("event_status"),
        "ticket_status": event_json.get("ticket_status"),
    }


def _derive_recommendable(event_json: dict[str, Any]) -> int:
    """Derived column (D-3): reuse recommend.is_recommendable on the frozen Event."""
    return 1 if recommend.is_recommendable(Event(**event_json)) else 0


def _insert_crawl_run(cur: sqlite3.Cursor, r: dict[str, Any], fname: str,
                      rebuilt_at: str) -> int:
    """Insert one crawl_runs row; returns the run's query_eligible flag."""
    header = r["header"]
    meta = r["meta"]
    run_source = ((header or {}).get("source") or (meta or {}).get("source"))
    # audit eligibility is NOT derivable from replay().status alone: replay()
    # keys status off meta presence (audit_log.py:259), so a no-header+meta run
    # still returns status="complete". The design (R-2, §3.3）classifies a
    # missing header (乙类, parseable run_id) as `missing_header` and excludes
    # it from the events projection. The parsed `header` (dict vs None) is the
    # discriminator replay() already exposes — no re-parsing, no replay() change.
    if header is None and r["run_id"] is not None:
        # 乙类: no header but a parseable run_id (meta carries it) →
        # missing_header, observations still retained, never query-eligible.
        audit_status = "missing_header"
        query_eligible = 0
    else:
        audit_status = r["status"]
        query_eligible = 1 if (audit_status == "complete" and r["corrupted_lines"] == 0) else 0
    cur.execute(
        """
        INSERT INTO crawl_runs (
            run_id, source, ndjson_path, run_started_at, run_finished_at,
            outcome, events_emitted, page_errors, audit_status, query_eligible,
            header_json, meta_json, corrupted_lines, rebuilt_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            r["run_id"],
            run_source,
            fname,
            header.get("run_started_at") if header else None,
            meta.get("run_finished_at") if meta else None,
            meta.get("outcome") if meta else None,
            meta.get("events_emitted") if meta else None,
            meta.get("page_errors") if meta else None,
            audit_status,
            query_eligible,
            _serialize(header) if header else None,
            _serialize(meta) if meta else None,
            r["corrupted_lines"],
            rebuilt_at,
        ),
    )
    return query_eligible


def _insert_observation(cur: sqlite3.Cursor, row: dict[str, Any],
                        event_json: dict[str, Any]) -> None:
    stored = _serialize(event_json)
    cols = _obs_query_columns(event_json)
    cur.execute(
        """
        INSERT INTO observations (
            obs_id, run_id, seq, observed_at, source, source_url, source_key,
            event_json, snapshot_hash, event_id, event_name, city, venue,
            event_date, start_time, music_scope, data_status, event_status,
            ticket_status, is_recommendable
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            row["obs_id"],
            row["run_id"],
            row["seq"],
            row.get("observed_at"),
            row.get("source"),
            row.get("source_url"),
            row.get("source_key"),  # None when the optional field is absent
            stored,
            row["snapshot_hash"],
            cols["event_id"],
            cols["event_name"],
            cols["city"],
            cols["venue"],
            cols["event_date"],
            cols["start_time"],
            cols["music_scope"],
            cols["data_status"],
            cols["event_status"],
            cols["ticket_status"],
            _derive_recommendable(event_json),
        ),
    )


def _project_events(cur: sqlite3.Cursor) -> int:
    """Project the events table: eligible runs + non-NULL event_id, latest by
    the (observed_at, run_id, seq) tri-order (R-3, N3). Deterministic.

    Returns the number of events projected."""
    cur.execute(
        """
        SELECT o.obs_id, o.event_id, o.event_json, o.event_name, o.city, o.venue,
               o.event_date, o.start_time, o.music_scope, o.data_status,
               o.event_status, o.ticket_status, o.is_recommendable, o.observed_at
          FROM observations o
          JOIN crawl_runs c ON o.run_id = c.run_id
         WHERE c.query_eligible = 1
           AND o.event_id IS NOT NULL
         ORDER BY o.event_id, o.observed_at, o.run_id, o.seq
        """
    )
    # Rows are ordered ascending by (event_id, observed_at, run_id, seq); the row
    # we keep per event_id is the LAST one seen (the tri-order maximum).
    latest: dict[str, tuple] = {}
    for row in cur.fetchall():
        latest[row[1]] = row

    count = 0
    for row in latest.values():
        (obs_id, event_id, event_json, event_name, city, venue, event_date,
         start_time, music_scope, data_status, event_status, ticket_status,
         is_recommendable, observed_at) = row
        cur.execute(
            """
            INSERT OR REPLACE INTO events (
                event_id, latest_obs_id, event_json, event_name, city, venue,
                event_date, start_time, music_scope, data_status, event_status,
                ticket_status, is_recommendable, last_updated
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                event_id,
                obs_id,
                event_json,
                event_name,
                city,
                venue,
                event_date,
                start_time,
                music_scope,
                data_status,
                event_status,
                ticket_status,
                is_recommendable,
                observed_at,  # last_updated = latest observation's observed_at
            ),
        )
        count += 1
    return count


def rebuild(audit_dir, out_db_path) -> RebuildResult:
    """Full rebuild: NDJSON audit dir -> SQLite query projection.

    Crash-safe: writes to ``out_db_path + ".tmp"`` on the same volume, then
    atomically ``os.replace`` over the target. A stale leftover temp from a
    killed prior run is cleaned first. Never touches the authoritative NDJSON.
    """
    audit_dir = Path(audit_dir)
    out_path = Path(out_db_path)
    tmp_path = Path(str(out_path) + ".tmp")

    result = RebuildResult()
    rebuilt_at = _now()

    # 0. Clean any stale temp from a previously killed run (R-4 / §4.4).
    if tmp_path.exists():
        tmp_path.unlink()

    conn = None
    # Phase 1 (build the temp + commit + close): any failure here deletes the
    # temp and leaves the target untouched (T15 / §4.4).
    try:
        conn = sqlite3.connect(str(tmp_path))
        conn.execute("PRAGMA foreign_keys = ON")
        cur = conn.cursor()
        conn.executescript(_DDL)
        # Full rebuild: clear any pre-existing content already in the temp.
        cur.execute("DELETE FROM events")
        cur.execute("DELETE FROM observations")
        cur.execute("DELETE FROM crawl_runs")

        # 1. Enumerate only *.ndjson; deterministic filename order.
        files = sorted(f for f in audit_dir.glob("*.ndjson") if f.is_file())

        # 2. Per-file replay + persist.
        for f in files:
            r = audit_log.replay(f)
            if r["run_id"] is None:
                # E-1: header & meta both absent -> run_id=None. replay() already
                # counted all real event rows as corrupted (event_rows=[]). Skip
                # persistence of the whole file: no crawl_runs / observations /
                # events rows, no fabricated or filename-inferred run_id.
                result.warnings.append(RebuildWarning(
                    f.name,
                    "run_id=None (missing_header without meta): skipped; "
                    "event rows already counted corrupted by replay(); not persisted",
                ))
                result.files_skipped += 1
                continue
            _insert_crawl_run(cur, r, f.name, rebuilt_at)
            for row, event_json in zip(r["event_rows"], r["events"]):
                _insert_observation(cur, row, event_json)
                result.observations += 1
            result.runs_rebuilt += 1

        # 3. Events projection.
        result.events_projected = _project_events(cur)

        conn.commit()
        # Close BEFORE os.replace so the Windows file handle is released (§4.4).
        conn.close()
        conn = None
    except Exception:
        # Temp-build failure (bad write, disk full, etc.): delete the temp,
        # leave the target untouched, re-raise (T15 / §4.4).
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
            conn = None
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass
        raise

    # Phase 2: atomic same-volume swap. On failure (os.replace permission/usage/
    # AV), the target is kept intact and the temp is RETAINED (it is a valid new
    # DB the operator can inspect/recover), per D7 / T16.
    os.replace(str(tmp_path), str(out_path))
    return result
