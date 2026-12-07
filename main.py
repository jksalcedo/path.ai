"""Path.AI Flet entry point, responsive navigation shell, and screen router (View layer)."""

import logging
import os
from pathlib import Path
import tempfile

import flet as ft

from app.controller.pathai_controller import PathAIController
from app.view.about_view import build_about_view
from app.view.app_info import APP_NAME, APP_TAGLINE, APP_VERSION
from app.view.intake_view import build_intake_view
from app.view.results_view import build_results_view
from app.view.saved_plans_view import build_saved_plans_view
from app.view.summary_view import build_summary_view
from app.view.theme import is_dark, palette
from app.view.ui_helpers import show_feedback_snack
from app.view.welcome_view import build_welcome_view

DESKTOP_BREAKPOINT = 768
from app.model.storage_repository import SQLiteStorageRepository


def resolve_db_path() -> Path:
    """Place pathai.db inside FLET_APP_STORAGE_DATA or the OS user data directory (R5)."""
    storage_dir = os.getenv("FLET_APP_STORAGE_DATA")
    if storage_dir:
        base = Path(storage_dir)
    elif os.name == "nt" and os.getenv("APPDATA"):
        base = Path(os.environ["APPDATA"]) / "PathAI"
    else:
        base = Path.home() / ".local" / "share" / "pathai"
    base.mkdir(parents=True, exist_ok=True)
    return base / "pathai.db"

def configure_file_logging() -> logging.Logger:
    """Configure file logging inside the user/app data directory (never beside source code)."""
    storage_dir = os.getenv("FLET_APP_STORAGE_DATA")
    if storage_dir:
        log_dir = Path(storage_dir)
    else:
        log_dir = Path(tempfile.gettempdir()) / "pathai_logs"

    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "pathai.log"

    logger = logging.getLogger("pathai")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(log_file, encoding="utf-8")
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger


logger = configure_file_logging()


async def main(page: ft.Page):
    page.title = f"{APP_NAME} — {APP_TAGLINE}"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(color_scheme_seed=ft.Colors.BLUE_800)
    page.dark_theme = ft.Theme(color_scheme_seed=ft.Colors.BLUE_400)
    page.padding = 0

    # Mobile-proportioned default window (resize to 360px or 1280px to test responsive layout)
    if hasattr(page, "window"):
        page.window.width = 430
        page.window.height = 820
    else:
        page.window_width = 430
        page.window_height = 820

    controller = PathAIController(SQLiteStorageRepository(resolve_db_path()))
    await controller.initialize()

    active_screen = {"name": "welcome", "index": 0, "results": []}

    def current_viewport_width() -> float:
        w = getattr(page, "width", None)
        if w:
            return float(w)
        if hasattr(page, "window") and getattr(page.window, "width", None):
            return float(page.window.width)
        return 430.0

    about_header_btn = ft.IconButton(
        icon=ft.Icons.INFO_OUTLINE,
        tooltip=f"About {APP_NAME} v{APP_VERSION} (Alt+6)",
    )

    theme_button = ft.IconButton(
        icon=ft.Icons.DARK_MODE_OUTLINED,
        tooltip="Switch to Dark Mode (Alt+T)",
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
                        ft.Text(APP_NAME, size=16, weight=ft.FontWeight.BOLD),
                        ft.Text(f"v{APP_VERSION}", size=11, color=ft.Colors.GREY_500),
                    ],
                ),
                ft.Row(
                    spacing=2,
                    controls=[
                        about_header_btn,
                        theme_button,
                    ],
                ),
            ],
        ),
    )

    screen_host = ft.Container(
        padding=16,
        expand=True,
    )

    async def on_nav_select(e):
        idx = int(e.control.selected_index)
        try:
            if idx == 0:
                await show_welcome()
            elif idx == 1:
                show_intake()
            elif idx == 2:
                cached = active_screen["results"] or await controller.last_results()
                show_results(cached)
            elif idx == 3:
                await show_saved_plans()
            elif idx == 4:
                await show_summary()
        except Exception as exc:
            logger.exception("Navigation failure on index %s: %s", idx, exc)
            show_feedback_snack(page, "Unable to open that screen right now. Please try again.")

    nav_bar = ft.NavigationBar(
        selected_index=0,
        on_change=on_nav_select,
        destinations=[
            ft.NavigationBarDestination(
                icon=ft.Icons.HOME_OUTLINED,
                selected_icon=ft.Icons.HOME,
                label="Home",
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.EDIT_NOTE_OUTLINED,
                selected_icon=ft.Icons.EDIT_NOTE,
                label="Intake",
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.SCHOOL_OUTLINED,
                selected_icon=ft.Icons.SCHOOL,
                label="Results",
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.BOOKMARKS_OUTLINED,
                selected_icon=ft.Icons.BOOKMARKS,
                label="Saved",
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.TABLE_CHART_OUTLINED,
                selected_icon=ft.Icons.TABLE_CHART,
                label="Summary",
            ),
        ],
    )

    nav_rail = ft.NavigationRail(
        selected_index=0,
        label_type=ft.NavigationRailLabelType.ALL,
        min_width=84,
        on_change=on_nav_select,
        destinations=[
            ft.NavigationRailDestination(
                icon=ft.Icons.HOME_OUTLINED,
                selected_icon=ft.Icons.HOME,
                label="Home",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.EDIT_NOTE_OUTLINED,
                selected_icon=ft.Icons.EDIT_NOTE,
                label="Intake",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.SCHOOL_OUTLINED,
                selected_icon=ft.Icons.SCHOOL,
                label="Results",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.BOOKMARKS_OUTLINED,
                selected_icon=ft.Icons.BOOKMARKS,
                label="Saved",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.TABLE_CHART_OUTLINED,
                selected_icon=ft.Icons.TABLE_CHART,
                label="Summary",
            ),
        ],
    )

    rail_wrapper = ft.Container(
        visible=False,
        content=nav_rail,
    )

    def sync_responsive_and_theme():
        colors = palette(page)
        dark = is_dark(page)
        wide = current_viewport_width() >= DESKTOP_BREAKPOINT

        page.bgcolor = colors["page_bg"]
        top_bar.bgcolor = colors["header_bg"]
        top_bar.border = ft.Border.only(bottom=ft.BorderSide(1, colors["card_border"]))
        theme_button.icon = ft.Icons.LIGHT_MODE_OUTLINED if dark else ft.Icons.DARK_MODE_OUTLINED
        theme_button.tooltip = "Switch to Light Mode (Alt+T)" if dark else "Switch to Dark Mode (Alt+T)"

        nav_idx = min(active_screen["index"], 4)
        nav_bar.selected_index = nav_idx
        nav_rail.selected_index = nav_idx
        nav_bar.visible = not wide
        rail_wrapper.visible = wide
        rail_wrapper.border = ft.Border.only(right=ft.BorderSide(1, colors["card_border"]))

    def render_screen(view: ft.Control):
        sync_responsive_and_theme()
        screen_host.content = view
        page.update()

    async def show_welcome():
        active_screen["name"] = "welcome"
        active_screen["index"] = 0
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
        try:
            if reset:
                await controller.clear_my_data()
            await controller.set_step(1)
            show_intake()
        except Exception as exc:
            logger.exception("Failed starting intake: %s", exc)
            show_feedback_snack(page, "Could not start a new session. Please try again.")

    def show_intake():
        active_screen["name"] = "intake"
        active_screen["index"] = 1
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
        active_screen["index"] = 2
        active_screen["results"] = results
        render_screen(
            build_results_view(
                page=page,
                results=results,
                on_edit_answers=show_intake,
                on_home=show_welcome,
                on_view_summary=show_summary,
                controller=controller,
                logger=logger,
                on_view_saved=show_saved_plans,
            )
        )

    async def show_saved_plans():
        active_screen["name"] = "saved"
        active_screen["index"] = 3
        render_screen(
            await build_saved_plans_view(
                page=page,
                controller=controller,
                logger=logger,
                on_go_intake=show_intake,
            )
        )

    async def show_summary():
        active_screen["name"] = "summary"
        active_screen["index"] = 4
        render_screen(
            await build_summary_view(
                page=page,
                controller=controller,
                on_go_intake=show_intake,
                on_view_results=show_results,
            )
        )

    def show_about(e=None):
        active_screen["name"] = "about"
        active_screen["index"] = 0
        render_screen(
            build_about_view(
                page=page,
                on_home=show_welcome,
            )
        )

    async def toggle_theme(e=None):
        try:
            page.theme_mode = ft.ThemeMode.LIGHT if is_dark(page) else ft.ThemeMode.DARK
            if active_screen["name"] == "welcome":
                await show_welcome()
            elif active_screen["name"] == "intake":
                show_intake()
            elif active_screen["name"] == "results":
                show_results(active_screen["results"])
            elif active_screen["name"] == "saved":
                await show_saved_plans()
            elif active_screen["name"] == "summary":
                await show_summary()
            else:
                show_about()
        except Exception as exc:
            logger.exception("Theme toggle failure on screen '%s': %s", active_screen["name"], exc)
            show_feedback_snack(page, "Unable to switch theme on this screen right now.")

    async def handle_keyboard(e: ft.KeyboardEvent):
        if not e.alt:
            return
        key = (e.key or "").upper()
        try:
            if key == "1":
                await show_welcome()
            elif key == "2":
                show_intake()
            elif key == "3":
                cached = active_screen["results"] or await controller.last_results()
                show_results(cached)
            elif key == "4":
                await show_saved_plans()
            elif key == "5":
                await show_summary()
            elif key == "6":
                show_about()
            elif key == "T":
                await toggle_theme()
        except Exception as exc:
            logger.exception("Keyboard navigation error on key %s: %s", key, exc)

    def handle_resize(e):
        sync_responsive_and_theme()
        page.update()

    about_header_btn.on_click = show_about
    theme_button.on_click = toggle_theme
    page.on_keyboard_event = handle_keyboard
    if hasattr(page, "on_resized"):
        page.on_resized = handle_resize
    if hasattr(page, "on_resize"):
        page.on_resize = handle_resize

    page.add(
        ft.SafeArea(
            expand=True,
            content=ft.Column(
                spacing=0,
                expand=True,
                controls=[
                    top_bar,
                    ft.Row(
                        spacing=0,
                        expand=True,
                        controls=[
                            rail_wrapper,
                            screen_host,
                        ],
                    ),
                    nav_bar,
                ],
            ),
        )
    )

    await show_welcome()


if __name__ == "__main__":
    ft.run(main)