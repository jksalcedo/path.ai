"""Adaptive Light/Dark color helpers for Path.AI views (View layer only)."""

import flet as ft


def is_dark(page: ft.Page) -> bool:
    return page.theme_mode == ft.ThemeMode.DARK


def palette(page: ft.Page) -> dict[str, str]:
    """Return semantic surface, border, and text colors for the active theme."""
    if is_dark(page):
        return {
            "page_bg": ft.Colors.GREY_900,
            "header_bg": ft.Colors.BLUE_GREY_900,
            "card_subtle": ft.Colors.BLUE_GREY_900,
            "card_border": ft.Colors.BLUE_GREY_700,
            "info_bg": ft.Colors.INDIGO_900,
            "info_border": ft.Colors.BLUE_700,
            "warn_bg": ft.Colors.BROWN_900,
            "warn_border": ft.Colors.AMBER_700,
            "warn_text": ft.Colors.AMBER_200,
            "success_bg": ft.Colors.TEAL_900,
            "danger_bg": ft.Colors.RED_900,
            "accent_text": ft.Colors.BLUE_200,
            "muted_text": ft.Colors.GREY_400,
            "badge_neutral_bg": ft.Colors.GREY_800,
            "badge_neutral_text": ft.Colors.GREY_300,
        }

    return {
        "page_bg": ft.Colors.GREY_50,
        "header_bg": ft.Colors.WHITE,
        "card_subtle": ft.Colors.GREY_50,
        "card_border": ft.Colors.GREY_200,
        "info_bg": ft.Colors.BLUE_50,
        "info_border": ft.Colors.BLUE_200,
        "warn_bg": ft.Colors.AMBER_50,
        "warn_border": ft.Colors.AMBER_300,
        "warn_text": ft.Colors.AMBER_900,
        "success_bg": ft.Colors.GREEN_50,
        "danger_bg": ft.Colors.RED_50,
        "accent_text": ft.Colors.BLUE_800,
        "muted_text": ft.Colors.GREY_700,
        "badge_neutral_bg": ft.Colors.GREY_200,
        "badge_neutral_text": ft.Colors.GREY_700,
    }