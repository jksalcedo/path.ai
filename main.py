"""Path.AI Flet entry point and screen router (View layer)."""

import flet as ft

from app.controller.pathai_controller import PathAIController
from app.view.flet_storage_adapter import FletStorageAdapter
from app.view.intake_view import build_intake_view
from app.view.results_view import build_results_view
from app.view.theme import is_dark, palette
from app.view.welcome_view import build_welcome_view


async def main(page: ft.Page):
    page.title = "Path.AI — Camarines Sur Program Recommender"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(color_scheme_seed=ft.Colors.BLUE_800)
    page.dark_theme = ft.Theme(color_scheme_seed=ft.Colors.BLUE_400)
    page.padding = 0

    # Mobile-proportioned window dimensions for Windows desktop demo
    if hasattr(page, "window"):
        page.window.width = 430
        page.window.height = 820
    else:
        page.window_width = 430
        page.window_height = 820

    # Single controller instance backed by the device-local SQLite database
    controller = PathAIController(FletStorageAdapter())
    await controller.initialize()

    active_screen = {"name": "welcome", "results": []}

    theme_button = ft.IconButton(
        icon=ft.Icons.DARK_MODE_OUTLINED,
        tooltip="Switch to Dark Mode",
    )

    top_bar = ft.Container(
        padding=ft.Padding.symmetric(horizontal=18, vertical=6),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Row(
                    spacing=8,
                    controls=[
                        ft.Icon(ft.Icons.SCHOOL_ROUNDED, size=20, color=ft.Colors.BLUE_600),
                        ft.Text("Path.AI", size=16, weight=ft.FontWeight.BOLD),
                    ],
                ),
                theme_button,
            ],
        ),
    )

    screen_host = ft.Container(
        padding=18,
        expand=True,
    )

    def sync_theme_chrome():
        colors = palette(page)
        dark = is_dark(page)
        page.bgcolor = colors["page_bg"]
        top_bar.bgcolor = colors["header_bg"]
        top_bar.border = ft.Border.only(bottom=ft.BorderSide(1, colors["card_border"]))
        theme_button.icon = ft.Icons.LIGHT_MODE_OUTLINED if dark else ft.Icons.DARK_MODE_OUTLINED
        theme_button.tooltip = "Switch to Light Mode" if dark else "Switch to Dark Mode"

    def render_screen(view: ft.Control):
        sync_theme_chrome()
        screen_host.content = view
        page.update()

    async def show_welcome():
        active_screen["name"] = "welcome"
        render_screen(
            await build_welcome_view(
                page=page,
                controller=controller,
                on_start_new=start_new_intake,
                on_resume_intake=show_intake,
                on_view_results=show_results,
                on_home=show_welcome,
            )
        )

    async def start_new_intake(reset: bool = True):
        if reset:
            await controller.clear_my_data()
        await controller.set_step(1)
        show_intake()

    def show_intake():
        active_screen["name"] = "intake"
        render_screen(
            build_intake_view(
                page=page,
                controller=controller,
                on_results_ready=show_results,
                on_home=show_welcome,
            )
        )

    def show_results(results: list[dict]):
        active_screen["name"] = "results"
        active_screen["results"] = results
        render_screen(
            build_results_view(
                page=page,
                results=results,
                on_edit_answers=show_intake,
                on_home=show_welcome,
            )
        )

    async def toggle_theme(e):
        page.theme_mode = ft.ThemeMode.LIGHT if is_dark(page) else ft.ThemeMode.DARK
        if active_screen["name"] == "welcome":
            await show_welcome()
        elif active_screen["name"] == "intake":
            show_intake()
        else:
            show_results(active_screen["results"])

    theme_button.on_click = toggle_theme

    page.add(
        ft.SafeArea(
            expand=True,
            content=ft.Column(
                spacing=0,
                expand=True,
                controls=[
                    top_bar,
                    screen_host,
                ],
            ),
        )
    )

    await show_welcome()


if __name__ == "__main__":
    ft.run(main)