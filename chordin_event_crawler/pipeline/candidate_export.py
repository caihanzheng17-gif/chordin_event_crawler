"""V1.7-B4: read-only *candidate export* — deterministic JSON rendering.

This is the ONE new pure-render capability of the approved B4 min-slice. It
turns an already-built candidate index (``pipeline.candidate_index`` /
``pipeline.bridge_candidate``) into a deterministic JSON **string** for humans
or later tooling to read. It is a lossless, order-stable presentation of what
the index already decided — it never re-runs matching, never adds or removes a
candidate, never changes a reason / order / match state, and never invents a
persistent candidate id.

Guarantees (mirror the read-only contract of the index itself):
  * Pure render: no network, no file open / write, no current time, no random.
  * Byte-deterministic: identical logical input -> identical bytes; container
    order changes do not change the result (explicit sort keys below).
  * ``observed_at`` is NOT exported anywhere. It is not in the frozen Event
    snapshot (``event_json``) at all — it is a row-level audit field — so a
    faithful snapshot export never contains it. We neither fabricate nor infer
    it; each candidate/observation carries no observed_at and nothing claims to
    be one.
  * Candidate semantics preserved: every candidate keeps ``merged=false`` and
    ``confirmed=false``. A candidate is a lead, never "已合并 / 已去重".
  * Identity boundary preserved: obs_id / run_id / seq are references into THIS
    audit snapshot only; they are never described as cross-run stable identity.
  * Run status surfaced verbatim (including ``incomplete`` / corrupted rows);
    an incomplete run is never read as "cancelled" or "absent".

Nothing in this module mutates an Event, an input log, or any frozen resource.
"""
from __future__ import annotations

import json
from typing import Any, Dict, Iterable, Optional, Tuple

# Top-level schema identity. Bump only on a breaking shape change.
SCHEMA = "candidate-export"
VERSION = 1

# Explicit "not cross-run stable" note placed in the output so a downstream
# reader cannot mistake run-scoped obs_id/run_id/seq for persistent identity.
_IDENTITY_NOTE = (
    "obs_id / run_id / seq reference observations inside this audit snapshot "
    "only; they are NOT cross-run stable identity. Candidates are leads, not "
    "confirmed/merged associations."
)

# Serialization policy shared with pipeline/audit_log for byte-identical
# rendering: sorted keys, raw Unicode, compact separators, UTF-8 on encode.
_DUMP_KWARGS: Dict[str, Any] = {
    "sort_keys": True,
    "ensure_ascii": False,
    "separators": (",", ":"),
}


# ---------------------------------------------------------------------------
# Sort keys (the deterministic contract) --------------------------------------
# ---------------------------------------------------------------------------

def _candidate_sort_key(c: Any) -> Tuple[str, str, str]:
    """Candidate canonical order: obs_a, then obs_b, then reason.

    ``BridgedCandidateIndex.candidates`` is already canonical, but we re-sort
    here so the exporter is itself order-independent regardless of how the
    caller assembled the index (the contract is defined at the export layer)."""
    return (str(c.obs_a), str(c.obs_b), str(c.reason))


def _observation_sort_key(o: Any) -> str:
    return str(o.obs_id)


def _run_sort_key(r: Any) -> str:
    return str(r.run_id)


# ---------------------------------------------------------------------------
# Field extractors -----------------------------------------------------------
# ---------------------------------------------------------------------------

def _run_dict(r: Any) -> Dict[str, Any]:
    """One run, surfaced verbatim from ``candidate_index.RunStatus``.

    ``status`` is a fact about the run (complete / incomplete / missing_header);
    ``corrupted_lines`` is a fact. We surface them as-is and NEVER infer a
    cancel/absence from an incomplete run."""
    d: Dict[str, Any] = {
        "run_id": r.run_id,
        "status": r.status,
        "corrupted_lines": r.corrupted_lines,
        "event_count": r.event_count,
        "has_meta": r.has_meta,
    }
    # ``path`` is a diagnostic local path in RunStatus, not an identity anchor.
    if getattr(r, "path", None):
        d["path"] = str(r.path)
    return d


def _observation_export(o: Any) -> Dict[str, Any]:
    """Reference fields for one observation (run-scoped identity = snapshot).

    ``event`` is the frozen ``event_json`` dict exported field-for-field
    (unchanged values, every original key). ``observed_at`` is deliberately
    absent — it is not part of the Event snapshot and is out of export scope.
    ``source_key`` is exported only when available (row-level, observed-scoped);
    it is never fabricated and never a cross-run match key."""
    d: Dict[str, Any] = {
        "obs_id": o.obs_id,
        "run_id": o.run_id,
        "seq": o.seq,
        "source": o.source,
    }
    if o.source_key is not None:
        d["source_key"] = o.source_key
    d["event"] = dict(o.event)      # shallow copy of the frozen snapshot
    return d


def _evidence_or_null(bridge: Dict[Tuple[str, str], Dict[str, Any]],
                      obs_a: str, obs_b: str) -> Optional[Dict[str, Any]]:
    """Bridge evidence for a candidate pair, if present, else ``None``.

    Evidence object semantics are preserved (it is already plain, JSON-
    serializable dict data with per-side alias/field/script, script_union and
    bilingual). Returning ``None`` (rather than inventing a value) is the
    correct "unavailable" representation."""
    ev = bridge.get((obs_a, obs_b))
    if ev is None:
        return None
    return json.loads(json.dumps(ev, **_DUMP_KWARGS))  # deep stable copy, no mutation


def _candidate_dict(c: Any,
                    bridge: Dict[Tuple[str, str], Dict[str, Any]]) -> Dict[str, Any]:
    """One candidate line. Reason / merged / confirmed are the real values
    (merged & confirmed are always ``False`` on the model)."""
    return {
        "obs_a": c.obs_a,
        "obs_b": c.obs_b,
        "reason": c.reason,
        "merged": False,
        "confirmed": False,
        "matched": bool(c.matched),
        "id": c.id,
        "of_id": c.of_id,
        "bridge_evidence": _evidence_or_null(bridge, c.obs_a, c.obs_b),
    }


def _gather_bridge(idx: Any) -> Dict[Tuple[str, str], Dict[str, Any]]:
    """Pull the bridge-evidence mapping off the index if present (base-only
    ``CandidateIndex`` has none -> empty dict)."""
    return dict(getattr(idx, "bridge_evidence", {}) or {})


# ---------------------------------------------------------------------------
# Input validation (before any iteration / conversion) -----------------------
# ---------------------------------------------------------------------------

_MISSING = object()


def _require_section(idx: Any, name: str) -> list:
    """Fetch one required index section and validate it BEFORE converting.

    Returns a ``list`` built from a ``list``/``tuple`` section. Anything that is
    not the accepted container type — a missing attribute, a ``dict``, or a
    ``str`` (the classic ``list("abc")`` char-split pitfall) — is rejected with a
    clear, stable ``TypeError`` instead of silently producing empty or garbled
    output, and instead of surfacing an unrelated deep ``AttributeError``."""
    raw = getattr(idx, name, _MISSING)
    if raw is _MISSING:
        raise TypeError(
            f"candidate export input must be a CandidateIndex / BridgedCandidateIndex "
            f"with a {name!r} section; got {type(idx).__name__}")
    if not isinstance(raw, (list, tuple)):
        raise TypeError(
            f"candidate export section {name!r} must be a list/tuple, "
            f"got {type(raw).__name__}")
    return list(raw)


# ---------------------------------------------------------------------------
# Public entry point ----------------------------------------------------------
# ---------------------------------------------------------------------------

def render_candidate_index(idx: Any) -> str:
    """Render an index (``candidate_index.CandidateIndex`` or
    ``bridge_candidate.BridgedCandidateIndex``) to a deterministic JSON string.

    The index is consumed read-only. ``bridge_evidence`` is taken from
    ``BridgedCandidateIndex`` when present and is empty for a base-only index,
    so an EXACT / PROBABLE-only export carries ``bridge_evidence: null`` on
    every candidate. All sections are emitted in canonical (sorted) order; the
    whole document is sorted-by-key, raw-Unicode, compact.

    Raises ``TypeError`` (before any iteration) if ``idx`` is not an index-like
    object with the required ``runs`` / ``observations`` / ``candidates``
    sections, or if any section is not a list/tuple (e.g. a missing attribute, a
    plain ``dict``, or a ``str``) — it never silently renders empty output and
    never lets an invalid container become a confusing deep error."""
    runs = _require_section(idx, "runs")
    observations = _require_section(idx, "observations")
    candidates = _require_section(idx, "candidates")

    bridge = _gather_bridge(idx)

    doc = {
        "schema": SCHEMA,
        "version": VERSION,
        "identity_note": _IDENTITY_NOTE,
        # Explicit marker: observed_at is out of scope for this slice and is
        # intentionally absent from every observation / candidate / event.
        "observed_at_status": "excluded_by_scope",
        "runs": [_run_dict(r) for r in sorted(runs, key=_run_sort_key)],
        "observations": [_observation_export(o)
                         for o in sorted(observations, key=_observation_sort_key)],
        "candidates": [
            _candidate_dict(c, bridge) for c in sorted(candidates, key=_candidate_sort_key)
        ],
    }
    return json.dumps(doc, **_DUMP_KWARGS) + "\n"
