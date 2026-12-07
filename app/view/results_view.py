"""Recommendation results view displaying top-3 degree matches and campus offerings."""

from datetime import datetime
import inspect
import flet as ft

from app.view.saved_plans_view import _get_fallback_bucket
from app.view.theme import is_dark, palette
from app.view.ui_helpers import (
    close_modal_dialog,
    format_srs_error,
    open_modal_dialog,
    show_feedback_snack,
    validate_safe_text,
)


def build_results_view(
    page: ft.Page,
    results: list[dict],
    on_edit_answers,
    on_home,
    on_view_summary=None,
    controller=None,
    logger=None,
    on_view_saved=None,
) -> ft.Container:
    colors = palette(page)
    dark = is_dark(page)
    body_text_color = ft.Colors.GREY_200 if dark else ft.Colors.GREY_900

    active_filter = {"value": "all"}  # "all" | "tuition_free" | "scholarships"

    scroll_host = ft.Column(
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=12,
    )

    def edit_answers(e):
        on_edit_answers()

    async def go_home(e):
        await on_home()

    async def go_summary(e):
        if on_view_summary:
            await on_view_summary()

    def open_save_shortlist_dialog(e):
        if not results or controller is None:
            show_feedback_snack(page, "Complete an intake assessment first before saving.")
            return

        prefs = controller.answers().get("preferences", {})
        alias_field = ft.TextField(
            label="Synthetic Student Alias *",
            hint_text="e.g., Student C - STEM",
            autofocus=True,
        )
        notes_field = ft.TextField(
            label="Shortlist Notes (Optional)",
            hint_text="e.g., Top 3 programs from December session",
            multiline=True,
            min_lines=2,
            max_lines=3,
        )
        error_banner = ft.Text("", size=12, color=ft.Colors.RED_400 if dark else ft.Colors.RED_700, visible=False)

        async def handle_save_results(ev):
            ok_alias, clean_alias, err_alias = validate_safe_text(
                alias_field.value or "",
                "Student Alias",
                required=True,
                max_length=60,
            )
            if not ok_alias:
                if logger:
                    logger.warning("Validation blocked save_shortlist: %s", err_alias)
                error_banner.value = err_alias
                error_banner.visible = True
                page.update()
                return

            ok_notes, clean_notes, err_notes = validate_safe_text(
                notes_field.value or "",
                "Shortlist Notes",
                required=False,
                max_length=160,
            )
            if not ok_notes:
                if logger:
                    logger.warning("Security/validation blocked save_shortlist notes: %s", err_notes)
                error_banner.value = err_notes
                error_banner.visible = True
                page.update()
                return

            try:
                if hasattr(controller, "save_assessment_with_results"):
                    res = controller.save_assessment_with_results(
                        student_alias=clean_alias,
                        notes=clean_notes,
                        results=results,
                    )
                    if inspect.isawaitable(res):
                        await res
                else:
                    bucket = _get_fallback_bucket(controller)
                    new_id = bucket["next_id"]
                    bucket["next_id"] += 1
                    child_items: list[dict] = []
                    for item in results:
                        deg = item.get("degree") or item.get("program", {})
                        col = item.get("college", {})
                        raw_heis = item.get("heis")
                        if raw_heis is None:
                            raw_heis = item.get("offerings", [])
                        first_hei = raw_heis[0] if raw_heis else {}
                        hei_obj = first_hei.get("hei", first_hei)
                        child_items.append(
                            {
                                "id": bucket["next_item_id"],
                                "assessment_id": new_id,
                                "degree_name": deg.get("name", "Program"),
                                "college_name": col.get("name", ""),
                                "hei_name": hei_obj.get("name") or first_hei.get("name") or "Camarines Sur HEI",
                                "campus": first_hei.get("campus") or hei_obj.get("municipality") or "",
                                "match_pct": int(item.get("match_pct", 0)),
                                "notes": "",
                            }
                        )
                        bucket["next_item_id"] += 1

                    bucket["assessments"].insert(
                        0,
                        {
                            "id": new_id,
                            "student_alias": clean_alias,
                            "preferred_municipality": prefs.get("location") or "Any",
                            "prefers_tuition_free": bool(prefs.get("prefers_tuition_free", False)),
                            "status": "Completed",
                            "notes": clean_notes,
                            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                            "items": child_items,
                        },
                    )

                close_modal_dialog(page, dialog)
                show_feedback_snack(
                    page,
                    f"Saved '{clean_alias}' with {len(results)} recommended programs.",
                    action_label="View Saved" if on_view_saved else None,
                    on_action=(lambda _e: on_view_saved()) if on_view_saved else None,
                )
            except Exception as exc:
                if logger:
                    logger.exception("Failed saving shortlist: %s", exc)
                error_banner.value = format_srs_error("ERR-DB-500", "Could not save shortlist right now.")
                error_banner.visible = True
                page.update()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Save Recommendations to Shortlist"),
            content=ft.Column(
                tight=True,
                spacing=10,
                width=360,
                controls=[alias_field, notes_field, error_banner],
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda ev: close_modal_dialog(page, dialog)),
                ft.FilledButton("Save Shortlist", icon=ft.Icons.BOOKMARK_ADD_OUTLINED, on_click=handle_save_results),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        open_modal_dialog(page, dialog)

    def filter_offerings(offerings: list[dict], mode: str) -> list[dict]:
        if mode == "tuition_free":
            filtered = []
            for off in offerings:
                hei = off.get("hei", off)
                requires_tuition = off.get("requires_tuition", hei.get("requires_tuition", True))
                if not requires_tuition:
                    filtered.append(off)
            return filtered
        if mode == "scholarships":
            filtered = []
            for off in offerings:
                hei = off.get("hei", off)
                scholarships = off.get("scholarships", hei.get("scholarships", False))
                if bool(scholarships):
                    filtered.append(off)
            return filtered
        return list(offerings)

    def build_filter_bar() -> ft.Row:
        options = [
            ("all", "All Campuses"),
            ("tuition_free", "Tuition-Free (RA 10931)"),
            ("scholarships", "Scholarships"),
        ]
        pills: list[ft.Control] = []
        for key, label in options:
            selected = active_filter["value"] == key
            bg = ft.Colors.BLUE_700 if selected else colors["card_subtle"]
            fg = ft.Colors.WHITE if selected else colors["muted_text"]
            border_c = ft.Colors.BLUE_700 if selected else colors["card_border"]

            def make_filter_handler(chosen_key: str):
                def on_pick(e):
                    if active_filter["value"] != chosen_key:
                        active_filter["value"] = chosen_key
                        render_results()

                return on_pick

            pills.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                    border_radius=16,
                    bgcolor=bg,
                    border=ft.Border.all(1, border_c),
                    ink=True,
                    on_click=make_filter_handler(key),
                    content=ft.Text(
                        label,
                        size=11,
                        weight=ft.FontWeight.BOLD if selected else ft.FontWeight.W_600,
                        color=fg,
                    ),
                )
            )
        return ft.Row(wrap=True, spacing=6, controls=pills)

    def build_offering_card(offering: dict) -> ft.Container:
        hei = offering.get("hei", offering)
        hei_name = hei.get("name") or offering.get("name") or "Unknown HEI"
        campus = (
            offering.get("campus")
            or hei.get("campus")
            or hei.get("municipality")
            or offering.get("municipality")
            or ""
        )
        title_line = f"{hei_name} — {campus}" if campus else hei_name

        hei_type = hei.get("type") or offering.get("type", "N/A")
        requires_tuition = offering.get("requires_tuition", hei.get("requires_tuition", True))
        scholarships = offering.get("scholarships", hei.get("scholarships", False))
        tuition_note = offering.get("tuition_note") or hei.get("tuition_note", "")

        tuition_label = (
            "Tuition-free (RA 10931)"
            if not requires_tuition
            else "Tuition required"
        )
        scholarship_tag = " • Scholarships available" if scholarships else ""

        offering_controls: list[ft.Control] = [
            ft.Text(
                title_line,
                weight=ft.FontWeight.W_600,
                size=13,
                color=body_text_color,
            ),
            ft.Text(
                f"{hei_type} • {tuition_label}{scholarship_tag}",
                size=11,
                color=colors["accent_text"] if not requires_tuition else colors["muted_text"],
            ),
        ]
        if tuition_note:
            offering_controls.append(
                ft.Text(
                    tuition_note,
                    size=11,
                    color=colors["muted_text"],
                )
            )

        return ft.Container(
            padding=10,
            border_radius=8,
            bgcolor=colors["card_subtle"],
            border=ft.Border.all(1, colors["card_border"]),
            content=ft.Column(spacing=2, controls=offering_controls),
        )

    def render_results():
        header_row = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text("Top Recommended Programs", size=20, weight=ft.FontWeight.BOLD, expand=True),
                ft.FilledButton(
                    "Save Shortlist",
                    icon=ft.Icons.BOOKMARK_ADD_OUTLINED,
                    on_click=open_save_shortlist_dialog,
                )
                if results
                else ft.Container(),
            ],
        )

        controls: list[ft.Control] = [
            ft.Container(height=2),
            header_row,
            ft.Text(
                "Ranked by your academic field fit and Camarines Sur school preferences.",
                size=12,
                color=colors["muted_text"],
            ),
            ft.Container(
                padding=10,
                border_radius=8,
                bgcolor=colors["warn_bg"],
                border=ft.Border.all(1, colors["warn_border"]),
                content=ft.Row(
                    spacing=8,
                    controls=[
                        ft.Icon(ft.Icons.SCIENCE_OUTLINED, size=18, color=colors["warn_text"]),
                        ft.Text(
                            "Prototype notice: Covers 26 Camarines Sur HEIs using draft rubric weights pending expert validation.",
                            size=11,
                            color=colors["warn_text"],
                            expand=True,
                        ),
                    ],
                ),
            ),
        ]

        if not results:
            controls.append(
                ft.Container(
                    padding=16,
                    border_radius=10,
                    bgcolor=colors["card_subtle"],
                    border=ft.Border.all(1, colors["card_border"]),
                    content=ft.Text(
                        "No program recommendations available yet. Complete the intake form first.",
                        size=13,
                        color=body_text_color,
                    ),
                )
            )
        else:
            controls.append(build_filter_bar())
            responsive_cards: list[ft.Control] = []

            for idx, item in enumerate(results, start=1):
                degree = item.get("degree") or item.get("program", {})
                college = item.get("college", {})
                match_pct = int(item.get("match_pct", 0))
                fit_basis = item.get("fit_basis", "traits")
                badges = item.get("badges", [])
                rationale = item.get("rationale", "")
                raw_offerings = item.get("heis")
                if raw_offerings is None:
                    raw_offerings = item.get("offerings", [])

                filtered_offerings = filter_offerings(raw_offerings, active_filter["value"])

                basis_caption = (
                    "Based on your skills"
                    if fit_basis == "skills"
                    else "Based on your interests"
                )

                college_name = college.get("name", "")
                college_chip = (
                    ft.Chip(
                        label=ft.Text(
                            college_name,
                            size=11,
                            weight=ft.FontWeight.W_600,
                            color=colors["accent_text"],
                        ),
                        bgcolor=colors["info_bg"],
                    )
                    if college_name
                    else ft.Container()
                )

                badge_text_color = ft.Colors.GREEN_200 if dark else ft.Colors.GREEN_900
                badge_chips = [
                    ft.Chip(
                        label=ft.Text(badge, size=11, color=badge_text_color),
                        bgcolor=colors["success_bg"],
                    )
                    for badge in badges
                ]

                offering_section_controls: list[ft.Control] = []
                if not raw_offerings:
                    offering_section_controls.append(
                        ft.Text(
                            "No matching campus offerings listed in the current dataset.",
                            size=12,
                            italic=True,
                            color=colors["muted_text"],
                        )
                    )
                elif not filtered_offerings:
                    offering_section_controls.append(
                        ft.Text(
                            "No campuses match the selected filter for this program.",
                            size=12,
                            italic=True,
                            color=colors["muted_text"],
                        )
                    )
                else:
                    primary_cards = [build_offering_card(off) for off in filtered_offerings[:2]]
                    offering_section_controls.extend(primary_cards)

                    extra_offerings = filtered_offerings[2:]
                    if extra_offerings:
                        extra_count = len(extra_offerings)
                        campus_word = "campus" if extra_count == 1 else "campuses"
                        drawer_open = {"value": False}
                        toggle_text = ft.Text(
                            f"Show {extra_count} more {campus_word}",
                            size=12,
                            weight=ft.FontWeight.W_600,
                            color=colors["accent_text"],
                        )
                        toggle_icon = ft.Icon(
                            ft.Icons.EXPAND_MORE,
                            size=18,
                            color=colors["accent_text"],
                        )
                        extra_box = ft.Container(
                            visible=False,
                            content=ft.Column(
                                spacing=6,
                                controls=[build_offering_card(off) for off in extra_offerings],
                            ),
                        )

                        def make_drawer_handler(
                            state: dict,
                            box: ft.Container,
                            lbl: ft.Text,
                            ico: ft.Icon,
                            count: int,
                            noun: str,
                        ):
                            def on_toggle(e):
                                state["value"] = not state["value"]
                                box.visible = state["value"]
                                lbl.value = (
                                    f"Hide extra {noun}"
                                    if state["value"]
                                    else f"Show {count} more {noun}"
                                )
                                ico.name = (
                                    ft.Icons.EXPAND_LESS
                                    if state["value"]
                                    else ft.Icons.EXPAND_MORE
                                )
                                page.update()

                            return on_toggle

                        toggle_btn = ft.Container(
                            padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                            border_radius=8,
                            bgcolor=colors["info_bg"],
                            border=ft.Border.all(1, colors["info_border"]),
                            ink=True,
                            on_click=make_drawer_handler(
                                drawer_open,
                                extra_box,
                                toggle_text,
                                toggle_icon,
                                extra_count,
                                campus_word,
                            ),
                            content=ft.Row(
                                alignment=ft.MainAxisAlignment.CENTER,
                                spacing=4,
                                controls=[toggle_text, toggle_icon],
                            ),
                        )

                        offering_section_controls.append(extra_box)
                        offering_section_controls.append(toggle_btn)

                offered_count_label = (
                    f"Offered at ({len(filtered_offerings)}):"
                    if raw_offerings
                    else "Offered at:"
                )

                card_content = ft.Column(
                    spacing=10,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.START,
                            spacing=8,
                            controls=[
                                ft.Column(
                                    spacing=4,
                                    expand=True,
                                    controls=[
                                        ft.Text(
                                            f"#{idx}  {degree.get('name', 'Program')}",
                                            size=16,
                                            weight=ft.FontWeight.BOLD,
                                            color=body_text_color,
                                        ),
                                        college_chip,
                                    ],
                                ),
                                ft.Container(
                                    padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                                    border_radius=12,
                                    bgcolor=ft.Colors.BLUE_700,
                                    content=ft.Text(
                                        f"{match_pct}% Fit",
                                        color=ft.Colors.WHITE,
                                        weight=ft.FontWeight.BOLD,
                                        size=12,
                                    ),
                                ),
                            ],
                        ),
                        ft.ProgressBar(
                            value=max(0.0, min(1.0, match_pct / 100.0)),
                            bar_height=8,
                            border_radius=4,
                            color=ft.Colors.BLUE_400 if dark else ft.Colors.BLUE_700,
                            bgcolor=colors["info_bg"],
                        ),
                        ft.Text(basis_caption, size=11, color=colors["muted_text"]),
                        ft.Row(wrap=True, spacing=6, controls=badge_chips) if badge_chips else ft.Container(),
                        ft.Text(rationale, size=13, color=body_text_color),
                        ft.Divider(height=6, color=colors["card_border"]),
                        ft.Text(
                            offered_count_label,
                            weight=ft.FontWeight.W_600,
                            size=13,
                            color=body_text_color,
                        ),
                        ft.Column(spacing=6, controls=offering_section_controls),
                    ],
                )

                responsive_cards.append(
                    ft.Container(
                        col={"xs": 12, "lg": 6},
                        padding=14,
                        border_radius=12,
                        bgcolor=colors["header_bg"],
                        border=ft.Border.all(1, colors["card_border"]),
                        content=card_content,
                    )
                )

            controls.append(
                ft.ResponsiveRow(spacing=12, run_spacing=12, controls=responsive_cards)
            )

        controls.append(ft.Container(height=4))
        scroll_host.controls = controls
        page.update()

    footer_buttons: list[ft.Control] = [
        ft.OutlinedButton("Edit Answers", icon=ft.Icons.EDIT_OUTLINED, on_click=edit_answers),
    ]
    if on_view_summary:
        footer_buttons.append(
            ft.TextButton("Fit Summary", icon=ft.Icons.TABLE_CHART_OUTLINED, on_click=go_summary)
        )
    footer_buttons.append(
        ft.FilledButton("Done / Home", icon=ft.Icons.HOME_OUTLINED, on_click=go_home)
    )

    bottom_bar = ft.Container(
        padding=ft.Padding.only(top=10),
        border=ft.Border.only(top=ft.BorderSide(1, colors["card_border"])),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=footer_buttons,
        ),
    )

    render_results()

    return ft.Container(
        expand=True,
        content=ft.Column(
            spacing=0,
            expand=True,
            controls=[
                scroll_host,
                bottom_bar,
            ],
        ),
    )