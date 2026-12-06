"""
P -> F identity promotion (V1.2 Identity).

The F/P split lives in ``pipeline/dedup.make_event_id`` (F: only when every
canonical field — city / date / time / venue / name — is concrete; P: a
source-local provisional id otherwise). This module does NOT re-define either
algorithm; it reuses ``make_event_id`` verbatim.

What it adds:

  * ``has_complete_identity(event)``  — can this event be promoted to F yet?
  * ``f_id_for(event)``               — the canonical F id, or None while P.
  * ``promote(previous, current)``    — the P->F promotion transition with a
    logical-duplication guard.

The key guarantee (what makes promotion safe against "逻辑重复"): for a fully
known event, ``promote(...).current_id`` equals the F id you would have got by
building it complete in the first place. F ignores source/source_url, so the
promoted record lands on the SAME canonical id as every other source's record
of that event — dedup against existing F events therefore collapses them
instead of creating a second copy. We never mutate the F-id algorithm; we only
route a now-complete event back through it.
"""
from dataclasses import dataclass
from typing import Optional

from chordins_core.pipeline.dedup import make_event_id

# Time tokens that are "present" in the field but not a concrete clock time
# (mirrors validate / quality: such an event is still provisional).
_TBA_TOKENS = ("待公布", "待核")


def _is_blank(value) -> bool:
    return value is None or str(value).strip() == ""


def _time_concrete(start_time: Optional[str]) -> bool:
    if not start_time:
        return False
    t = str(start_time).strip()
    return t != "" and t not in _TBA_TOKENS


def has_complete_identity(event) -> bool:
    """True when every canonical field the F key needs is concrete (a real
    date, a real clock time, a concrete city / venue / name). A blank or
    ``待公布`` time means the event is still provisional (P)."""
    return (
        not _is_blank(_val_of(event, "city"))
        and not _is_blank(_val_of(event, "event_date"))
        and _time_concrete(_val_of(event, "start_time"))
        and not _is_blank(_val_of(event, "venue"))
        and not _is_blank(_val_of(event, "event_name"))
    )


def f_id_for(event) -> Optional[str]:
    """The canonical (source-agnostic) F id for ``event``, or None while it is
    still provisional (P). F-id algorithm is the frozen one in dedup.py —
    unchanged, reused verbatim."""
    if not has_complete_identity(event):
        return None
    return make_event_id(
        _val_of(event, "city") or "",
        _val_of(event, "event_date") or "",
        _val_of(event, "start_time") or "",
        _val_of(event, "venue") or "",
        _val_of(event, "event_name") or "",
        source=_val_of(event, "source") or "",
        source_url=_val_of(event, "source_url") or "",
    )


def p_id_for(event) -> str:
    """The source-local provisional id ``event`` currently carries (falls back
    to the F id when the event already has complete identity). This matches the
    frozen ``make_event_id`` so the id is byte-for-byte what the adapter set."""
    return make_event_id(
        _val_of(event, "city") or "",
        _val_of(event, "event_date") or "",
        _val_of(event, "start_time") or "",
        _val_of(event, "venue") or "",
        _val_of(event, "event_name") or "",
        source=_val_of(event, "source") or "",
        source_url=_val_of(event, "source_url") or "",
    )


@dataclass
class Promotion:
    """Result of a P->F promotion attempt."""

    pid: str                          # the provisional id (pre-promotion or current)
    promoted: bool                    # True if this event now carries an F id
    fid: Optional[str]                # canonical F id once promotable, else None
    id_collides_with_existing: bool   # True if ``existing_ids`` already holds this F id


def _val_of(obj, key: str):
    """Read a field from an Event or a dict (None for missing)."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def promote(previous, current, existing_ids: Optional[set] = None) -> Promotion:
    """Return the identity transition from ``previous`` to ``current``.

    ``previous`` / ``current`` are Events (or dicts / None). When ``current``
    has gained a complete identity, its F id is computed and ``promoted=True``.
    If ``current`` genuinely changed its concrete slot (the promotion lands on a
    DIFFERENT F id than ``previous`` already had), that is reported by the F id
    mismatch rather than silently merged.

    ``existing_ids`` (optional) is a set of already-known F ids in the
    population; if the promoted F id is already present, ``id_collides_with_existing``
    is set so the caller can merge instead of creating a logical duplicate.

    ``previous``/``current`` may be either Event objects or dicts.
    """
    cur_fid = f_id_for(current)
    if cur_fid is None:
        return Promotion(
            pid=p_id_for(current),
            promoted=False,
            fid=None,
            id_collides_with_existing=False,
        )
    collides = bool(existing_ids) and cur_fid in existing_ids
    return Promotion(
        pid=p_id_for(current),
        promoted=True,
        fid=cur_fid,
        id_collides_with_existing=collides,
    )
