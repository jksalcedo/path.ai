"""Saved assessments and program shortlists view (CRUD, search/filter, workflow, undo)."""

import inspect
from datetime import datetime

import flet as ft

from app.view.theme import is_dark, palette
from app.view.ui_helpers import (
    close_modal_dialog,
    format_srs_error,
    open_modal_dialog,
    show_feedback_snack,
    validate_safe_text,
)

WORKFLOW_STATES = ("Draft", "Completed", "Reviewed", "Archived")
ALLOWED_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "Draft": ("Completed",),
    "Completed": ("Reviewed", "Draft"),
    "Reviewed": ("Archived", "Completed"),
    "Archived": (),
}

# Fallback in-memory store used only until Role 2 merges SQLite controller methods
_FALLBACK_STATE: dict[int, dict] = {}


def _get_fallback_bucket(controller) -> dict:
    key = id(controller)
    if key not in _FALLBACK_STATE:
        _FALLBACK_STATE[key] = {
            "next_id": 2,
            "next_item_id": 3,
            "undo_stack": [],
            "assessments": [
                {
                    "id": 1,
                    "student_alias": "Sample Student A (STEM)",
                    "preferred_municipality": "Naga City",
                    "prefers_tuition_free": True,
                    "status": "Completed",
                    "notes": "Synthetic demo record comparing computing and engineering programs.",
                    "created_at": "2026-12-07 09:00",
                    "items": [
                        {
                            "id": 1,
                            "assessment_id": 1,
                            "degree_name": "BS in Computer Science",
                            "college_name": "Computing & Information Sciences",
                            "hei_name": "Camarines Sur Polytechnic Colleges",
                            "campus": "Nabua",
                            "match_pct": 91,
                            "notes": "Primary choice (RA 10931 tuition-free)",
                        },
                        {
                            "id": 2,
                            "assessment_id": 1,
                            "degree_name": "BS in Information Technology",
                            "college_name": "Computing & Information Sciences",
                            "hei_name": "Ateneo de Naga University",
                            "campus": "Naga City",
                            "match_pct": 86,
                            "notes": "Backup choice in Naga City",
                        },
                    ],
                }
            ],
        }
    return _FALLBACK_STATE[key]


async def _call_maybe_async(fn, *args, **kwargs):
    res = fn(*args, **kwargs)
    if inspect.isawaitable(res):
        return await res
    return res


async def build_saved_plans_view(
    page: ft.Page,
    controller,
    logger,
    on_go_intake,
) -> ft.Container:
    colors = palette(page)
    dark = is_dark(page)
    body_text_color = ft.Colors.GREY_200 if dark else ft.Colors.GREY_900

    search_query = {"value": ""}
    status_filter = {"value": "All"}
    has_undo_available = {"value": False}

    list_host = ft.Column(
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=12,
    )

    # ------------------------------------------------------------------
    # Controller / Fallback Data Adapter Helpers (Zero SQL in View layer)
    # ------------------------------------------------------------------
    async def fetch_assessments(query: str = "", status: str = "All") -> list[dict]:
        if hasattr(controller, "list_assessments"):
            return await _call_maybe_async(
                controller.list_assessments,
                query=query,
                status=None if status == "All" else status,
            )

        bucket = _get_fallback_bucket(controller)
        q = query.strip().lower()
        results: list[dict] = []
        for record in bucket["assessments"]:
            if status != "All" and record.get("status") != status:
                continue
            if q:
                haystack = " ".join(
                    [
                        record.get("student_alias", ""),
                        record.get("preferred_municipality", ""),
                        record.get("notes", ""),
                        *(item.get("degree_name", "") for item in record.get("items", [])),
                        *(item.get("hei_name", "") for item in record.get("items", [])),
                    ]
                ).lower()
                if q not in haystack:
                    continue
            results.append(record)
        return results

    async def create_new_assessment(alias: str, municipality: str, tuition_free: bool, notes: str):
        if hasattr(controller, "create_assessment"):
            await _call_maybe_async(
                controller.create_assessment,
                student_alias=alias,
                preferred_municipality=municipality,
                prefers_tuition_free=tuition_free,
                notes=notes,
            )
            return

        bucket = _get_fallback_bucket(controller)
        new_id = bucket["next_id"]
        bucket["next_id"] += 1
        bucket["assessments"].insert(
            0,
            {
                "id": new_id,
                "student_alias": alias,
                "preferred_municipality": municipality or "Any",
                "prefers_tuition_free": tuition_free,
                "status": "Draft",
                "notes": notes,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "items": [],
            },
        )

    async def update_existing_assessment(assessment_id: int, alias: str, notes: str):
        if hasattr(controller, "update_assessment"):
            await _call_maybe_async(
                controller.update_assessment,
                assessment_id=assessment_id,
                student_alias=alias,
                notes=notes,
            )
            return

        bucket = _get_fallback_bucket(controller)
        for rec in bucket["assessments"]:
            if rec["id"] == assessment_id:
                rec["student_alias"] = alias
                rec["notes"] = notes
                break

    async def transition_status(assessment_id: int, target_status: str) -> tuple[bool, str]:
        if hasattr(controller, "transition_assessment_status"):
            return await _call_maybe_async(
                controller.transition_assessment_status,
                assessment_id=assessment_id,
                target_status=target_status,
            )

        bucket = _get_fallback_bucket(controller)
        for rec in bucket["assessments"]:
            if rec["id"] == assessment_id:
                cur = rec["status"]
                allowed = ALLOWED_TRANSITIONS.get(cur, ())
                if target_status not in allowed:
                    msg = format_srs_error(
                        "ERR-WF-001",
                        f"Invalid transition from '{cur}' to '{target_status}'. Allowed: {', '.join(allowed) or 'None'}.",
                    )
                    logger.warning(msg)
                    return False, msg

                bucket["undo_stack"].append({"type": "status", "id": assessment_id, "prev_status": cur})
                rec["status"] = target_status
                has_undo_available["value"] = True
                return True, f"Updated status from {cur} to {target_status}."

        return False, format_srs_error("ERR-DAT-404", "Assessment record not found.")

    async def delete_assessment_record(assessment_id: int):
        if hasattr(controller, "delete_assessment"):
            await _call_maybe_async(controller.delete_assessment, assessment_id)
            has_undo_available["value"] = True
            return

        bucket = _get_fallback_bucket(controller)
        for idx, rec in enumerate(bucket["assessments"]):
            if rec["id"] == assessment_id:
                removed = bucket["assessments"].pop(idx)
                bucket["undo_stack"].append({"type": "delete_assessment", "index": idx, "record": removed})
                has_undo_available["value"] = True
                break

    async def delete_child_item(assessment_id: int, item_id: int):
        if hasattr(controller, "delete_shortlist_item"):
            await _call_maybe_async(controller.delete_shortlist_item, item_id)
            has_undo_available["value"] = True
            return

        bucket = _get_fallback_bucket(controller)
        for rec in bucket["assessments"]:
            if rec["id"] == assessment_id:
                for idx, item in enumerate(rec["items"]):
                    if item["id"] == item_id:
                        removed = rec["items"].pop(idx)
                        bucket["undo_stack"].append(
                            {
                                "type": "delete_item",
                                "assessment_id": assessment_id,
                                "index": idx,
                                "item": removed,
                            }
                        )
                        has_undo_available["value"] = True
                        return

    async def perform_undo(e=None):
        if hasattr(controller, "undo_last_action"):
            result = await _call_maybe_async(controller.undo_last_action)
            if isinstance(result, tuple) and len(result) == 2:
                succeeded, message = result
            else:
                succeeded = bool(result)
                message = "Last action undone and restored."
            if not succeeded:
                has_undo_available["value"] = False
                await refresh_list()
                show_feedback_snack(page, message or "Nothing to undo.")
                return
            has_undo_available["value"] = False
            await refresh_list()
            show_feedback_snack(page, message)
            return

        bucket = _get_fallback_bucket(controller)
        if not bucket["undo_stack"]:
            show_feedback_snack(page, "Nothing to undo.")
            return

        action = bucket["undo_stack"].pop()
        has_undo_available["value"] = len(bucket["undo_stack"]) > 0
        if action["type"] == "status":
            for rec in bucket["assessments"]:
                if rec["id"] == action["id"]:
                    rec["status"] = action["prev_status"]
                    break
        elif action["type"] == "delete_assessment":
            bucket["assessments"].insert(action["index"], action["record"])
        elif action["type"] == "delete_item":
            for rec in bucket["assessments"]:
                if rec["id"] == action["assessment_id"]:
                    rec["items"].insert(action["index"], action["item"])
                    break

        await refresh_list()
        show_feedback_snack(page, "Last change restored.")

    # ------------------------------------------------------------------
    # Modal Dialogs (Create & Edit with SRS Validation + Sanitization)
    # ------------------------------------------------------------------
    def open_create_dialog(e):
        alias_field = ft.TextField(
            label="Synthetic Student Alias *",
            hint_text="e.g., Student B - ICT Strand",
            autofocus=True,
        )
        muni_options = ["Any"] + list(controller.locations())
        muni_dropdown = ft.Dropdown(
            label="Preferred Municipality / City",
            value="Any",
            options=[ft.dropdown.Option(key=m, text=m) for m in muni_options],
        )
        tuition_switch = ft.Switch(
            label="Prefer tuition-free (RA 10931)",
            value=True,
        )
        notes_field = ft.TextField(
            label="Plan Notes (Optional)",
            hint_text="e.g., Comparing Naga and Nabua campuses",
            multiline=True,
            min_lines=2,
            max_lines=3,
        )
        error_banner = ft.Text("", size=12, color=ft.Colors.RED_400 if dark else ft.Colors.RED_700, visible=False)

        async def handle_save(ev):
            ok_alias, clean_alias, err_alias = validate_safe_text(
                alias_field.value or "",
                "Student Alias",
                required=True,
                max_length=60,
            )
            if not ok_alias:
                logger.warning("Validation blocked create_assessment: %s", err_alias)
                error_banner.value = err_alias
                error_banner.visible = True
                page.update()
                return

            ok_notes, clean_notes, err_notes = validate_safe_text(
                notes_field.value or "",
                "Plan Notes",
                required=False,
                max_length=160,
            )
            if not ok_notes:
                logger.warning("Security/validation blocked create_assessment notes: %s", err_notes)
                error_banner.value = err_notes
                error_banner.visible = True
                page.update()
                return

            try:
                await create_new_assessment(
                    alias=clean_alias,
                    municipality=muni_dropdown.value or "Any",
                    tuition_free=bool(tuition_switch.value),
                    notes=clean_notes,
                )
                close_modal_dialog(page, dialog)
                await refresh_list()
                show_feedback_snack(page, f"Created plan '{clean_alias}'.")
            except Exception as exc:
                logger.exception("Error creating assessment: %s", exc)
                error_banner.value = format_srs_error("ERR-DB-500", "Unable to save record right now.")
                error_banner.visible = True
                page.update()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("New Saved Assessment Plan"),
            content=ft.Column(
                tight=True,
                spacing=10,
                width=360,
                controls=[
                    alias_field,
                    muni_dropdown,
                    tuition_switch,
                    notes_field,
                    error_banner,
                ],
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda ev: close_modal_dialog(page, dialog)),
                ft.FilledButton("Save Plan", icon=ft.Icons.SAVE_OUTLINED, on_click=handle_save),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        open_modal_dialog(page, dialog)

    def open_edit_dialog(record: dict):
        alias_field = ft.TextField(
            label="Synthetic Student Alias *",
            value=record.get("student_alias", ""),
            autofocus=True,
        )
        notes_field = ft.TextField(
            label="Plan Notes (Optional)",
            value=record.get("notes", ""),
            multiline=True,
            min_lines=2,
            max_lines=3,
        )
        error_banner = ft.Text("", size=12, color=ft.Colors.RED_400 if dark else ft.Colors.RED_700, visible=False)

        async def handle_update(ev):
            ok_alias, clean_alias, err_alias = validate_safe_text(
                alias_field.value or "",
                "Student Alias",
                required=True,
                max_length=60,
            )
            if not ok_alias:
                logger.warning("Validation blocked update_assessment: %s", err_alias)
                error_banner.value = err_alias
                error_banner.visible = True
                page.update()
                return

            ok_notes, clean_notes, err_notes = validate_safe_text(
                notes_field.value or "",
                "Plan Notes",
                required=False,
                max_length=160,
            )
            if not ok_notes:
                logger.warning("Security/validation blocked update_assessment notes: %s", err_notes)
                error_banner.value = err_notes
                error_banner.visible = True
                page.update()
                return

            try:
                await update_existing_assessment(record["id"], clean_alias, clean_notes)
                close_modal_dialog(page, dialog)
                await refresh_list()
                show_feedback_snack(page, f"Updated '{clean_alias}'.")
            except Exception as exc:
                logger.exception("Error updating assessment %s: %s", record["id"], exc)
                error_banner.value = format_srs_error("ERR-DB-500", "Unable to update record right now.")
                error_banner.visible = True
                page.update()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Edit Saved Plan"),
            content=ft.Column(
                tight=True,
                spacing=10,
                width=360,
                controls=[alias_field, notes_field, error_banner],
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda ev: close_modal_dialog(page, dialog)),
                ft.FilledButton("Update", icon=ft.Icons.CHECK, on_click=handle_update),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        open_modal_dialog(page, dialog)

    # ------------------------------------------------------------------
    # Search, Status Filter Bar & Card Renderer
    # ------------------------------------------------------------------
    async def on_search_change(e):
        search_query["value"] = e.control.value or ""
        await refresh_list()

    search_box = ft.TextField(
        hint_text="Search alias, degree, or Camarines Sur HEI...",
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
        on_change=on_search_change,
    )

    def status_badge_colors(status: str) -> tuple[str, str]:
        if status == "Completed":
            return colors["success_bg"], (ft.Colors.GREEN_200 if dark else ft.Colors.GREEN_900)
        if status == "Reviewed":
            return colors["info_bg"], colors["accent_text"]
        if status == "Archived":
            return colors["badge_neutral_bg"], colors["badge_neutral_text"]
        return colors["warn_bg"], colors["warn_text"]

    def build_status_pills() -> ft.Row:
        pills: list[ft.Control] = []
        for st in ("All", *WORKFLOW_STATES):
            selected = status_filter["value"] == st
            bg = ft.Colors.BLUE_700 if selected else colors["card_subtle"]
            fg = ft.Colors.WHITE if selected else colors["muted_text"]
            border_c = ft.Colors.BLUE_700 if selected else colors["card_border"]

            def make_pick(chosen: str):
                async def on_pick(e):
                    if status_filter["value"] != chosen:
                        status_filter["value"] = chosen
                        await refresh_list()

                return on_pick

            pills.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                    border_radius=16,
                    bgcolor=bg,
                    border=ft.Border.all(1, border_c),
                    ink=True,
                    on_click=make_pick(st),
                    content=ft.Text(
                        st,
                        size=11,
                        weight=ft.FontWeight.BOLD if selected else ft.FontWeight.W_600,
                        color=fg,
                    ),
                )
            )
        return ft.Row(wrap=True, spacing=6, controls=pills)

    async def refresh_list():
        try:
            records = await fetch_assessments(search_query["value"], status_filter["value"])
        except Exception as exc:
            logger.exception("Failed loading saved assessments: %s", exc)
            records = []
            show_feedback_snack(page, format_srs_error("ERR-DB-500", "Could not load saved plans."))

        controls: list[ft.Control] = [
            ft.Container(height=2),
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Text("Saved Plans & Shortlists", size=20, weight=ft.FontWeight.BOLD, expand=True),
                    ft.FilledButton(
                        "New Plan",
                        icon=ft.Icons.ADD,
                        on_click=open_create_dialog,
                    ),
                ],
            ),
            ft.Text(
                "Manage synthetic assessment plans, advance review states, and filter shortlisted programs.",
                size=12,
                color=colors["muted_text"],
            ),
            search_box,
            build_status_pills(),
        ]

        if not records:
            controls.append(
                ft.Container(
                    padding=16,
                    border_radius=10,
                    bgcolor=colors["card_subtle"],
                    border=ft.Border.all(1, colors["card_border"]),
                    content=ft.Text(
                        "No saved plans match your current search or filter.",
                        size=13,
                        color=body_text_color,
                    ),
                )
            )
        else:
            cards: list[ft.Control] = []
            for rec in records:
                rec_id = rec["id"]
                cur_status = rec.get("status", "Draft")
                s_bg, s_fg = status_badge_colors(cur_status)
                items = rec.get("items", [])

                # Workflow transition buttons (including an invalid transition test button)
                workflow_buttons: list[ft.Control] = []
                for next_st in ALLOWED_TRANSITIONS.get(cur_status, ()):
                    def make_step_handler(aid: int, target: str):
                        async def on_step(e):
                            ok, msg = await transition_status(aid, target)
                            await refresh_list()
                            show_feedback_snack(
                                page,
                                msg,
                                action_label="Undo" if ok else None,
                                on_action=perform_undo if ok else None,
                            )

                        return on_step

                    workflow_buttons.append(
                        ft.OutlinedButton(
                            f"Mark {next_st}",
                            icon=ft.Icons.ARROW_FORWARD,
                            on_click=make_step_handler(rec_id, next_st),
                        )
                    )

                # Explicit invalid transition button when in Draft (demonstrates REQ-WF-001 guard)
                if cur_status == "Draft":
                    def make_invalid_guard_handler(aid: int):
                        async def on_try_archive(e):
                            _, msg = await transition_status(aid, "Archived")
                            show_feedback_snack(page, msg)

                        return on_try_archive

                    workflow_buttons.append(
                        ft.TextButton(
                            "Archive (Test Guard)",
                            on_click=make_invalid_guard_handler(rec_id),
                        )
                    )

                # Child shortlisted program rows
                child_rows: list[ft.Control] = []
                if not items:
                    child_rows.append(
                        ft.Text(
                            "No programs shortlisted under this plan yet. Save results from the Results tab.",
                            size=12,
                            italic=True,
                            color=colors["muted_text"],
                        )
                    )
                else:
                    for item in items:
                        item_id = item["id"]

                        def make_del_item(aid: int, iid: int, deg_name: str):
                            async def on_del_item(e):
                                await delete_child_item(aid, iid)
                                await refresh_list()
                                show_feedback_snack(
                                    page,
                                    f"Removed '{deg_name}' from shortlist.",
                                    action_label="Undo",
                                    on_action=perform_undo,
                                )

                            return on_del_item

                        child_rows.append(
                            ft.Container(
                                padding=8,
                                border_radius=8,
                                bgcolor=colors["card_subtle"],
                                border=ft.Border.all(1, colors["card_border"]),
                                content=ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        ft.Column(
                                            spacing=2,
                                            expand=True,
                                            controls=[
                                                ft.Text(
                                                    f"{item.get('degree_name', 'Program')} ({item.get('match_pct', 0)}% Fit)",
                                                    size=12,
                                                    weight=ft.FontWeight.W_600,
                                                    color=body_text_color,
                                                ),
                                                ft.Text(
                                                    f"{item.get('hei_name', '')} — {item.get('campus', '')}",
                                                    size=11,
                                                    color=colors["muted_text"],
                                                ),
                                            ],
                                        ),
                                        ft.IconButton(
                                            icon=ft.Icons.DELETE_OUTLINE,
                                            icon_size=18,
                                            tooltip="Remove shortlisted program",
                                            on_click=make_del_item(
                                                rec_id,
                                                item_id,
                                                item.get("degree_name", "Program"),
                                            ),
                                        ),
                                    ],
                                ),
                            )
                        )

                def make_edit_handler(target_rec: dict):
                    def on_edit(e):
                        open_edit_dialog(target_rec)

                    return on_edit

                def make_delete_handler(aid: int, alias_name: str):
                    async def on_delete(e):
                        await delete_assessment_record(aid)
                        await refresh_list()
                        show_feedback_snack(
                            page,
                            f"Deleted plan '{alias_name}'.",
                            action_label="Undo",
                            on_action=perform_undo,
                        )

                    return on_delete

                cards.append(
                    ft.Container(
                        col={"xs": 12, "lg": 6},
                        padding=14,
                        border_radius=12,
                        bgcolor=colors["header_bg"],
                        border=ft.Border.all(1, colors["card_border"]),
                        content=ft.Column(
                            spacing=8,
                            controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    vertical_alignment=ft.CrossAxisAlignment.START,
                                    controls=[
                                        ft.Column(
                                            spacing=2,
                                            expand=True,
                                            controls=[
                                                ft.Text(
                                                    rec.get("student_alias", "Unnamed Plan"),
                                                    size=15,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=body_text_color,
                                                ),
                                                ft.Text(
                                                    f"Preferred Town: {rec.get('preferred_municipality', 'Any')} • "
                                                    f"{'Tuition-Free' if rec.get('prefers_tuition_free') else 'Any Tuition'}",
                                                    size=11,
                                                    color=colors["muted_text"],
                                                ),
                                            ],
                                        ),
                                        ft.Container(
                                            padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                                            border_radius=12,
                                            bgcolor=s_bg,
                                            content=ft.Text(
                                                cur_status,
                                                size=11,
                                                weight=ft.FontWeight.BOLD,
                                                color=s_fg,
                                            ),
                                        ),
                                    ],
                                ),
                                ft.Text(
                                    rec.get("notes", ""),
                                    size=12,
                                    color=body_text_color,
                                )
                                if rec.get("notes")
                                else ft.Container(),
                                ft.Row(
                                    wrap=True,
                                    spacing=6,
                                    controls=[
                                        *workflow_buttons,
                                        ft.IconButton(
                                            icon=ft.Icons.EDIT_OUTLINED,
                                            icon_size=18,
                                            tooltip="Edit plan",
                                            on_click=make_edit_handler(rec),
                                        ),
                                        ft.IconButton(
                                            icon=ft.Icons.DELETE_OUTLINE,
                                            icon_size=18,
                                            icon_color=ft.Colors.RED_400 if dark else ft.Colors.RED_600,
                                            tooltip="Delete plan",
                                            on_click=make_delete_handler(
                                                rec_id,
                                                rec.get("student_alias", "Plan"),
                                            ),
                                        ),
                                    ],
                                ),
                                ft.Divider(height=4, color=colors["card_border"]),
                                ft.Text(
                                    f"Shortlisted Programs ({len(items)}):",
                                    size=12,
                                    weight=ft.FontWeight.W_600,
                                    color=body_text_color,
                                ),
                                ft.Column(spacing=6, controls=child_rows),
                            ],
                        ),
                    )
                )

            controls.append(ft.ResponsiveRow(spacing=12, run_spacing=12, controls=cards))

        controls.append(ft.Container(height=4))
        list_host.controls = controls
        page.update()

    def go_intake(e):
        on_go_intake()

    bottom_bar = ft.Container(
        padding=ft.Padding.only(top=10),
        border=ft.Border.only(top=ft.BorderSide(1, colors["card_border"])),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.OutlinedButton("New Intake", icon=ft.Icons.EDIT_NOTE_OUTLINED, on_click=go_intake),
                ft.TextButton("Undo Last Action", icon=ft.Icons.UNDO, on_click=perform_undo),
            ],
        ),
    )

    await refresh_list()

    return ft.Container(
        expand=True,
        content=ft.Column(
            spacing=0,
            expand=True,
            controls=[
                list_host,
                bottom_bar,
            ],
        ),
    )