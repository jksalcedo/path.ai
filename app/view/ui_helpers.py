from __future__ import annotations

"""Accessibility, input sanitization, dialog, and SRS-traceable feedback helpers (View layer)."""

import inspect
import re
try:
    import flet as ft
except ModuleNotFoundError:  # pragma: no cover - headless CI test collection
    ft = None  # type: ignore[assignment]

from app.utils.validators import format_srs_error, validate_safe_text
"""Accessibility, input sanitization, dialog, and SRS-traceable feedback helpers (View layer)."""

_DISALLOWED_PATTERN = re.compile(r"(--|;|<|>|\x00)")


def format_srs_error(error_code: str, message: str) -> str:
    """Format validation or security feedback with its traceable SRS error code."""
    return f"[{error_code}] {message}"


def validate_safe_text(
    raw_value: str,
    field_label: str,
    *,
    required: bool = True,
    max_length: int = 80,
) -> tuple[bool, str, str]:
    """Validate and sanitize text inputs against empty, oversized, or injection payloads.

    Returns:
        (is_valid, cleaned_value_or_error_code, user_message)
    """
    cleaned = (raw_value or "").strip()
    if required and not cleaned:
        return (
            False,
            "ERR-VAL-001",
            format_srs_error("ERR-VAL-001", f"{field_label} is required."),
        )
    if len(cleaned) > max_length:
        return (
            False,
            "ERR-VAL-002",
            format_srs_error(
                "ERR-VAL-002",
                f"{field_label} must be {max_length} characters or fewer.",
            ),
        )
    if _DISALLOWED_PATTERN.search(cleaned):
        return (
            False,
            "ERR-SEC-002",
            format_srs_error(
                "ERR-SEC-002",
                f"Blocked disallowed characters in {field_label} (security policy REQ-SEC-002).",
            ),
        )
    return True, cleaned, ""


def show_feedback_snack(
    page: ft.Page,
    message: str,
    *,
    action_label: str | None = None,
    on_action=None,
) -> None:
    """Display a SnackBar confirmation or error banner with an optional Undo action."""

    async def handle_action(e):
        if on_action is not None:
            res = on_action(e)
            if inspect.isawaitable(res):
                await res

    snack = ft.SnackBar(
        content=ft.Text(message),
        action=action_label,
        on_action=handle_action if action_label else None,
        duration=5000 if action_label else 3500,
    )
    if hasattr(page, "show_dialog"):
        page.show_dialog(snack)
    elif hasattr(page, "snack_bar"):
        page.snack_bar = snack
        snack.open = True
        page.update()
    else:
        page.overlay.append(snack)
        snack.open = True
        page.update()


def open_modal_dialog(page: ft.Page, dialog: ft.AlertDialog) -> None:
    """Open an AlertDialog across Flet desktop/mobile runtimes."""
    if hasattr(page, "show_dialog"):
        page.show_dialog(dialog)
    else:
        page.dialog = dialog
        dialog.open = True
        page.update()


def close_modal_dialog(page: ft.Page, dialog: ft.AlertDialog) -> None:
    """Close an open AlertDialog cleanly."""
    if hasattr(page, "pop_dialog"):
        page.pop_dialog()
    else:
        dialog.open = False
        page.update()


def wrap_accessible(control: ft.Control, label: str, *, is_button: bool = True) -> ft.Semantics:
    """Attach screen-reader semantics to custom interactive containers."""
    return ft.Semantics(
        label=label,
        button=is_button,
        content=control,
    )

def build_shared_metrics_strip(page: ft.Page, controller) -> ft.Container:
    """Live status strip displaying derived ViewModel metrics across views (ST1, ST5)."""
    from app.view.theme import palette

    colors = palette(page)
    metrics = getattr(controller, "summary_metrics", None)
    if not metrics:
        return ft.Container()

    sc = metrics["status_counts"]
    summary_line = (
        f"Saved Plans: {metrics['total_plans']} "
        f"(Draft {sc['Draft']} • Completed {sc['Completed']} • "
        f"Reviewed {sc['Reviewed']} • Archived {sc['Archived']}) • "
        f"Shortlisted: {metrics['total_shortlisted']}"
    )
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=12, vertical=8),
        border_radius=8,
        bgcolor=colors["info_bg"],
        border=ft.Border.all(1, colors["info_border"]),
        content=ft.Row(
            spacing=8,
            controls=[
                ft.Icon(ft.Icons.SYNC_ALT, size=16, color=colors["accent_text"]),
                ft.Text(summary_line, size=11, color=colors["accent_text"], expand=True),
            ],
        ),
    )