"""V1.7-B2: read-only *bridge candidate* signal for cross-language artist aliases.

The base candidate index (``candidate_index.index_runs``) only ever reports a
pair when the frozen dedup yields ``EXACT_MATCH`` (same canonical F-id) or
``PROBABLE_DUPLICATE``. Two observations of the same real-world event that are
written in different languages (one source in Chinese, one in English) can fall
through both — their titles differ so the fuzzy dedup says UNIQUE, and their
F-ids differ because ``event_name`` is a canonical slot. That is a *false
negative* the base index cannot see.

This module adds ONE independent, read-only reason on top:

  ``BRIDGE_ARTIST_ALIAS``
    Two F-complete observations at the same slot (date/city/venue, equal time
    when both are explicit) whose free-text artist-name fields each contain an
    explicit, *controlled* bilingual-alias spelling of the SAME artist (CN on
    one side, EN on the other — see ``pipeline.artist_aliases``).

Design constraints honoured (mirror the V1.7-B2 spec):
  * Read-only: no writes, no network, no mutation of any Event, no lifecycle.
  * Never overrides or masquerades as EXACT_MATCH / PROBABLE_DUPLICATE, and
    never confirms or merges: a bridge candidate carries ``merged=False`` and
    ``confirmed=False`` exactly like every other candidate.
  * It appends ONLY on observation pairs where the base index produced no
    EXACT/PROBABLE candidate, so base semantics are never changed.
  * No F-id / P-id / source / source_key / URL / content-hash identity anchor
    is derived or used. ``BridgeCandidate`` carries no ``id``/``of_id``.
  * Only explicitly-configured CN/EN alias mappings are used (no fuzzy pinyin,
    no machine translation, no ad-hoc synonym expansion). Matching is a strict
    contiguous token-run subsequence against the alias tokens, so a partial or
    mid-word spelling never counts.
  * The bilingual requirement is enforced on the pair: at least one matched
    alias across the two sides must be a Chinese (CJK) spelling and at least one
    an English/Latin spelling — a same-language-on-both pair is rejected. The
    evidence returned by ``bridge_artist_alias`` surfaces this explicitly
    (per-side matched aliases with their ``script``, plus ``script_union`` and
    ``bilingual``) so the condition is auditable from the evidence alone.
  * The slot gate is applied before the alias gate: both sides F-complete,
    equal date, equal canonical city, equal venue, and equal start_time when
    both are explicit (an explicit conflict rejects the pair).
  * ``venue_hall`` is deliberately NOT part of the slot gate: the bridge
    threshold is the venue (building), not the specific hall, so two F-complete
    observations of the same concert at the same venue/date/time bridge even if
    one source records a different hall. This is an intentional, documented
    boundary — hall mismatches never disqualify a bridge candidate (and never
    by themselves create one either).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, Iterable, List, Mapping, Optional, Tuple

from chordins_core.pipeline import candidate_index
from chordins_core.pipeline.candidate_index import (
    CandidateIndex, CandidatePair, Observation, RunStatus, _is_f_complete,
)
from chordins_core.pipeline.artist_aliases import BILLINGUAL_ARTIST_ALIASES, validate_alias_table
from chordins_core.pipeline.normalize import normalize_city

# The one independent reason this module may add. It is deliberately NOT one of
# EXACT_MATCH / PROBABLE_DUPLICATE; it is auditable as a separate signal.
BRIDGE_ARTIST_ALIAS = "BRIDGE_ARTIST_ALIAS"

# Free-text artist-name fields scanned for alias evidence. Deliberately the
# dedicated artist-name fields only — never event_name / title, so "title
# proximity" can never be mistaken for artist evidence (per V1.7-B2 spec).
ARTIST_TEXT_FIELDS: Tuple[str, ...] = ("performers", "soloists")

# Token separators for alias / free-text splitting: whitespace (incl \xa0 NBSP),
# and the CN/EN name separators observed in Xinghai/Wu data (・ · ． • - — _ , )
_FIELD_SPLIT_RE = re.compile(r"[\s 　·•．・\-—_/,，;；]+")
_CJK_RE = re.compile(r"[一-鿿㐀-䶿]")

# A minimal declared-time marker: values that mean "no explicit show time".
_TBA_TIMES = frozenset({"", "待公布", "tba", "time tba", "to be announced"})


# ---------------------------------------------------------------------------
# Bridge candidate record ----------------------------------------------------
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Token-run alias matching ---------------------------------------------------
# ---------------------------------------------------------------------------

def _tokenize(text: str) -> List[str]:
    """Split free text / alias into normalized comparison tokens.

    Lowercases and splits on whitespace/NBSP and the CN/EN separators. A
    Japanese-style interpunct ``・`` and the common dot ``·`` / ``．`` / ``•``
    are all treated as separators so "卡蒂雅·布尼亚季什维莉" becomes two
    tokens — the same way the EN name "Khatia Buniatishvili" splits on space."""
    return [t.lower() for t in _FIELD_SPLIT_RE.split(str(text)) if t]


def _is_cjk(text: str) -> bool:
    """True if the spelling contains CJK ideographs (i.e. a Chinese alias)."""
    return bool(_CJK_RE.search(text))


def _script(alias: str) -> str:
    """Classify an alias into a display script for auditability.

    ``"cjk"``      — contains CJK ideographs only (Chinese/romanic-free)
    ``"en"``       — Latin/romanic only
    ``"bilingual"``— contains both CJK and Latin (e.g. a combined CN+EN credit)

    This is purely a *presentation* label on the evidence; it never influences
    matching/identity and is never used as an anchor."""
    has = _is_cjk(alias)
    has_en = bool(re.search(r"[A-Za-z]", alias))
    if has and has_en:
        return "bilingual"
    if has:
        return "cjk"
    return "en"


def _alias_tokens(alias: str) -> List[str]:
    return _tokenize(alias)


def _contains_alias(field_text: Any, alias: str) -> bool:
    """Strict contiguous token-run subsequence: is ``alias`` present, as a run
    of adjacent tokens, in ``field_text``'s token sequence?

    This is deliberately stricter than set intersection: every token of the
    alias must appear consecutively in the same order within the field, so a
    mid-word fragment, a reordering, or a cosmetic substring never counts."""
    if field_text is None:
        return False
    field_tokens = _tokenize(field_text)
    alias_toks = _alias_tokens(alias)
    if not alias_toks:
        return False
    n = len(alias_toks)
    for i in range(len(field_tokens) - n + 1):
        if field_tokens[i:i + n] == alias_toks:
            return True
    return False


# ---------------------------------------------------------------------------
# Slot gate ------------------------------------------------------------------
# ---------------------------------------------------------------------------

def _norm_time(value: Any) -> Optional[str]:
    t = str(value or "").strip()
    if t.lower() in _TBA_TIMES:
        return None
    return t


def _slots_equal(a: dict, b: dict) -> bool:
    """Both F-complete, equal date / canonical city / venue, and equal time when
    both are explicit (an explicit time conflict rejects the pair).

    ``venue_hall`` is intentionally NOT compared: the bridge threshold is the
    venue (building), not the specific hall. A hall difference never disqualifies
    a pair (and never by itself produces one either). See module docstring."""
    if not (_is_f_complete(a) and _is_f_complete(b)):
        return False
    # date
    if (a.get("event_date") or None) != (b.get("event_date") or None):
        return False
    # canonical city
    if normalize_city(a.get("city")) != normalize_city(b.get("city")):
        return False
    # venue
    if str(a.get("venue") or "").strip() != str(b.get("venue") or "").strip():
        return False
    # time — equal only if both explicit; one-sided is allowed; conflict rejects
    ta = _norm_time(a.get("start_time"))
    tb = _norm_time(b.get("start_time"))
    if (ta is not None) and (tb is not None) and ta != tb:
        return False
    return True


# ---------------------------------------------------------------------------
# Pure matching --------------------------------------------------------------
# ---------------------------------------------------------------------------

def bridge_artist_alias(
    a_event: dict,
    b_event: dict,
    alias_table: Optional[Mapping[str, FrozenSet[str]]] = None,
) -> Optional[Dict[str, Any]]:
    """Classify one observation pair purely on cross-language artist evidence.

    ``alias_table`` defaults to the configured ``BILLINGUAL_ARTIST_ALIASES``.
    Returns an evidence dict only when ALL of the following hold, else ``None``
    (no bridge was added — the base verdict stands):
      1. the slot gate passes (both F-complete, equal date/city/venue/time);
      2. each side's artist-name free-text contains an alias of the SAME
         controlled entity;
      3. the evidence is genuinely bilingual: across ALL matched spellings on
         both sides, at least one is a Chinese (CJK) spelling and at least one
         an English/Latin spelling.

    The returned evidence is generated entirely by the real match process
    (nothing is appended after the fact) and is auditable: it carries the full
    per-side matched-alias lists with their ``field`` and ``script`` labels, the
    ``script_union`` (the scripts that make the bilingual condition hold), and a
    boolean ``bilingual``. It is deterministic (fields then sorted aliases) and
    plain JSON-serializable. Evidence is display metadata only — never used as
    an identity anchor.

    Callers (`index_runs_with_bridge`) wrap the returned evidence (plus the two
    obs ids) into a ``CandidatePair`` with ``reason=BRIDGE_ARTIST_ALIAS`` and
    keep the evidence in ``bridge_evidence``; this function itself is pure and
    obs-id-free."""
    if not _slots_equal(a_event, b_event):
        return None
    table = alias_table if alias_table is not None else BILLINGUAL_ARTIST_ALIASES

    matched: List[Tuple[str, List[Dict[str, Any]], List[Dict[str, Any]]]] = []
    for entity in sorted(table):
        ev_a = _match_aliases_in(a_event, table[entity])
        ev_b = _match_aliases_in(b_event, table[entity])
        if not ev_a or not ev_b:
            continue
        # Bilingual evidence = across ALL matched spellings on both sides there
        # is at least one CJK spelling and at least one English/Latin one.
        scripts = {m["script"] for m in (ev_a + ev_b)}
        if "cjk" in scripts and "en" in scripts:
            matched.append((entity, ev_a, ev_b))

    if not matched:
        return None
    entity, ev_a, ev_b = matched[0]
    return {
        "entity": entity,
        "bilingual": True,
        # The union of scripts that makes the bilingual condition hold. A
        # ``bilingual`` alias spelling counts toward both --- it contains CJK
        # and Latin, so it satisfies the CJK side and may satisfy the EN side.
        "script_union": sorted({"cjk", "en"}),
        "side_a": [_match_record(m) for m in ev_a],
        "side_b": [_match_record(m) for m in ev_b],
    }


def _match_record(m: Dict[str, Any]) -> Dict[str, Any]:
    """Render one {alias, field, script} match as an auditable record (copies
    the values; deterministic and serializable)."""
    return {"field": m["field"], "alias": m["alias"], "script": m["script"]}


def _match_aliases_in(event: dict, aliases: Iterable[str]) -> List[Dict[str, Any]]:
    """All {alias, field, script} matches of ``aliases`` in ``event``'s artist
    fields.

    Deterministic: fields in ``ARTIST_TEXT_FIELDS`` order, aliases in sorted
    order. Returns every distinct (alias, field) pair that matches, with the
    alias's ``script`` classification attached, so the language union across
    sides is complete and visible in the evidence (an EN alias on one side and
    a CN alias on the other is seen even when each side also matches the other
    language)."""
    out: List[Dict[str, Any]] = []
    seen: set[tuple] = set()
    for fld in ARTIST_TEXT_FIELDS:
        for alias in sorted(aliases):
            row = (fld, alias)
            if row in seen:
                continue
            if _contains_alias(event.get(fld), alias):
                out.append({"alias": alias, "field": fld, "script": _script(alias)})
                seen.add(row)
    return out


# ---------------------------------------------------------------------------
# Index entry point ----------------------------------------------------------
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class BridgedCandidateIndex:
    """The base index plus the read-only bridge proposals layered on top.

    ``base`` is the exact ``CandidateIndex`` from ``candidate_index.index_runs``
    — unchanged, so base verdicts (EXACT / PROBABLE, always-False merged) keep
    their original semantics. ``candidates`` is the deterministic merge of the
    base candidates and the new BRIDGE_ARTIST_ALIAS candidates (de-duplicated,
    canonical order). ``bridge_evidence`` maps ``(obs_a, obs_b) -> evidence``
    for the bridge proposals, for auditing."""

    base: CandidateIndex
    candidates: Tuple[CandidatePair, ...]
    bridge_evidence: Dict[Tuple[str, str], Dict[str, Any]]

    @property
    def runs(self) -> Tuple[RunStatus, ...]:
        return self.base.runs

    @property
    def observations(self) -> Tuple[Observation, ...]:
        return self.base.observations

    def candidates_for(self, obs_id: str) -> Tuple[CandidatePair, ...]:
        return tuple(p for p in self.candidates
                     if p.obs_a == obs_id or p.obs_b == obs_id)

    def count_by_reason(self) -> Dict[str, int]:
        from collections import Counter
        return dict(Counter(p.reason for p in self.candidates))


def index_runs_with_bridge(
    *run_paths: Any,
    directory: Optional[Any] = None,
    alias_table: Optional[Mapping[str, FrozenSet[str]]] = None,
) -> BridgedCandidateIndex:
    """Base candidate index, then append BRIDGE_ARTIST_ALIAS proposals.

    Mirrors ``candidate_index.index_runs`` for reads/dedup/ordering; the base
    ``CandidateIndex`` is built unchanged via the real
    ``candidate_index.index_runs`` (one-way import, no cycle). Bridge candidates
    are appended only for observation pairs the base reported NO candidate for
    (no EXACT / no PROBABLE), so base verdicts are never overwritten. The result
    is a ``BridgedCandidateIndex`` whose ``candidates`` is the deterministic,
    de-duplicated merge; bridge pairs are distinguishable by
    ``reason=BRIDGE_ARTIST_ALIAS`` and carry their alias evidence in
    ``bridge_evidence``.

    The effective alias table (default or passed) is validated up front: an
    invalid or ambiguous table raises ``ValueError`` rather than silently
    producing candidates from it (see ``ALIAS_MAINTENANCE.md``)."""
    table = alias_table if alias_table is not None else BILLINGUAL_ARTIST_ALIASES
    problems = validate_alias_table(table)
    if problems:
        raise ValueError(
            "alias table is not a valid bilingual resource; refusing to bridge:\n  "
            + "\n  ".join(problems))

    base = candidate_index.index_runs(*run_paths, directory=directory)

    base_pairs: set[Tuple[str, str]] = set()
    for p in base.candidates:
        base_pairs.add((p.obs_a, p.obs_b))

    bridge: List[CandidatePair] = []
    evidence: Dict[Tuple[str, str], Dict[str, Any]] = {}
    seen: set[Tuple[str, str]] = set()

    # Deterministic, input-order-independent: same canonical (triangular) order
    # as the base index.
    sorted_obs = sorted(base.observations, key=lambda o: o.obs_id)
    for i in range(len(sorted_obs)):
        for j in range(i + 1, len(sorted_obs)):
            a = sorted_obs[i]
            b = sorted_obs[j]
            if a.obs_id == b.obs_id:
                continue
            key = (a.obs_id, b.obs_id)
            if key in base_pairs or key in seen:
                continue
            ev = bridge_artist_alias(a.event, b.event, alias_table=alias_table)
            if ev is None:
                continue
            bridge.append(CandidatePair(
                obs_a=a.obs_id, obs_b=b.obs_id, reason=BRIDGE_ARTIST_ALIAS,
                id="", of_id=None, matched=False,
            ))
            evidence[key] = ev
            seen.add(key)

    # Deterministic merge: base + bridge, canonical (obs_a, obs_b) order.
    combined = list(base.candidates) + bridge
    combined.sort(key=lambda p: (p.obs_a, p.obs_b))
    return BridgedCandidateIndex(
        base=base,
        candidates=tuple(combined),
        bridge_evidence=evidence,
    )
