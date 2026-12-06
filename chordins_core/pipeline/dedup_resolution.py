"""V1.3 *dedup resolution* — decide whether a candidate is a probable duplicate
of a known event, WITHOUT merging.

Reuses the frozen ``pipeline/dedup.py`` primitives verbatim:
  * ``make_event_id``           -> the candidate's canonical F/P id
  * ``is_probable_duplicate``   -> fuzzy cross-source similarity test

The result is a statement ABOUT the candidate (旁路, read-only):

  * ``probable_duplicate=True`` means the caller should NOT insert a second
    record — but a report is NOT a merge. ``dedup_resolution`` never mutates
    ``known`` and never collapses records (PROBABLE_DUPLICATE != 已合并).
  * ``matched`` distinguishes an exact identity match (same canonical id) from
    a fuzzy probable duplicate.

Determinism: ``known`` may be any iterable; the scan iterates it in sorted
(id) order so the verdict is independent of input order. An exact id match
always wins; among fuzzy candidates the first (by sorted id) that qualifies is
reported, deterministically.
"""
from dataclasses import dataclass
from typing import Iterable, Optional

from chordins_core.pipeline.dedup import make_event_id, is_probable_duplicate


@dataclass(frozen=True)
class DedupResolution:
    id: str                         # candidate event_id (make_event_id)
    probable_duplicate: bool        # True -> caller should not insert
    matched: bool                   # True == exact identity/id match
    of_id: Optional[str]            # existing id it duplicates (or None)
    reason: str                     # stable reason key

    @property
    def merged(self) -> bool:
        # This layer never merges; the flag exists so callers can be explicit
        # that PROBABLE_DUPLICATE is a REPORT, not a mutation.
        return False


UNIQUE = "UNIQUE"
EXACT_MATCH = "EXACT_MATCH"
PROBABLE_DUPLICATE = "PROBABLE_DUPLICATE"


def _candidate_id(candidate: dict, *, source: Optional[str] = None,
                  source_url: Optional[str] = None) -> str:
    """Canonical id for a candidate dict, mirroring make_event_id's arg order."""
    return make_event_id(
        candidate.get("city") or "",
        candidate.get("event_date") or "",
        candidate.get("start_time") or "",
        candidate.get("venue") or "",
        candidate.get("event_name") or "",
        source=source or candidate.get("source") or "",
        source_url=source_url or candidate.get("source_url") or "",
    )


def _as_dict(event: object) -> dict:
    if isinstance(event, dict):
        return event
    return event.to_dict()


def resolve(candidate: object,
            known: Iterable[object],
            threshold: float = 0.8) -> DedupResolution:
    """Resolve ``candidate`` against ``known`` events.

    ``known`` is scanned in deterministic (sorted-by-id) order. Returns a
    frozen ``DedupResolution``; never mutates input.
    """
    cand = _as_dict(candidate)
    cand_id = _candidate_id(cand)

    # Order-independent scan: sort by id so input order never changes the result.
    known_list = sorted(
        ((_as_dict(e), _candidate_id(_as_dict(e))) for e in known),
        key=lambda pair: pair[1],
    )
    exact = None
    fuzzy = None
    for existing, existing_id in known_list:
        if existing_id == cand_id:
            exact = existing_id
            break
        if fuzzy is None and is_probable_duplicate(cand, existing,
                                                   threshold=threshold):
            fuzzy = existing_id

    if exact is not None:
        return DedupResolution(id=cand_id, probable_duplicate=True,
                               matched=True, of_id=exact, reason=EXACT_MATCH)
    if fuzzy is not None:
        return DedupResolution(id=cand_id, probable_duplicate=True,
                               matched=False, of_id=fuzzy,
                               reason=PROBABLE_DUPLICATE)
    return DedupResolution(id=cand_id, probable_duplicate=False, matched=False,
                           of_id=None, reason=UNIQUE)
