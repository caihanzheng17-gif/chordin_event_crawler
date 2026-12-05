"""V1.7-B2: explicit bilingual artist-name aliases (bridge-candidate resource).

This is the ONLY accepted source of cross-language artist identity for the
read-only bridge signal in ``bridge_candidate.py``. Every entry is an explicit,
curated mapping between the Chinese and English/romanic spelling of the SAME
named artist. We deliberately accept NO fuzzy pinyin guessing, NO machine
translation, and NO ad-hoc generic synonyms — an artist is bridgeable only when
their bilingual name lives in this table.

Matching is designed to be precise and auditable:
  * each entity (a canonical artist, keyed by ascii slug) maps to a set of
    *explicit alias spellings* (CN + EN/romanic);
  * an observation "matches" an entity when one of those aliases is found, as a
    contiguous token run, in one of its artist role fields (performers /
    soloists — see ``bridge_candidate.ARTIST_TEXT_FIELDS``);
  * a bridge candidate is produced only when BOTH sides match the SAME entity.

Per V1.7-B2 scope this table is a minimal, evidence-backed starter set
(verified against the offline Wu/Xinghai Khatia fixtures). Expanding it is an
owner decision, governed by ``ALIAS_MAINTENANCE.md`` and enforced by
``validate_alias_table``, not something to guess here.
"""
from __future__ import annotations

import re
from typing import FrozenSet, Iterable, List, Mapping

# Canonical entity id -> set of explicit bilingual alias spellings.
# Aliases are the *display* spellings as they appear in source free-text
# (separators like ・/· and spaces are normalised at match time); keep them as
# faithful to observed source spelling as we can.
BILLINGUAL_ARTIST_ALIASES: Mapping[str, FrozenSet[str]] = {
    # Khatia Buniatishvili — Wu news_1437 EN name + Xinghai 22010 CN/EN name.
    # Aliases are separate CN / EN spellings (never a combined bilingual guess);
    # the Xinghai credit "卡蒂雅·布尼亚季什维莉  Khatia Buniatishvili" is matched
    # via its CN name and/or its EN name independently below.
    "khatia-buniatishvili": frozenset({
        "卡蒂雅·布尼亚季什维莉",          # Xinghai full CN name (with ・)
        "布尼亚季什维莉",                 # CN surname
        "Khatia Buniatishvili",          # EN full name
        "Buniatishvili",                 # EN surname
        "Pianist Khatia Buniatishvili",  # Wu performers full (role-prefixed)
    }),
}


def aliases_for(entity: str) -> FrozenSet[str]:
    """Return the explicit alias set for a canonical entity id (empty if absent)."""
    return BILLINGUAL_ARTIST_ALIASES.get(entity, frozenset())


def entities() -> FrozenSet[str]:
    """All known canonical entity ids, deterministically ordered when iterated."""
    return frozenset(BILLINGUAL_ARTIST_ALIASES.keys())


# ---------------------------------------------------------------------------
# Alias-table validation (maintenance guard) ----------------------------------
# ---------------------------------------------------------------------------

_CJK_RE = re.compile(r"[一-鿿㐀-䶿]")
_EN_RE = re.compile(r"[A-Za-z]")


def _has_cjk(s: str) -> bool:
    return bool(_CJK_RE.search(s))


def _has_en(s: str) -> bool:
    return bool(_EN_RE.search(s))


def validate_alias_table(table: Mapping[str, Iterable[str]]) -> List[str]:
    """Validate an alias table as a *bilingual bridge resource*; return a list
    of human-readable problems (empty list == valid).

    Checks enforced (per ``ALIAS_MAINTENANCE.md``):
      * every entity key is a non-empty string;
      * every entity has a non-empty alias set;
      * every alias is a non-blank string that tokenizes to non-empty content;
      * every entity carries both a Chinese (CJK) spelling and an English/Latin
        spelling (otherwise it could never satisfy the bridge bilingual gate);
      * no alias spelling is registered under TWO different entities (cross-
        entity ambiguity is rejected, never silently resolved).

    This is a maintenance/CI guard, not a runtime matcher dependency."""
    problems: List[str] = []
    alias_to_entities: dict[str, List[str]] = {}

    for entity, aliases in table.items():
        if not isinstance(entity, str) or not entity.strip():
            problems.append(f"empty/invalid entity key: {entity!r}")
            continue
        alias_list = list(aliases)
        if not alias_list:
            problems.append(f"entity {entity!r} has an empty alias set")
            continue
        has_cjk = has_en = False
        for alias in alias_list:
            if not isinstance(alias, str) or not alias.strip():
                problems.append(f"entity {entity!r}: blank alias {alias!r}")
                continue
            # alias must tokenize to non-empty content (not all separators).
            if not re.sub(r"[\s　·•．・\-—_/,，;；]+", "", alias).strip():
                problems.append(f"entity {entity!r}: separator-only alias {alias!r}")
                continue
            if _has_cjk(alias):
                has_cjk = True
            if _has_en(alias):
                has_en = True
            alias_to_entities.setdefault(alias, []).append(entity)
        if not has_cjk:
            problems.append(f"entity {entity!r} has no Chinese (CJK) spelling")
        if not has_en:
            problems.append(f"entity {entity!r} has no English/Latin spelling")

    for alias, owners in sorted(alias_to_entities.items()):
        if len(set(owners)) > 1:
            problems.append(
                f"alias {alias!r} is registered under multiple entities: "
                f"{sorted(set(owners))}"
            )
    return problems


def assert_table_usable(table: Mapping[str, Iterable[str]]) -> None:
    """Raise ``ValueError`` with the problems if ``table`` is not a valid
    bilingual bridge resource. Used by tests and by maintainers."""
    problems = validate_alias_table(table)
    if problems:
        raise ValueError("invalid bilingual alias table:\n  " + "\n  ".join(problems))
