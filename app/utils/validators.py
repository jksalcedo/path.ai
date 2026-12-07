"""Framework-agnostic input validation and SRS error formatting helpers."""

import re

_DISALLOWED_CHARS_RE = re.compile(r"(--|;|<|>|'|\x00)")


def format_srs_error(code: str, message: str) -> str:
    """Format an error message with its SRS error identifier."""
    return f"[{code}] {message}"


def validate_safe_text(
    raw_value: str,
    field_label: str,
    *,
    required: bool = True,
    max_length: int = 80,
) -> tuple[bool, str, str]:
    """Validate and sanitize user text input against length and injection rules.

    Returns:
        (True, cleaned_text, "") when valid, or
        (False, error_code, "[ERR-...] descriptive message") when invalid.
    """
    cleaned = (raw_value or "").strip()

    if not cleaned:
        if required:
            code = "ERR-VAL-001"
            return False, code, format_srs_error(code, f"{field_label} is required.")
        return True, "", ""

    if len(cleaned) > max_length:
        code = "ERR-VAL-002"
        return (
            False,
            code,
            format_srs_error(code, f"{field_label} must be {max_length} characters or fewer."),
        )

    if _DISALLOWED_CHARS_RE.search(cleaned):
        code = "ERR-SEC-002"
        return (
            False,
            code,
            format_srs_error(code, f"{field_label} contains disallowed characters."),
        )

    return True, cleaned, ""