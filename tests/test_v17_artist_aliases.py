"""V1.7-B2: bilingual alias-table maintenance guards (``artist_aliases``).

These tests validate ``pipeline/artist_aliases.validate_alias_table`` — the CI
guard that keeps the explicit bilingual alias resource well-formed. They
deliberately do NOT assert any recall/precision claim: the shipped table has one
confirmed real positive (Khatia), and these tests only check structural
well-formedness plus the cross-entity ambiguity / empty / format rejections.

All tests here are SYNTHETIC maintenance checks on hand-built tables (and one
check that the real shipped table passes validation). None fabricate HTTP data.
"""
import pytest

from chordins_core.pipeline.artist_aliases import (
    BILLINGUAL_ARTIST_ALIASES,
    assert_table_usable,
    validate_alias_table,
)


def test_shipped_table_is_valid_bilingual_resource():
    """The real table must always pass validation (its own consistency guard)."""
    problems = validate_alias_table(BILLINGUAL_ARTIST_ALIASES)
    assert problems == [], f"shipped table invalid: {problems}"
    # and the assertion wrapper agrees.
    assert_table_usable(BILLINGUAL_ARTIST_ALIASES)


def _ok(table):
    return validate_alias_table(table) == []


def test_valid_two_entity_bilingual_table_passes():
    """A well-formed bilingual table (CN+EN per entity, no conflicts) is valid."""
    table = {
        "a-artist": {"A 甲", "Artist A", "甲"},
        "b-artist": {"B 乙", "Artist B", "乙"},
    }
    assert _ok(table)


def test_entity_missing_english_spelling_is_rejected():
    """An entity with only Chinese spellings could never satisfy the bilingual
    gate -> invalid."""
    table = {"cn-only": {"张三", "阿三"}}
    problems = validate_alias_table(table)
    assert any("no English/Latin spelling" in p for p in problems)


def test_entity_missing_chinese_spelling_is_rejected():
    table = {"en-only": {"John Doe", "Doe"}}
    problems = validate_alias_table(table)
    assert any("no Chinese (CJK) spelling" in p for p in problems)


def test_empty_entity_alias_set_is_rejected():
    table = {"empty-artist": set()}
    problems = validate_alias_table(table)
    assert any("empty alias set" in p for p in problems)


def test_blank_and_separator_only_aliases_are_rejected():
    table = {
        "art": {" ", "·—・", "Real Name", "真实姓名"},
    }
    problems = validate_alias_table(table)
    assert any("blank alias" in p for p in problems)
    assert any("separator-only alias" in p for p in problems)


def test_cross_entity_alias_conflict_is_rejected():
    """The SAME alias spelling registered under two different entities is an
    ambiguity and must be rejected, never silently resolved."""
    table = {
        "east": {"Khatia Buniatishvili", "卡蒂雅·布尼亚季什维莉"},
        "west": {"Khatia Buniatishvili", "卡特雅·布尼亚季什维莉"},
    }
    problems = validate_alias_table(table)
    assert any("multiple entities" in p for p in problems)
    assert any("khatia-buniatishvili" in p.lower() or "Khatia" in p for p in problems)


def test_assert_table_usable_raises_on_invalid_table():
    bad = {"x": {"只中文"}}                       # missing EN
    with pytest.raises(ValueError) as ei:
        assert_table_usable(bad)
    assert "no English/Latin spelling" in str(ei.value)


def test_empty_table_is_valid_by_convention():
    """An empty table is structurally valid (no entities -> no violations);
    it simply produces no bridge candidates."""
    assert _ok({})
