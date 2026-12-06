"""Source-information lifecycle probe + incremental-update tracking (Task C).

A long-running, source-agnostic tracker that repeatedly probes a source's
published information and records how its records mature over time — from an
early lead (a season/project/artist/programme hint with incomplete identity) to
a concrete session (city+date+time+venue all present) and finally to successive
field enrichment (programme / performers / price / ticket).

It is a BOUNDARY-CONSCIOUS capability:

  * It REUSES the frozen pieces read-only — ``event_diff.diff_events`` for
    field-level change detection and ``event_lifecycle.derive_lifecycle`` for
    the derived lifecycle view. It NEVER writes to, or depends on, any Frozen
    Core file (models/event.py, pipeline/dedup.py, identity.py, event_diff.py,
    event_lifecycle.py, quality_flags.py, validate.py).
  * It does NOT create a parallel crawler — each probe is just a thin call into
    an existing source adapter (sources.gzdjy / sources.cpo), reusing the same
    discovery + build functions the runtimes use.
  * It NEVER publishes a deliveryhebdomadal, never touches current_run.json,
    never merges cross-source events, never lowers recommendation bar.

Maturity gate (never guessed): a snapshot is a CONCRETE SESSION only when
city + event_date + venue + start_time are all present and start_time is not a
TBA placeholder. Anything else is an EARLY LEAD — tracked, never promoted to the
recommendation path by this module (promotion is a downstream decision).

Outcome classification (probe):
  * RECORDS_PRESENT  — probe ran cleanly and returned >=1 snapshot.
  * EMPTY            — probe ran cleanly and the surface returned 0 records
                       (e.g. GZDJY live catalogue genuinely empty). NOT evidence
                       the source has no long-term value.
  * NETWORK_ERROR    — transport / HTTP failure (retryable, not a verdict).
  * STRUCTURE_CHANGE — the surface responded but no longer parsed into the
                       expected shape (needs adapter inspection).
  * INTERNAL_ERROR   — an unexpected bug in the probe/build path.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field as dc_field
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from chordins_core.pipeline import event_diff
from chordins_core.pipeline import event_lifecycle

# ---------------------------------------------------------------------------
# Probe outcome classification
# ---------------------------------------------------------------------------

class ProbeOutcome:
    RECORDS_PRESENT = "RECORDS_PRESENT"
    EMPTY = "EMPTY"
    NETWORK_ERROR = "NETWORK_ERROR"
    STRUCTURE_CHANGE = "STRUCTURE_CHANGE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


OUTCOMES = (ProbeOutcome.RECORDS_PRESENT, ProbeOutcome.EMPTY,
            ProbeOutcome.NETWORK_ERROR, ProbeOutcome.STRUCTURE_CHANGE,
            ProbeOutcome.INTERNAL_ERROR)

# event_diff kinds we surface in the change log (normally EXACT), plus our own
# tracked-entity kind and maturity-transition marker.
CHANGE_CREATED = "CREATED"
CHANGE_UNCHANGED = "UNCHANGED"
CHANGE_UPDATED = "UPDATED"
CHANGE_MISSING = "MISSING"
CHANGE_MATURED = "MATURED_TO_CONCRETE"

ENTITY_LEAD = "early_lead"
ENTITY_EVENT = "event"

_TBA = ("待公布", "待定", "TBA", "tba", "", None)


def _is_blank(value: Any) -> bool:
    return value is None or str(value).strip() == ""


def _time_is_concrete(start_time: Any) -> bool:
    """A concrete start_time is a non-blank HH:MM-like value, never a TBA mark."""
    if _is_blank(start_time):
        return False
    return str(start_time).strip() not in _TBA


def is_concrete_session(fields: Dict[str, Any]) -> bool:
    """TRUE only when city + event_date + venue + concrete start_time all exist.

    Missing time (CPO season cards) => early lead, NOT concrete. This is the
    single gate that keeps incomplete identity out of the recommendation path.
    """
    return (
        not _is_blank(fields.get("city"))
        and not _is_blank(fields.get("event_date"))
        and not _is_blank(fields.get("venue"))
        and _time_is_concrete(fields.get("start_time"))
    )


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class EntitySnapshot:
    """A normalized view of one tracked entity at one probe.

    ``key`` is the caller-provided stable identity key (source + event_id).
    ``fields`` is an Event-like dict so ``event_diff.diff_events`` can be
    reused unchanged for field-level change detection.
    ``concrete`` is derived via :func:`is_concrete_session`.
    """
    key: str
    source: str
    kind: str                       # ENTITY_LEAD | ENTITY_EVENT
    fields: Dict[str, Any]
    observed_at: str = ""


@dataclass
class ProbeResult:
    outcome: str
    source: str
    snapshots: List[EntitySnapshot] = dc_field(default_factory=list)
    detail: str = ""
    page_errors: int = 0


@dataclass
class ChangeRecord:
    entity_key: str
    source: str
    kind: str                       # CHANGE_* above (event_diff kind, or MATURED)
    field_changes: Dict[str, bool] = dc_field(default_factory=dict)
    before: Dict[str, Any] = dc_field(default_factory=dict)
    after: Dict[str, Any] = dc_field(default_factory=dict)
    observed_at: str = ""
    note: str = ""


@dataclass
class Trigger:
    """A follow-up action suggested by a probe, never auto-executed."""
    entity_key: str
    source: str
    kind: str                       # e.g. "new_concrete_session" / "enrichment" ...
    observed_at: str = ""
    note: str = ""


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS probe_runs (
    probe_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    source     TEXT NOT NULL,
    outcome    TEXT NOT NULL,
    probed_at  TEXT NOT NULL,
    records    INTEGER NOT NULL DEFAULT 0,
    detail     TEXT
);
CREATE TABLE IF NOT EXISTS entities (
    key         TEXT PRIMARY KEY,
    source      TEXT NOT NULL,
    kind        TEXT NOT NULL,
    concrete    INTEGER NOT NULL DEFAULT 0,
    first_seen  TEXT NOT NULL,
    last_seen   TEXT NOT NULL,
    current     TEXT NOT NULL          -- JSON fields dict (latest snapshot)
);
CREATE TABLE IF NOT EXISTS changes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    probe_id    INTEGER NOT NULL,
    entity_key  TEXT NOT NULL,
    source      TEXT NOT NULL,
    kind        TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    field_changes TEXT,                -- JSON {field: bool}
    before      TEXT,
    after       TEXT,
    note        TEXT
);
CREATE INDEX IF NOT EXISTS idx_changes_entity ON changes(entity_key);
CREATE INDEX IF NOT EXISTS idx_changes_probe ON changes(probe_id);
"""


class TrackerStore:
    """SQLite persistence for probe runs, tracked entities and change log."""

    def __init__(self, path: str):
        self.path = str(path)
        self._conn = sqlite3.connect(self.path)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # -- probe runs --------------------------------------------------------
    def new_probe(self, source: str, outcome: str, probed_at: str,
                  records: int, detail: str = "") -> int:
        cur = self._conn.execute(
            "INSERT INTO probe_runs(source,outcome,probed_at,records,detail) "
            "VALUES(?,?,?,?,?)",
            (source, outcome, probed_at, records, detail))
        self._conn.commit()
        return cur.lastrowid

    def last_probe(self, source: str) -> Optional[Dict[str, Any]]:
        cur = self._conn.execute(
            "SELECT probe_id,source,outcome,probed_at,records,detail "
            "FROM probe_runs WHERE source=? ORDER BY probe_id DESC LIMIT 1",
            (source,))
        row = cur.fetchone()
        if row is None:
            return None
        cols = ["probe_id", "source", "outcome", "probed_at", "records", "detail"]
        return dict(zip(cols, row))

    # -- entities ----------------------------------------------------------
    def get_entity(self, key: str) -> Optional[Dict[str, Any]]:
        cur = self._conn.execute(
            "SELECT key,source,kind,concrete,first_seen,last_seen,current "
            "FROM entities WHERE key=?", (key,))
        row = cur.fetchone()
        if row is None:
            return None
        ent = dict(zip(["key", "source", "kind", "concrete", "first_seen",
                        "last_seen", "current"], row))
        try:
            ent["current"] = json.loads(ent["current"])
        except json.JSONDecodeError:
            ent["current"] = {}
        return ent

    def upsert_entity(self, key: str, source: str, kind: str, concrete: bool,
                      fields: Dict[str, Any], observed_at: str,
                      first_seen: Optional[str] = None) -> None:
        now = first_seen or observed_at
        self._conn.execute(
            "INSERT INTO entities(key,source,kind,concrete,first_seen,last_seen,current) "
            "VALUES(?,?,?,?,?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET "
            "last_seen=excluded.last_seen, current=excluded.current, "
            "concrete=excluded.concrete, kind=excluded.kind",
            (key, source, kind, int(bool(concrete)), now, observed_at,
             json.dumps(fields, ensure_ascii=False)))
        self._conn.commit()

    def list_entities(self, source: Optional[str] = None) -> List[Dict[str, Any]]:
        q = ("SELECT key,source,kind,concrete,first_seen,last_seen,current "
             "FROM entities")
        args: tuple = ()
        if source:
            q += " WHERE source=?"
            args = (source,)
        rows = self._conn.execute(q, args).fetchall()
        out = []
        for row in rows:
            ent = dict(zip(["key", "source", "kind", "concrete", "first_seen",
                            "last_seen", "current"], row))
            try:
                ent["current"] = json.loads(ent["current"])
            except json.JSONDecodeError:
                ent["current"] = {}
            out.append(ent)
        return out

    # -- changes -----------------------------------------------------------
    def add_change(self, probe_id: int, rec: ChangeRecord) -> int:
        cur = self._conn.execute(
            "INSERT INTO changes(probe_id,entity_key,source,kind,observed_at,"
            "field_changes,before,after,note) VALUES(?,?,?,?,?,?,?,?,?)",
            (probe_id, rec.entity_key, rec.source, rec.kind, rec.observed_at,
             json.dumps(rec.field_changes, ensure_ascii=False),
             json.dumps(rec.before, ensure_ascii=False, default=str),
             json.dumps(rec.after, ensure_ascii=False, default=str),
             rec.note))
        return cur.lastrowid

    def recent_changes(self, source: Optional[str] = None,
                       limit: int = 50) -> List[Dict[str, Any]]:
        q = ("SELECT probe_id,entity_key,source,kind,observed_at,field_changes,"
             "before,after,note FROM changes")
        args: tuple = ()
        if source:
            q += " WHERE source=?"
            args = (source,)
        q += " ORDER BY id DESC LIMIT ?"
        rows = self._conn.execute(q, args + (limit,)).fetchall()
        return [dict(zip(["probe_id", "entity_key", "source", "kind",
                          "observed_at", "field_changes", "before", "after",
                          "note"], r)) for r in rows]


# ---------------------------------------------------------------------------
# Reconcile: compare new snapshots to stored state and emit changes + triggers
# ---------------------------------------------------------------------------

def _fields_of(snapshot: EntitySnapshot) -> Dict[str, Any]:
    return snapshot.fields


# ---------------------------------------------------------------------------
# Maturation association (Task C-Fix2: CPO stable source anchor + maturation)
# ---------------------------------------------------------------------------
# CPO early leads (season cards) carry NO native per-session ID and NO stable
# per-session source_url — the season article URL is shared by every card and the
# maturing program pages live at unrelated art_1701 URLs. Step-1/Step-2
# verification against real paired CPO data showed the ONLY key that is both
# unique and aligned across the early-lead and concrete surfaces is the exact
# attribute tuple (source, event_date, venue) (0 collisions across two full
# seasons; all real season-card -> program-page pairs share date+venue).
# normalized_title is deliberately NOT part of the key: in real paired data it
# matched 0/17 times (season-card "title" is the cast field, e.g. "Serena WANG,
# piano", while the mature title is the marketing name) — using it would cause
# false negatives. So we never match on title/date *similarity*; we match on an
# exact, uniqueness-verified auxiliary key and fall back to CREATED+MISSING
# (no guessing) whenever it is not exactly one unambiguous candidate.

_MATURED_LINK_KEY = "_matured_to"     # on the early-lead entity: concrete key it grew into
_MATURED_FROM_KEY = "_matured_from"   # on the concrete entity: early-lead key it came from

_NOTE_MATURED = "maturation: early lead (no concrete time) grew into this concrete " \
                "session; same business entity, distinct event identity preserved"
_NOTE_AMBIGUOUS = "maturation candidate skipped: (source,event_date,venue) is not " \
                  "unique among early leads -> AMBIGUOUS, no association guessed"


def _find_maturation_lead(store: "TrackerStore", source: str,
                          fields: Dict[str, Any]) -> Optional[str]:
    """Return exactly one existing early-lead entity key to associate a new
    concrete session with, or None.

    A maturation link is justified only when the incoming concrete session's
    (event_date, venue) matches exactly one *still-early* (non-concrete, no
    concrete time) lead of the same source. Zero matches -> normal CREATED.
    More than one -> AMBIGUOUS, associate nothing (never guess).

    Only exact attribute equality is used — no title/date similarity scoring.
    """
    event_date = fields.get("event_date")
    venue = fields.get("venue")
    if _is_blank(event_date) or _is_blank(venue):
        return None
    candidates = []
    for ent in store.list_entities(source):
        if ent["concrete"]:
            continue  # only bridge an early lead, never a concrete session
        cur = ent["current"]
        if cur.get("event_date") == event_date and cur.get("venue") == venue:
            candidates.append(ent["key"])
    if len(candidates) == 1:
        return candidates[0]
    return None  # 0 -> plain new entity; >=2 -> AMBIGUOUS (handled by caller)


def _neutral_collision(store: "TrackerStore", source: str,
                       fields: Dict[str, Any]) -> int:
    """Number of early-lead entities matching the concrete session's
    (source,event_date,venue). Used only to label the AMBIGUOUS case; no
    association is guessed when it is >1."""
    event_date = fields.get("event_date")
    venue = fields.get("venue")
    if _is_blank(event_date) or _is_blank(venue):
        return 0
    return sum(
        1 for ent in store.list_entities(source)
        if not ent["concrete"]
        and ent["current"].get("event_date") == event_date
        and ent["current"].get("venue") == venue
    )


def _record_matured_lead(store: "TrackerStore", lead_key: str, concrete_key: str,
                         observed_at: str) -> None:
    """Stamp a matured early lead with its concrete counterpart so the MISSING
    pass and later probes treat it as resolved (matured), not vanished.

    The lead keeps its own P-key identity (business-entity anchor) and stays
    non-concrete; only a tracker-layer link is written. No-op if the lead no
    longer exists."""
    ent = store.get_entity(lead_key)
    if ent is None:
        return
    cur = dict(ent["current"])
    cur[_MATURED_LINK_KEY] = concrete_key
    store.upsert_entity(lead_key, ent["source"], ent["kind"],
                        bool(ent["concrete"]), cur, observed_at,
                        first_seen=ent["first_seen"])


def _field_change_flags(diff: event_diff.Diff) -> Dict[str, bool]:
    fc = diff.fields
    return {
        "time_changed": fc.time_changed,
        "venue_changed": fc.venue_changed,
        "name_changed": fc.name_changed,
        "program_changed": fc.program_changed,
        "performer_changed": fc.performer_changed,
        "price_changed": fc.price_changed,
        "status_changed": fc.status_changed,
        "ticket_url_changed": fc.ticket_url_changed,
    }


def _trigger_for_change(rec: ChangeRecord, concrete: bool,
                        was_concrete: bool, lifecycle_before: str,
                        lifecycle_after: str) -> Optional[Trigger]:
    """Map one reconciled change onto a follow-up action (never auto-run).

    Returns a Trigger only when the change is actionable; None otherwise.

    Priority: new concrete session > maturity transition > behaviourally
    important updates (ticket / lifecycle) > enrichment > plain identity/
    content change.
    """
    src, key, kind = rec.source, rec.entity_key, rec.kind
    if kind == CHANGE_CREATED and concrete:
        return Trigger(key, src, "new_concrete_session", rec.observed_at,
                       "a concrete session appeared; eligible for the existing "
                       "confirmation & recommendation flow")
    if kind == CHANGE_CREATED:
        return Trigger(key, src, "new_early_lead", rec.observed_at,
                       "early lead recorded; tracking, not promoted")
    if kind == CHANGE_MATURED:
        return Trigger(key, src, "promoted_to_concrete", rec.observed_at,
                       "identity now complete (city+date+time+venue); candidate "
                       "for the existing confirmation flow")
    # Not a new/unchanged/missing path — look at which fields moved.
    flags = rec.field_changes
    if flags.get("status_changed"):
        return Trigger(key, src, "status_or_ticket_changed", rec.observed_at,
                       f"lifecycle {lifecycle_before} -> {lifecycle_after}")
    if flags.get("program_changed") or flags.get("performer_changed") \
            or flags.get("price_changed"):
        return Trigger(key, src, "field_enrichment", rec.observed_at,
                       "programme/performer/price gained new content")
    if flags.get("time_changed") or flags.get("venue_changed") \
            or flags.get("name_changed") or flags.get("ticket_url_changed"):
        return Trigger(key, src, "identity_or_pointer_changed", rec.observed_at,
                       "identity/pointer field changed (possible reschedule)")
    return None


def reconcile(store: TrackerStore, result: ProbeResult,
              observed_at: str) -> List[Trigger]:
    """Persist a probe and reconcile each snapshot against the previous state.

    Returns the list of follow-up triggers emitted by this probe.
    """
    probe_id = store.new_probe(result.source, result.outcome, observed_at,
                               len(result.snapshots), result.detail)
    triggers: List[Trigger] = []
    for snapshot in result.snapshots:
        key = snapshot.key
        prev = store.get_entity(key)
        concurrency = is_concrete_session(snapshot.fields)
        fields = _fields_of(snapshot)

        if prev is None:
            kind = CHANGE_CREATED
            note = ""
            # A brand-new concrete key (CPO P->F maturation produces a DIFFERENT
            # event_id because start_time enters the fingerprint) may be the same
            # business entity as an existing early lead. Bridge them only on the
            # exact, uniqueness-verified (source,event_date,venue) key.
            if concurrency:
                lead = _find_maturation_lead(store, result.source, fields)
                if lead is not None:
                    kind = CHANGE_MATURED
                    note = _NOTE_MATURED + f" (from early lead {lead})"
                elif _neutral_collision(store, result.source, fields) > 0:
                    note = _NOTE_AMBIGUOUS
            rec = ChangeRecord(key, result.source, kind,
                               after=fields, observed_at=observed_at, note=note)
            store.add_change(probe_id, rec)
            persist_fields = dict(fields)
            if kind == CHANGE_MATURED:
                persist_fields[_MATURED_FROM_KEY] = lead
                # Record the reverse link on the early lead so mark_missing does
                # not mistake a matured leader for a vanished record.
                _record_matured_lead(store, lead, key, observed_at)
            store.upsert_entity(key, result.source, snapshot.kind, concurrency,
                                persist_fields, observed_at)
            trig = _trigger_for_change(rec, concurrency, False,
                                       event_lifecycle.UNKNOWN,
                                       event_lifecycle.UNKNOWN)
            if trig:
                triggers.append(trig)
            continue

        prev_fields = prev["current"]
        prev_concrete = bool(prev["concrete"])
        diff = event_diff.diff_events(prev_fields, fields)

        if diff.kind == event_diff.UNCHANGED:
            store.upsert_entity(key, result.source, snapshot.kind, concurrency,
                                fields, observed_at,
                                first_seen=prev["first_seen"])
            continue

        kind = diff.kind  # CREATED / UPDATED (MISSING handled by caller)
        rec = ChangeRecord(key, result.source, kind,
                           field_changes=_field_change_flags(diff),
                           before=prev_fields, after=fields,
                           observed_at=observed_at)

        # Maturity transition: an early lead whose identity became complete.
        if not prev_concrete and concurrency:
            rec.kind = CHANGE_MATURED
            kind = CHANGE_MATURED

        lc_before = event_lifecycle.derive_lifecycle(
            _as_event_like(prev_fields), date.today())
        lc_after = event_lifecycle.derive_lifecycle(
            _as_event_like(fields), date.today())

        store.add_change(probe_id, rec)
        store.upsert_entity(key, result.source, snapshot.kind, concurrency,
                            fields, observed_at, first_seen=prev["first_seen"])
        trig = _trigger_for_change(rec, concurrency, prev_concrete,
                                   lc_before, lc_after)
        if trig:
            triggers.append(trig)
    return triggers


def mark_missing(store: TrackerStore, source: str, present_keys: set,
                 observed_at: str) -> List[Trigger]:
    """MISSING pass: entities under ``source`` that were seen before but are not
    in this probe's snapshot set.

    Emitted as CHANGE_MISSING records (structural absence), never as lifecycle
    CANCELLED (MISSING != CANCELLED — consistent with event_diff/event_lifecycle).

    probe_runs only ever records REAL probes: this pass attaches its MISSING
    changes to the most recent real probe for ``source`` (the one just recorded
    by :func:`reconcile` for this probe) via ``last_probe``, and NEVER inserts a
    synthetic "missing pass" EMPTY probe row. That keeps ``last_probe`` and
    ``due_sources`` reflecting the true latest probe, and a genuinely empty
    directory is still recorded as EMPTY by ``reconcile`` (result.outcome).
    """
    last = store.last_probe(source)
    if last is None:
        # No real probe to attach to yet — nothing to classify as missing.
        return []
    probe_id = last["probe_id"]
    missing = [ent for ent in store.list_entities(source)
               if ent["key"] not in present_keys
               and not ent["current"].get(_MATURED_LINK_KEY)]
    if not missing:
        return []
    triggers: List[Trigger] = []
    for ent in missing:
        rec = ChangeRecord(ent["key"], source, CHANGE_MISSING,
                           before=ent["current"], observed_at=observed_at,
                           note="record not present in this probe's feed")
        store.add_change(probe_id, rec)
        triggers.append(Trigger(ent["key"], source, "not_in_feed_this_probe",
                                observed_at,
                                "previously tracked entity absent from this "
                                "probe (never auto-cancelled)"))
    return triggers


def _as_event_like(fields: Dict[str, Any]):
    """Expose a plain dict as an ``event``-like object for lifecycle derive.

    event_lifecycle.derive_lifecycle reads attribute-style fields; module-level
    helpers read ``getattr``-style access, so we wrap the dict.
    """
    class _Dot(dict):
        __getattr__ = dict.get
    return _Dot(fields)


# ---------------------------------------------------------------------------
# Scheduling
# ---------------------------------------------------------------------------

def due_sources(config: Dict[str, Dict[str, Any]], store: TrackerStore,
                today: date) -> List[str]:
    """Return the sources whose next probe is due (or never probed).

    Frequency comes from the config (per source ``interval_days``); it is never
    hardcoded in collection logic. A source with no prior probe is always due.
    """
    due = []
    for src, cfg in config.items():
        if not cfg.get("enabled", True):
            continue
        last = store.last_probe(src)
        interval = int(cfg.get("interval_days", 7))
        if last is None:
            due.append(src)
            continue
        try:
            last_dt = datetime.fromisoformat(last["probed_at"])
        except (ValueError, TypeError):
            due.append(src)  # unparseable last-probe time: probe to be safe
            continue
        if (today - last_dt.date()).days >= interval:
            due.append(src)
    return due
