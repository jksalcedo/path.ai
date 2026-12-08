"""Recommendation results view displaying top-3 degree matches, unique program details modal, and campus offerings."""

import inspect
from datetime import datetime

from datetime import datetime
import inspect
import flet as ft

from app.view.program_details_catalog import resolve_program_profile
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

    def current_dialog_width() -> float:
        w = getattr(page, "width", None)
        if not w and hasattr(page, "window"):
            w = getattr(page.window, "width", None)
        viewport = float(w) if w else 430.0
        return max(296.0, min(540.0, viewport - 44.0))

    def edit_answers(e):
        on_edit_answers()

    async def go_home(e):
        await on_home()

    async def go_summary(e):
        if on_view_summary:
            await on_view_summary()

    # ------------------------------------------------------------------
    # Save Shortlist Modal
    # ------------------------------------------------------------------
    def open_save_shortlist_dialog(e=None, target_items: list[dict] | None = None):
        items_to_save = target_items if target_items is not None else results
        if not items_to_save or controller is None:
            show_feedback_snack(page, "Complete an intake assessment first before saving.")
            return

        prefs = controller.answers().get("preferences", {})
        is_single = len(items_to_save) == 1
        single_deg = (items_to_save[0].get("degree") or items_to_save[0].get("program", {})).get("name", "Program")

        alias_field = ft.TextField(
            label="Synthetic Student Alias *",
            hint_text="e.g., Student C - STEM",
            autofocus=True,
        )
        notes_field = ft.TextField(
            label="Shortlist Notes (Optional)",
            hint_text=f"e.g., Interested in {single_deg}" if is_single else "e.g., Top 3 programs from session",
            multiline=True,
            min_lines=2,
            max_lines=3,
        )
        error_banner = ft.Text(
            "",
            size=12,
            color=ft.Colors.RED_400 if dark else ft.Colors.RED_700,
            visible=False,
        )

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
                        results=items_to_save,
                    )
                    if inspect.isawaitable(res):
                        await res
                else:
                    bucket = _get_fallback_bucket(controller)
                    new_id = bucket["next_id"]
                    bucket["next_id"] += 1
                    child_items: list[dict] = []
                    for item in items_to_save:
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
                program_word = "program" if len(items_to_save) == 1 else "programs"
                show_feedback_snack(
                    page,
                    f"Saved '{clean_alias}' with {len(items_to_save)} recommended {program_word}.",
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
            title=ft.Text("Save Program to Shortlist" if is_single else "Save Top 3 to Shortlist"),
            content=ft.Container(
                width=min(380.0, current_dialog_width()),
                content=ft.Column(
                    tight=True,
                    spacing=10,
                    controls=[alias_field, notes_field, error_banner],
                ),
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda ev: close_modal_dialog(page, dialog)),
                ft.FilledButton("Save Shortlist", icon=ft.Icons.BOOKMARK_ADD_OUTLINED, on_click=handle_save_results),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        open_modal_dialog(page, dialog)

    # ------------------------------------------------------------------
    # Campus Offering Helpers
    # ------------------------------------------------------------------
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

    def build_offering_card(offering: dict, *, detailed: bool = False) -> ft.Container:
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
        admission_note = offering.get("admission_note") or hei.get("admission_note", "")

        tuition_label = (
            "Tuition-free (RA 10931)"
            if not requires_tuition
            else "Tuition required"
        )
        scholarship_tag = " • Scholarships available" if scholarships else ""

        offering_controls: list[ft.Control] = [
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.START,
                spacing=6,
                controls=[
                    ft.Text(
                        title_line,
                        weight=ft.FontWeight.W_600,
                        size=13,
                        color=body_text_color,
                        expand=True,
                    ),
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                        border_radius=10,
                        bgcolor=colors["badge_neutral_bg"],
                        content=ft.Text(
                            str(hei_type),
                            size=10,
                            weight=ft.FontWeight.BOLD,
                            color=colors["badge_neutral_text"],
                        ),
                    )
                    if detailed
                    else ft.Container(),
                ],
            ),
            ft.Text(
                f"{hei_type} • {tuition_label}{scholarship_tag}"
                if not detailed
                else f"{tuition_label}{scholarship_tag}",
                size=11,
                weight=ft.FontWeight.W_600 if not requires_tuition else ft.FontWeight.NORMAL,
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
        if detailed and admission_note:
            offering_controls.append(
                ft.Text(
                    f"Admission: {admission_note}",
                    size=11,
                    italic=True,
                    color=colors["muted_text"],
                )
            )

        return ft.Container(
            padding=10,
            border_radius=8,
            bgcolor=colors["card_subtle"],
            border=ft.Border.all(1, colors["card_border"]),
            content=ft.Column(spacing=3, controls=offering_controls),
        )

    # ------------------------------------------------------------------
    # Program Details Modal (Unique Program Profile & Campus Breakdown)
    # ------------------------------------------------------------------
    def open_program_details_dialog(rank_idx: int, item: dict):
        degree = item.get("degree") or item.get("program", {})
        college = item.get("college", {})
        match_pct = int(item.get("match_pct", 0))
        fit_basis = item.get("fit_basis", "traits")
        badges = item.get("badges", [])
        rationale = item.get("rationale", "")
        raw_offerings = item.get("heis")
        if raw_offerings is None:
            raw_offerings = item.get("offerings", [])

        degree_name = degree.get("name", "Program")
        college_name = college.get("name", "Academic Cluster")
        profile = resolve_program_profile(degree, college, item)

        free_campus_count = sum(
            1
            for off in raw_offerings
            if not off.get("requires_tuition", off.get("hei", off).get("requires_tuition", True))
        )
        open_modal_dialog(page, details_dialog)

    # ------------------------------------------------------------------
    # Filter Bar & Card Grid Renderer
    # ------------------------------------------------------------------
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

        def stat_tile(label: str, value: str, sub: str, icon_name: str) -> ft.Container:
            return ft.Container(
                col={"xs": 6, "sm": 6},
                padding=10,
                border_radius=10,
                bgcolor=colors["card_subtle"],
                border=ft.Border.all(1, colors["card_border"]),
                content=ft.Column(
                    spacing=2,
                    controls=[
                        ft.Row(
                            spacing=5,
                            controls=[
                                ft.Icon(icon_name, size=14, color=colors["accent_text"]),
                                ft.Text(
                                    label,
                                    size=10,
                                    weight=ft.FontWeight.W_600,
                                    color=colors["muted_text"],
                                ),
                            ],
                        ),
                        ft.Text(
                            value,
                            size=12,
                            weight=ft.FontWeight.BOLD,
                            color=body_text_color,
                        ),
                        ft.Text(sub, size=10, color=colors["muted_text"]),
                    ],
                ),
            )

        quick_stats_grid = ft.ResponsiveRow(
            spacing=8,
            run_spacing=8,
            controls=[
                stat_tile(
                    "Study Duration",
                    profile["duration"],
                    f"Code: {profile['code']}",
                    ft.Icons.SCHEDULE_OUTLINED,
                ),
                stat_tile(
                    "CamSur Campuses",
                    f"{len(raw_offerings)} Offered",
                    f"{free_campus_count} tuition-free (RA 10931)",
                    ft.Icons.SCHOOL_OUTLINED,
                ),
                stat_tile(
                    "Licensure / Credential",
                    profile["licensure"],
                    "Post-graduation pathway",
                    ft.Icons.VERIFIED_OUTLINED,
                ),
                stat_tile(
                    "Matching Layer",
                    "Skills + Traits" if fit_basis == "skills" else "Core Traits",
                    f"{match_pct}% alignment score",
                    ft.Icons.CHECK_CIRCLE_OUTLINE,
                ),
            ],
        )

        badge_text_color = ft.Colors.GREEN_200 if dark else ft.Colors.GREEN_900
        modal_badges = [
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=9, vertical=4),
                border_radius=12,
                bgcolor=colors["success_bg"],
                content=ft.Text(b, size=11, weight=ft.FontWeight.W_600, color=badge_text_color),
            )
            for b in badges
        ]

        career_pills = [
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=9, vertical=4),
                border_radius=12,
                bgcolor=colors["card_subtle"],
                border=ft.Border.all(1, colors["card_border"]),
                content=ft.Text(c, size=11, color=body_text_color),
            )
            for c in profile["careers"]
        ]

        competency_pills = [
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=9, vertical=4),
                border_radius=12,
                bgcolor=colors["info_bg"],
                content=ft.Text(s, size=11, weight=ft.FontWeight.W_600, color=colors["accent_text"]),
            )
            for s in profile["competencies"]
        ]

        sections: list[ft.Control] = [
            # Cluster-themed Hero Banner
            ft.Container(
                padding=14,
                border_radius=12,
                bgcolor=colors["info_bg"],
                border=ft.Border.all(1, colors["info_border"]),
                content=ft.Column(
                    spacing=8,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Row(
                                    spacing=6,
                                    controls=[
                                        ft.Container(
                                            padding=6,
                                            border_radius=8,
                                            bgcolor=colors["header_bg"],
                                            content=ft.Icon(
                                                profile["icon"],
                                                size=16,
                                                color=colors["accent_text"],
                                            ),
                                        ),
                                        ft.Container(
                                            padding=ft.Padding.symmetric(horizontal=9, vertical=3),
                                            border_radius=10,
                                            bgcolor=colors["header_bg"],
                                            content=ft.Text(
                                                f"Rank #{rank_idx} • {profile['code']}",
                                                size=11,
                                                weight=ft.FontWeight.BOLD,
                                                color=colors["accent_text"],
                                            ),
                                        ),
                                    ],
                                ),
                                ft.Container(
                                    padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                                    border_radius=12,
                                    bgcolor=ft.Colors.BLUE_700,
                                    content=ft.Text(
                                        f"{match_pct}% Fit",
                                        size=12,
                                        weight=ft.FontWeight.BOLD,
                                        color=ft.Colors.WHITE,
                                    ),
                                ),
                            ],
                        ),
                        ft.Text(
                            degree_name,
                            size=17,
                            weight=ft.FontWeight.BOLD,
                            color=body_text_color,
                        ),
                        ft.Text(
                            f"{college_name} — {profile['cluster_tagline']}",
                            size=11,
                            weight=ft.FontWeight.W_600,
                            color=colors["accent_text"],
                        ),
                        ft.ProgressBar(
                            value=max(0.0, min(1.0, match_pct / 100.0)),
                            bar_height=7,
                            border_radius=4,
                            color=ft.Colors.BLUE_400 if dark else ft.Colors.BLUE_700,
                            bgcolor=colors["header_bg"],
                        ),
                    ],
                ),
            ),
            quick_stats_grid,
            # Personalized Match Rationale
            ft.Container(
                padding=12,
                border_radius=10,
                bgcolor=colors["header_bg"],
                border=ft.Border.all(1, colors["card_border"]),
                content=ft.Column(
                    spacing=8,
                    controls=[
                        ft.Text(
                            "Why This Program Fits Your Profile",
                            size=13,
                            weight=ft.FontWeight.BOLD,
                            color=body_text_color,
                        ),
                        ft.Text(
                            rationale or "Aligned with your highest-scoring academic interest dimensions.",
                            size=12,
                            color=body_text_color,
                        ),
                        ft.Row(wrap=True, spacing=6, controls=modal_badges)
                        if modal_badges
                        else ft.Container(),
                    ],
                ),
            ),
            # Unique Program Curriculum Overview & Core Competencies
            ft.Container(
                padding=12,
                border_radius=10,
                bgcolor=colors["header_bg"],
                border=ft.Border.all(1, colors["card_border"]),
                content=ft.Column(
                    spacing=8,
                    controls=[
                        ft.Text(
                            "Curriculum Focus & Core Competencies",
                            size=13,
                            weight=ft.FontWeight.BOLD,
                            color=body_text_color,
                        ),
                        ft.Text(
                            profile["overview"],
                            size=12,
                            color=colors["muted_text"],
                        ),
                        ft.Row(wrap=True, spacing=6, controls=competency_pills),
                    ],
                ),
            ),
            # Career Pathways
            ft.Container(
                padding=12,
                border_radius=10,
                bgcolor=colors["header_bg"],
                border=ft.Border.all(1, colors["card_border"]),
                content=ft.Column(
                    spacing=8,
                    controls=[
                        ft.Row(
                            spacing=6,
                            controls=[
                                ft.Icon(ft.Icons.WORK_OUTLINE, size=16, color=colors["accent_text"]),
                                ft.Text(
                                    "Career Pathways",
                                    size=13,
                                    weight=ft.FontWeight.BOLD,
                                    color=body_text_color,
                                ),
                            ],
                        ),
                        ft.Row(wrap=True, spacing=6, controls=career_pills),
                    ],
                ),
            ),
        ]

        # Complete Campus Offerings List
        all_campus_cards = (
            [build_offering_card(off, detailed=True) for off in raw_offerings]
            if raw_offerings
            else [
                ft.Text(
                    "No campus offerings recorded in the current Camarines Sur dataset.",
                    size=12,
                    italic=True,
                    color=colors["muted_text"],
                )
            ]
        )
        sections.append(
            ft.Column(
                spacing=8,
                controls=[
                    ft.Row(
                        spacing=6,
                        controls=[
                            ft.Icon(ft.Icons.LOCATION_ON_OUTLINED, size=16, color=colors["accent_text"]),
                            ft.Text(
                                f"All Camarines Sur Campus Offerings ({len(raw_offerings)})",
                                size=13,
                                weight=ft.FontWeight.BOLD,
                                color=body_text_color,
                            ),
                        ],
                    ),
                    *all_campus_cards,
                ],
            )
        )

        def save_this_program(ev):
            close_modal_dialog(page, details_dialog)
            open_save_shortlist_dialog(target_items=[item])

        actions: list[ft.Control] = [
            ft.TextButton("Close", on_click=lambda ev: close_modal_dialog(page, details_dialog)),
        ]
        if controller is not None:
            actions.append(
                ft.FilledButton(
                    "Shortlist This Program",
                    icon=ft.Icons.BOOKMARK_ADD_OUTLINED,
                    on_click=save_this_program,
                )
            )

        details_dialog = ft.AlertDialog(
            modal=True,
            title=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Text("Program Details", size=16, weight=ft.FontWeight.BOLD),
                    ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        icon_size=18,
                        tooltip="Close details",
                        on_click=lambda ev: close_modal_dialog(page, details_dialog),
                    ),
                ],
            ),
            content=ft.Container(
                width=current_dialog_width(),
                height=460,
                content=ft.Column(
                    scroll=ft.ScrollMode.AUTO,
                    spacing=12,
                    controls=sections,
                ),
            ),
            actions=actions,
            actions_alignment=ft.MainAxisAlignment.END,
        )
        open_modal_dialog(page, details_dialog)

    # ------------------------------------------------------------------
    # Filter Bar & Card Grid Renderer
    # ------------------------------------------------------------------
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
                "Tap any program header or View Details to inspect curriculum, fit breakdown, and all campuses.",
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

                def make_details_handler(rank_num: int, rec_item: dict):
                    def on_open_details(e):
                        open_program_details_dialog(rank_num, rec_item)

                    return on_open_details

                open_details_fn = make_details_handler(idx, item)

                clickable_program_header = ft.Container(
                    border_radius=8,
                    padding=ft.Padding.symmetric(horizontal=4, vertical=4),
                    ink=True,
                    tooltip="Click to view full program details & campuses",
                    on_click=open_details_fn,
                    content=ft.Column(
                        spacing=8,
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
                                    ft.Column(
                                        horizontal_alignment=ft.CrossAxisAlignment.END,
                                        spacing=6,
                                        controls=[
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
                                            ft.Container(
                                                padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                                                border_radius=10,
                                                bgcolor=colors["info_bg"],
                                                border=ft.Border.all(1, colors["info_border"]),
                                                content=ft.Row(
                                                    spacing=4,
                                                    tight=True,
                                                    controls=[
                                                        ft.Icon(
                                                            ft.Icons.VISIBILITY_OUTLINED,
                                                            size=13,
                                                            color=colors["accent_text"],
                                                        ),
                                                        ft.Text(
                                                            "View Details",
                                                            size=11,
                                                            weight=ft.FontWeight.W_600,
                                                            color=colors["accent_text"],
                                                        ),
                                                    ],
                                                ),
                                            ),
                                        ],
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
                        ],
                    ),
                )

                card_content = ft.Column(
                    spacing=10,
                    controls=[
                        clickable_program_header,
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