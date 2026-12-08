"""Welcome, privacy notice, and session resume/clear view."""

import inspect

import flet as ft

from app.view.theme import is_dark, palette


async def build_welcome_view(
    page: ft.Page,
    controller,
    on_start_new,
    on_resume_intake,
    on_view_results,
    on_home,
) -> ft.Container:
    has_saved = await controller.has_saved()
    saved_results = await controller.last_results()

    colors = palette(page)
    dark = is_dark(page)
    body_text_color = ft.Colors.GREY_200 if dark else ft.Colors.GREY_900

    # Fetch 13 academic clusters safely (supports sync or async controller methods)
    raw_colleges = controller.college_catalog() if hasattr(controller, "college_catalog") else []
    colleges = await raw_colleges if inspect.isawaitable(raw_colleges) else list(raw_colleges)

    step_pills = ft.Row(
        wrap=True,
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=6,
        controls=[
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                border_radius=12,
                bgcolor=colors["card_subtle"],
                border=ft.Border.all(1, colors["card_border"]),
                content=ft.Text(label, size=11, weight=ft.FontWeight.W_600, color=colors["muted_text"]),
            )
            for label in ["1. Preferences", "2. 18-Item Traits", "3. Follow-up"]
        ],
    )

    controls: list[ft.Control] = [
        ft.Icon(
            ft.Icons.SCHOOL_ROUNDED,
            size=48,
            color=ft.Colors.BLUE_400 if dark else ft.Colors.BLUE_700,
        ),
        ft.Text(
            "Path.AI",
            size=28,
            weight=ft.FontWeight.BOLD,
        ),
        ft.Text(
            "Helping students find a college path that fits them",
            size=14,
            weight=ft.FontWeight.W_600,
            color=colors["accent_text"],
            text_align=ft.TextAlign.CENTER,
        ),
        ft.Text(
            "College Program & HEI Recommender for Camarines Sur",
            size=13,
            color=colors["muted_text"],
            text_align=ft.TextAlign.CENTER,
        ),
        step_pills,
    ]

    # --- 30-Day Inactivity Auto-Purge Notice ---
    if getattr(controller, "auto_purged", False):
        controls.append(
            ft.Container(
                padding=12,
                border_radius=8,
                bgcolor=colors["warn_bg"],
                border=ft.Border.all(1, colors["warn_border"]),
                content=ft.Row(
                    spacing=10,
                    controls=[
                        ft.Icon(ft.Icons.INFO_OUTLINE, color=colors["warn_text"]),
                        ft.Text(
                            "Your previous session was automatically deleted after 30 days of inactivity.",
                            size=12,
                            color=colors["warn_text"],
                            expand=True,
                        ),
                    ],
                ),
            )
        )

    # --- Offline & Privacy Notice Card ---
    controls.append(
        ft.Container(
            padding=14,
            border_radius=10,
            bgcolor=colors["info_bg"],
            border=ft.Border.all(1, colors["info_border"]),
            content=ft.Column(
                spacing=6,
                controls=[
                    ft.Row(
                        spacing=8,
                        controls=[
                            ft.Icon(
                                ft.Icons.PRIVACY_TIP_OUTLINED,
                                color=ft.Colors.BLUE_300 if dark else ft.Colors.BLUE_700,
                            ),
                            ft.Text(
                                "100% Offline & Private",
                                weight=ft.FontWeight.BOLD,
                                size=14,
                                color=colors["accent_text"],
                            ),
                        ],
                    ),
                    ft.Text(
                        "• No account, login, name, or contact details required.\n"
                        "• All answers and recommendations stay strictly on this device.\n"
                        "• Data auto-deletes after 30 days of inactivity or whenever you clear it.",
                        size=12,
                        color=body_text_color,
                    ),
                ],
            ),
        )
    )

    # --- Collapsible Covered Academic Fields Card ---
    if colleges:
        fields_expanded = {"value": False}
        chevron_icon = ft.Icon(ft.Icons.EXPAND_MORE, color=colors["muted_text"])

        cluster_rows = [
            ft.Row(
                spacing=8,
                controls=[
                    ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, size=14, color=colors["accent_text"]),
                    ft.Text(col.get("name", ""), size=12, color=body_text_color, expand=True),
                ],
            )
            for col in colleges
        ]

        fields_body = ft.Container(
            visible=False,
            padding=ft.Padding.only(left=14, right=14, bottom=12),
            content=ft.Column(spacing=6, controls=cluster_rows),
        )

        def toggle_fields(e):
            fields_expanded["value"] = not fields_expanded["value"]
            fields_body.visible = fields_expanded["value"]
            chevron_icon.name = ft.Icons.EXPAND_LESS if fields_expanded["value"] else ft.Icons.EXPAND_MORE
            page.update()

        fields_header = ft.Container(
            padding=12,
            ink=True,
            on_click=toggle_fields,
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Column(
                        spacing=2,
                        expand=True,
                        controls=[
                            ft.Text(
                                f"Explore Covered Academic Fields ({len(colleges)})",
                                size=13,
                                weight=ft.FontWeight.W_600,
                                color=body_text_color,
                            ),
                            ft.Text(
                                "Tap to view clusters across 26 Camarines Sur HEIs",
                                size=11,
                                color=colors["muted_text"],
                            ),
                        ],
                    ),
                    chevron_icon,
                ],
            ),
        )

        controls.append(
            ft.Container(
                border_radius=10,
                bgcolor=colors["card_subtle"],
                border=ft.Border.all(1, colors["card_border"]),
                content=ft.Column(spacing=0, controls=[fields_header, fields_body]),
            )
        )

    # --- Prototype / Unverified Data Disclaimer (§11.7) ---
    controls.append(
        ft.Container(
            padding=10,
            border_radius=8,
            bgcolor=colors["card_subtle"],
            border=ft.Border.all(1, colors["card_border"]),
            content=ft.Row(
                spacing=8,
                controls=[
                    ft.Icon(ft.Icons.SCIENCE_OUTLINED, size=18, color=colors["muted_text"]),
                    ft.Text(
                        "Prototype notice: Covers 26 Camarines Sur HEIs and 87 programs using draft rubric weights pending expert validation.",
                        size=11,
                        color=colors["muted_text"],
                        expand=True,
                    ),
                ],
            ),
        )
    )

    # --- Clear My Data Confirmation Dialog ---
    def confirm_clear_data(e):
        def close_confirm_dialog():
            if hasattr(page, "pop_dialog"):
                page.pop_dialog()
            else:
                confirm_dialog.open = False
                page.update()

        async def perform_clear(ev):
            close_confirm_dialog()
            await controller.clear_my_data()
            snack_bar = ft.SnackBar(ft.Text("All saved intake data and results have been cleared."))
            if hasattr(page, "show_dialog"):
                page.show_dialog(snack_bar)
            elif hasattr(page, "snack_bar"):
                page.snack_bar = snack_bar
                snack_bar.open = True
                page.update()
            else:
                page.overlay.append(snack_bar)
                page.update()
            await on_home()

        confirm_dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Clear My Data?"),
            content=ft.Text(
                "This will permanently delete your saved answers and recent program recommendations from this device."
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda ev: close_confirm_dialog()),
                ft.FilledButton(
                    "Delete Data",
                    bgcolor=ft.Colors.RED_600,
                    color=ft.Colors.WHITE,
                    on_click=perform_clear,
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        if hasattr(page, "show_dialog"):
            page.show_dialog(confirm_dialog)
        else:
            page.dialog = confirm_dialog
            confirm_dialog.open = True
            page.update()

    # --- Action Buttons ---
    action_buttons: list[ft.Control] = []

    def resume_intake(e):
        on_resume_intake()

    def view_results(e):
        on_view_results(saved_results)

    async def start_fresh(e):
        await on_start_new(reset=True)

    async def start_assessment(e):
        await on_start_new(reset=False)

    if has_saved:
        action_buttons.append(
            ft.FilledButton(
                "Resume Saved Intake",
                icon=ft.Icons.PLAY_ARROW_ROUNDED,
                width=280,
                on_click=resume_intake,
            )
        )
        if saved_results:
            action_buttons.append(
                ft.OutlinedButton(
                    "View Last Recommendations",
                    icon=ft.Icons.LIST_ALT_ROUNDED,
                    width=280,
                    on_click=view_results,
                )
            )
        action_buttons.append(
            ft.OutlinedButton(
                "Start Fresh Assessment",
                icon=ft.Icons.REFRESH_ROUNDED,
                width=280,
                on_click=start_fresh,
            )
        )
        action_buttons.append(
            ft.TextButton(
                "Clear My Data",
                icon=ft.Icons.DELETE_OUTLINE,
                style=ft.ButtonStyle(color=ft.Colors.RED_300 if dark else ft.Colors.RED_600),
                on_click=confirm_clear_data,
            )
        )
    else:
        action_buttons.append(
            ft.FilledButton(
                "Start Assessment",
                icon=ft.Icons.ARROW_FORWARD_ROUNDED,
                width=280,
                on_click=start_assessment,
            )
        )

    controls.append(
        ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=10,
            controls=action_buttons,
        )
    )

    return ft.Container(
        expand=True,
        padding=8,
        content=ft.Column(
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=14,
            controls=controls,
        ),
    )