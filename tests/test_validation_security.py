import pytest

from app.model.entities import TRAIT_KEYS, SkillProfile, TraitProfile
from app.utils.validators import validate_safe_text


@pytest.mark.parametrize("raw_value", ["", " ", "   "])
def test_validate_safe_text_rejects_missing_required_values(raw_value):
    valid, result, message = validate_safe_text(raw_value, "Student alias")

    assert not valid
    assert result == "ERR-VAL-001"
    assert "[ERR-VAL-001]" in message


def test_validate_safe_text_accepts_trimmed_text_at_length_limit():
    raw_value = f"  {'A' * 80}  "

    valid, cleaned, message = validate_safe_text(raw_value, "Notes")

    assert valid
    assert cleaned == "A" * 80
    assert message == ""


def test_validate_safe_text_rejects_text_over_length_limit():
    valid, result, message = validate_safe_text("A" * 81, "Notes")

    assert not valid
    assert result == "ERR-VAL-002"
    assert "[ERR-VAL-002]" in message


@pytest.mark.parametrize(
    "raw_value",
    ["--", ";", "<script>", ">", "\x00", "'; DROP TABLE assessments; --"],
)
def test_validate_safe_text_blocks_disallowed_characters(raw_value):
    valid, result, message = validate_safe_text(raw_value, "Notes")

    assert not valid
    assert result == "ERR-SEC-002"
    assert "[ERR-SEC-002]" in message


def test_validate_safe_text_allows_empty_optional_values():
    valid, cleaned, message = validate_safe_text("  ", "Notes", required=False)

    assert valid
    assert cleaned == ""
    assert message == ""


@pytest.mark.parametrize(
    ("value", "expected"), [(0, 1), (1, 1), (5, 5), (6, 5)]
)
def test_trait_likert_values_stay_within_one_to_five(value, expected):
    profile = TraitProfile()

    profile.set(TRAIT_KEYS[0], value)

    assert 1 <= profile.values[TRAIT_KEYS[0]] <= 5
    assert profile.values[TRAIT_KEYS[0]] == expected


@pytest.mark.parametrize(
    ("value", "expected"), [(0, 1), (1, 1), (5, 5), (6, 5)]
)
def test_skill_likert_values_stay_within_one_to_five(value, expected):
    profile = SkillProfile()

    profile.set("synthetic-skill", value)

    assert 1 <= profile.values["synthetic-skill"] <= 5
    assert profile.values["synthetic-skill"] == expected
