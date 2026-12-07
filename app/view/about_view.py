"""About view displaying app version, team roles, privacy guarantees, and credits."""

import flet as ft

from app.view.app_info import (
    APP_NAME,
    APP_TAGLINE,
    APP_VERSION,
    COURSE_INFO,
    INSTITUTION,
    TEAM_MEMBERS,
)
from app.view.theme import is_dark, palette


def build_about_view(page: ft.Page, on_home) -> ft.Container:
    colors = palette(page)
    dark = is_dark(page)
    body_text_color = ft.Colors.GREY_200 if dark else ft.Colors.GREY_900

    async def go_home(e):
        await on_home()

    team_cards: list[ft.Control] = []
    for member in TEAM_MEMBERS:
        team_cards.append(
            ft.Container(
                col={"xs": 12, "md": 6, "lg": 4},
                padding=14,
                border_radius=12,
                bgcolor=colors["header_bg"],
                border=ft.Border.all(1, colors["card_border"]),
                content=ft.Column(
                    spacing=4,
                    controls=[
                        ft.Text(
                            member["name"],
                            size=14,
                            weight=ft.FontWeight.BOLD,
                            color=body_text_color,
                        ),
                        ft.Text(
                            member["role"],
                            size=12,
                            weight=ft.FontWeight.W_600,
                            color=colors["accent_text"],
                        ),
                        ft.Text(
                            member["focus"],
                            size=12,
                            color=colors["muted_text"],
                        ),
                    ],
                ),
            )
        )

    info_cards = ft.ResponsiveRow(
        spacing=12,
        run_spacing=12,
        controls=[
            ft.Container(
                col={"xs": 12, "md": 6},
                padding=14,
                border_radius=12,
                bgcolor=colors["info_bg"],
                border=ft.Border.all(1, colors["info_border"]),
                content=ft.Column(
                    spacing=6,
                    controls=[
                        ft.Row(
                            spacing=8,
                            controls=[
                                ft.Icon(ft.Icons.PRIVACY_TIP_OUTLINED, color=colors["accent_text"]),
                                ft.Text(
                                    "Offline-First & Data Privacy",
                                    size=14,
                                    weight=ft.FontWeight.BOLD,
                                    color=colors["accent_text"],
                                ),
                            ],
                        ),
                        ft.Text(
                            "• Runs 100% offline with zero external API calls or tracking.\n"
                            "• Collects no real names, IDs, or contact details (RA 10173 compliant).\n"
                            "• Optional profile fields (strand, GWA band, gender) never affect scoring.",
                            size=12,
                            color=body_text_color,
                        ),
                    ],
                ),
            ),
            ft.Container(
                col={"xs": 12, "md": 6},
                padding=14,
                border_radius=12,
                bgcolor=colors["header_bg"],
                border=ft.Border.all(1, colors["card_border"]),
                content=ft.Column(
                    spacing=6,
                    controls=[
                        ft.Row(
                            spacing=8,
                            controls=[
                                ft.Icon(ft.Icons.INFO_OUTLINE, color=colors["accent_text"]),
                                ft.Text(
                                    "Credits, Stack & AI Disclosure",
                                    size=14,
                                    weight=ft.FontWeight.BOLD,
                                    color=body_text_color,
                                ),
                            ],
                        ),
                        ft.Text(
                            "• Built with Python 3.12 and Flet Material 3 UI components.\n"
                            "• Dataset covers 26 Camarines Sur HEIs across 13 academic clusters.\n"
                            "• AI assistance was used for UI refactoring and documentation review, verified by the team.",
                            size=12,
                            color=colors["muted_text"],
                        ),
                    ],
                ),
            ),
        ],
    )

    return ft.Container(
        expand=True,
        content=ft.Column(
            scroll=ft.ScrollMode.AUTO,
            expand=True,
            spacing=14,
            controls=[
                ft.Container(
                    padding=16,
                    border_radius=12,
                    bgcolor=colors["header_bg"],
                    border=ft.Border.all(1, colors["card_border"]),
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Column(
                                spacing=4,
                                expand=True,
                                controls=[
                                    ft.Text(APP_NAME, size=22, weight=ft.FontWeight.BOLD),
                                    ft.Text(APP_TAGLINE, size=13, color=colors["accent_text"]),
                                    ft.Text(f"{COURSE_INFO} • {INSTITUTION}", size=11, color=colors["muted_text"]),
                                ],
                            ),
                            ft.Container(
                                padding=ft.Padding.symmetric(horizontal=12, vertical=6),
                                border_radius=14,
                                bgcolor=ft.Colors.BLUE_700,
                                content=ft.Text(
                                    f"v{APP_VERSION}",
                                    size=12,
                                    weight=ft.FontWeight.BOLD,
                                    color=ft.Colors.WHITE,
                                ),
                            ),
                        ],
                    ),
                ),
                ft.Text("Project Team", size=16, weight=ft.FontWeight.BOLD),
                ft.ResponsiveRow(spacing=12, run_spacing=12, controls=team_cards),
                info_cards,
                ft.Row(
                    alignment=ft.MainAxisAlignment.END,
                    controls=[
                        ft.FilledButton("Back to Home", icon=ft.Icons.HOME_OUTLINED, on_click=go_home),
                    ],
                ),
            ],
        ),
    )