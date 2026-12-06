"""V1.6-B4: read-only *candidate index* over existing audit NDJSON runs.

This is a pure, in-memory, deterministic slice. It:
  * reads one or more existing audit runs through ``pipeline.audit_log.replay``
    (B1/B2/B3 NDJSON Event snapshots) and reuses only the clearly replayable
    event rows;
  * reuses the frozen dedup determination via ``pipeline.dedup_resolution.resolve``
    (which itself reuses the frozen ``pipeline/dedup.py`` primitives) to label
    observation pairs;
  * returns a *candidate* list — proposing pairs of observations that MAY be the
    same real-world event — and never an association confirmation or a merge.

Candidate / proposal semantics (deliberate and explicit):
  * ``EXACT_MATCH`` (same canonical **F-id**) is the strongest candidate reason,
    but it is STILL only a candidate — not a confirmation and not a merge.
  * ``PROBABLE_DUPLICATE`` (frozen fuzzy dedup verdict) is only a candidate and
    is never upgraded to CONFIRMED / AUTO_MERGED / any associated state.
  * P-id, ``source_key``, URL and content hash are NEVER treated as cross-run
    stable identity anchors. In particular two observations that share only a
    source-local P-id (which folds in source+source_url) are not reported as an
    identity candidate at all — that same-source/same-row equality would be a
    trivially "observed twice" case, not a real cross-run relationship we can
    vouch for. (See constraint 4.)

Contract with ``audit_log.replay`` (constraint 6):
  * only ``event_rows`` that replay clearly (valid seq + event_json under the
    run's own id) are used;
  * each run's ``status`` (complete / incomplete / missing_header) and
    ``corrupted_lines`` are surfaced verbatim in ``RunStatus`` for diagnostics;
  * a run that is incomplete (header without final run_meta) or that lost
    sessions/corrupt rows is reported as such — it is NEVER read as "cancelled",
    "absent" or "the event disappeared". No lifecycle is applied here.

Read-only guarantees: this module never writes a file, never mutates an Event,
never rewrites/cleans/migrates input records, and never touches the network.
Input files are only opened for reading by ``replay``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Iterable

from chordins_core.pipeline import audit_log
from chordins_core.pipeline.dedup_resolution import resolve, EXACT_MATCH, PROBABLE_DUPLICATE


# ---------------------------------------------------------------------------
# Result record types --------------------------------------------------------
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RunStatus:
    """One replayed audit run for diagnostics. Mirrors ``audit_log.replay``.

    ``status``/``corrupted_lines``/``event_count``/``run_id`` come straight from
    the replay result; they are facts about the run, never an interpretation of
    the underlying real-world events."""
    path: str
    run_id: Optional[str]
    status: str                      # "complete" | "incomplete" | "missing_header"
    corrupted_lines: int
    event_count: int
    has_meta: bool


@dataclass(frozen=True)
class Observation:
    """One replayable event observation — the atomic unit of the index.

    ``event`` is the frozen ``event_json`` payload (unmodified). ``source_key``
    is carried through ONLY so it can be shown not to influence matching; it is
    never used as an identity anchor (constraint 4)."""
    obs_id: str
    run_id: str
    seq: int
    source: str
    source_key: Optional[str]
    event: dict


@dataclass(frozen=True)
class CandidatePair:
    """A proposal that two observations MAY be the same real-world event.

    This is a candidate, never a confirmation or a merge. ``reason`` is
    ``EXACT_MATCH`` (same canonical F-id) or ``PROBABLE_DUPLICATE`` (frozen
    fuzzy dedup). ``obs_a``/``obs_b`` are the two obs_ids in canonical sorted
    order; a pair appears exactly once. ``id`` is the shared candidate canonical
    id (F-id for EXACT_MATCH); ``of_id`` names the counterpart id for
    PROBABLE_DUPLICATE (identical to ``id`` for EXACT_MATCH)."""

    obs_a: str
    obs_b: str
    reason: str
    id: str
    of_id: Optional[str]
    matched: bool                     # True == same canonical id (EXACT_MATCH)

    @property
    def merged(self) -> bool:
        # This layer never merges; the attribute exists so callers are explicit
        # that a candidate is a PROPOSAL, not a merge.
        return False

    @property
    def confirmed(self) -> bool:
        # A candidate index never confirms. Stated for the same reason as
        # ``merged``: an explicit always-False so no caller mistakes a candidate
        # for an association confirmation.
        return False


@dataclass(frozen=True)
class CandidateIndex:
    """The deterministic, in-memory index for the set of runs given at build."""

    runs: tuple[RunStatus, ...] = ()
    observations: tuple[Observation, ...] = ()
    candidates: tuple[CandidatePair, ...] = ()

    def candidates_for(self, obs_id: str) -> tuple[CandidatePair, ...]:
        """Deterministically ordered candidate proposals involving one obs."""
        return tuple(p for p in self.candidates
                     if p.obs_a == obs_id or p.obs_b == obs_id)

    def count_by_reason(self) -> dict[str, int]:
        from collections import Counter
        return dict(Counter(p.reason for p in self.candidates))


# ---------------------------------------------------------------------------
# Frozen F/P completeness ----------------------------------------------------
# ---------------------------------------------------------------------------

def _present(value: Any) -> bool:
    return value is not None and str(value).strip() != ""


def _is_f_complete(event: dict) -> bool:
    """Mirror the frozen ``dedup.make_event_id`` F condition.

    An event is canonical (yields a source-agnostic **F-id**) only when every
    canonical slot is concrete: city, event_date, start_time (present and not
    待公布 TBA), venue and event_name. Anything less yields a source-local P-id
    which is deliberately NOT a cross-run identity anchor here."""
    time_val = (event.get("start_time") or "").strip()
    return (_present(event.get("city"))
            and _present(event.get("event_date"))
            and time_val != "" and time_val != "待公布"
            and _present(event.get("venue"))
            and _present(event.get("event_name")))


# ---------------------------------------------------------------------------
# Construction ---------------------------------------------------------------
# ---------------------------------------------------------------------------

def _expand_runs(run_paths: Iterable[Any]) -> list[Path]:
    """Resolve explicit NDJSON paths; a directory expands to its sorted runs.

    Directories are NOT a generic crawl — they simply gather the ``*.ndjson``
    run files the B1/B2/B3 smokes write to an ``--audit-dir``. Paths are sorted
    for determinism so caller ordering never changes the result."""
    out: list[Path] = []
    for raw in run_paths:
        p = Path(raw)
        if p.is_dir():
            out.extend(sorted(p.glob("*.ndjson")))
        else:
            out.append(p)
    return out


def _observations_from_replay(result: dict[str, Any]) -> list[Observation]:
    obs: list[Observation] = []
    for row in result.get("event_rows", []):
        obs.append(Observation(
            obs_id=row.get("obs_id") or "",
            run_id=row.get("run_id") or "",
            seq=row.get("seq"),
            source=row.get("source") or "",
            source_key=row.get("source_key"),
            event=row.get("event_json", {}),
        ))
    return obs


def _pair_reason(a: Observation, b: Observation) -> Optional[CandidatePair]:
    """Classify one unordered observation pair, or ``None`` if no candidate.

    Reuses ``dedup_resolution.resolve`` (the frozen dedup) for the verdict, then
    refines the F/P boundary required by constraint 4:
      * EXACT_MATCH is reported ONLY when the shared canonical id is a genuine
        F-id on BOTH sides (both nodes canonical). A same id that is only a
        source-local P-id is not a stable cross-run anchor and yields NO
        candidate.
      * PROBABLE_DUPLICATE (frozen fuzzy verdict with differing ids) is reported
        as a candidate as-is.
    """
    res = resolve(a.event, [b.event])

    if res.reason == EXACT_MATCH:
        # Constraint 2 + 4: only an F-id equality is a strong candidate reason;
        # a P-id equality (same source+URL+incomplete) is not a cross-run anchor
        # and is silently dropped (no candidate, no relationship claim).
        if _is_f_complete(a.event) and _is_f_complete(b.event):
            return CandidatePair(
                obs_a=a.obs_id, obs_b=b.obs_id, reason=EXACT_MATCH,
                id=res.id, of_id=res.of_id, matched=True,
            )
        return None

    if res.reason == PROBABLE_DUPLICATE:
        return CandidatePair(
            obs_a=a.obs_id, obs_b=b.obs_id, reason=PROBABLE_DUPLICATE,
            id=res.id, of_id=res.of_id, matched=False,
        )

    # UNIQUE -> no candidate.
    return None


def index_runs(*run_paths: Any, directory: Optional[Any] = None) -> CandidateIndex:
    """Build the read-only candidate index over the given audit NDJSON runs.

    ``*run_paths`` may be NDJSON files or directories of runs; ``directory`` is
    accepted as a convenience synonym for a single audit-dir. At least one input
    is required. Input order never affects the normalized result: observations
    are sorted by obs_id and pairs are emitted in canonical (triangular) order.
    The same run given twice (e.g. via both a directory and an explicit path) is
    indexed once.
    """
    raw = _expand_runs(list(run_paths))
    if directory is not None:
        raw.extend(_expand_runs([directory]))
    seen: set[str] = set()
    paths: list[Path] = []
    for p in raw:
        key = str(Path(p).resolve())
        if key in seen:
            continue
        seen.add(key)
        paths.append(Path(p))
    paths.sort(key=lambda p: str(Path(p).resolve()))

    runs: list[RunStatus] = []
    observations: list[Observation] = []
    for path in paths:
        result = audit_log.replay(path)
        runs.append(RunStatus(
            path=str(path),
            run_id=result.get("run_id"),
            status=result.get("status"),
            corrupted_lines=result.get("corrupted_lines", 0),
            event_count=len(result.get("event_rows", [])),
            has_meta=result.get("meta") is not None,
        ))
        observations.extend(_observations_from_replay(result))

    # Deterministic, input-order-independent ordering.
    observations.sort(key=lambda o: o.obs_id)

    candidates: list[CandidatePair] = []
    for i in range(len(observations)):
        for j in range(i + 1, len(observations)):
            a = observations[i]
            b = observations[j]
            if a.obs_id == b.obs_id:
                continue                      # constraint 5: never self-compare
            pair = _pair_reason(a, b)
            if pair is not None:
                candidates.append(pair)

    return CandidateIndex(runs=tuple(runs),
                          observations=tuple(observations),
                          candidates=tuple(candidates))
