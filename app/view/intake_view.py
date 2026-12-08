"""Triple-layer intake form view:
Layer 1: Optional Preferences & Student Profile (skippable)
Layer 2: 18-item Academic Field Trait Assessment (6 traits x 3 dimensions, collapsible)
Layer 3: Adaptive Follow-up Questions scoped to top clusters (<=12 items, question-only UI)
"""

import inspect

import flet as ft

from app.view.intake_questions import LAYER2_TRAIT_QUESTIONS, resolve_skill_prompt
from app.view.theme import is_dark, palette

CIRCLE_DIAMETERS: dict[int, int] = {
    1: 38,
    2: 32,
    3: 26,
    4: 32,
    5: 38,
}


def build_intake_view(page: ft.Page, controller, on_results_ready, on_home) -> ft.Container:
    saved = controller.answers()
    saved_prefs = saved.get("preferences", {})
    saved_profile = saved.get("profile", {})
    saved_traits = saved.get("traits", {}).get("values", {})
    saved_skills = saved.get("skills", {}).get("values", {})
    current_step = {"value": saved.get("step", 1)}

    colors = palette(page)
    dark = is_dark(page)
    body_text_color = ft.Colors.GREY_200 if dark else ft.Colors.GREY_900

    # Initialize Layer 2 sub-item scores and track which items were explicitly rated
    item_scores: dict[str, int] = {}
    rated_layer2_items: set[str] = set()
    for trait_key, questions in LAYER2_TRAIT_QUESTIONS.items():
        has_saved_trait = trait_key in saved_traits
        base_val = int(saved_traits.get(trait_key, 3))
        for q in questions:
            item_scores[q["id"]] = base_val
            if has_saved_trait:
                rated_layer2_items.add(q["id"])

    def score_badge_style(score: int, rated: bool = True) -> tuple[str, str]:
        """Return (bgcolor, text_color) for a 1-5 rating badge."""
        if not rated:
            return colors["badge_neutral_bg"], colors["badge_neutral_text"]
        if score >= 4:
            return colors["success_bg"], (ft.Colors.GREEN_200 if dark else ft.Colors.GREEN_900)
        if score <= 2:
            return colors["warn_bg"], colors["warn_text"]
        return colors["info_bg"], colors["accent_text"]

    def circle_ring_color(val: int) -> str:
        """Return non-judgmental ring/fill color for Likert point 1..5."""
        if val <= 2:
            return ft.Colors.AMBER_400 if dark else ft.Colors.AMBER_700
        if val == 3:
            return ft.Colors.GREY_400 if dark else ft.Colors.GREY_500
        return ft.Colors.BLUE_400 if dark else ft.Colors.BLUE_700

    def build_likert_circles(initial_value: int | None, on_select) -> ft.Column:
        """Build a 5-circle graduated Likert selector (1=Disagree .. 5=Agree)."""
        selected_state = {"value": initial_value}
        visual_circles: dict[int, ft.Container] = {}
        tap_targets: list[ft.Control] = []

        check_icon_color = ft.Colors.GREY_900 if dark else ft.Colors.WHITE
        disagree_label_color = ft.Colors.AMBER_300 if dark else ft.Colors.AMBER_800
        agree_label_color = ft.Colors.BLUE_300 if dark else ft.Colors.BLUE_700

        def sync_circle_visuals():
            cur = selected_state["value"]
            for v, circle in visual_circles.items():
                ring = circle_ring_color(v)
                diam = CIRCLE_DIAMETERS[v]
                if cur == v:
                    circle.bgcolor = ring
                    circle.border = ft.Border.all(2, ring)
                    circle.content = ft.Icon(
                        ft.Icons.CHECK,
                        size=max(14, diam // 2),
                        color=check_icon_color,
                    )
                else:
                    circle.bgcolor = ft.Colors.TRANSPARENT
                    circle.border = ft.Border.all(2, ring)
                    circle.content = None

        for val in (1, 2, 3, 4, 5):
            diam = CIRCLE_DIAMETERS[val]
            inner_circle = ft.Container(
                width=diam,
                height=diam,
                border_radius=diam // 2,
                alignment=ft.Alignment.CENTER,
            )
            visual_circles[val] = inner_circle

            def make_tap_handler(chosen: int):
                async def on_tap(e):
                    selected_state["value"] = chosen
                    sync_circle_visuals()
                    await on_select(chosen)

                return on_tap

            tap_targets.append(
                ft.Container(
                    width=44,
                    height=44,
                    border_radius=22,
                    alignment=ft.Alignment.CENTER,
                    ink=True,
                    on_click=make_tap_handler(val),
                    content=inner_circle,
                )
            )

        sync_circle_visuals()

        return ft.Column(
            spacing=4,
            controls=[
                ft.Container(
                    padding=ft.Padding.only(top=4),
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=tap_targets,
                    ),
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text("Disagree", size=11, weight=ft.FontWeight.W_600, color=disagree_label_color),
                        ft.Text("Neutral", size=10, color=colors["muted_text"]),
                        ft.Text("Agree", size=11, weight=ft.FontWeight.W_600, color=agree_label_color),
                    ],
                ),
            ],
        )

    stepper_host = ft.Container(
        padding=ft.Padding.only(bottom=10),
        border=ft.Border.only(bottom=ft.BorderSide(1, colors["card_border"])),
    )

    content_host = ft.Column(
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=12,
    )

    bottom_bar = ft.Container(
        padding=ft.Padding.only(top=10),
        border=ft.Border.only(top=ft.BorderSide(1, colors["card_border"])),
    )

    async def reset_scroll():
        try:
            res = content_host.scroll_to(offset=0, duration=150)
            if inspect.isawaitable(res):
                await res
        except Exception:
            pass

    def build_stepper(active_step: int) -> ft.Row:
        steps = [
            (1, "1. Preferences"),
            (2, "2. Traits"),
            (3, "3. Follow-up"),
        ]
        pills: list[ft.Control] = []
        for num, label in steps:
            is_active = num == active_step
            is_done = num < active_step
            if is_active:
                bg = ft.Colors.BLUE_700
                fg = ft.Colors.WHITE
                border_c = ft.Colors.BLUE_700
            elif is_done:
                bg = colors["info_bg"]
                fg = colors["accent_text"]
                border_c = colors["info_border"]
            else:
                bg = colors["card_subtle"]
                fg = colors["muted_text"]
                border_c = colors["card_border"]

            pills.append(
                ft.Container(
                    expand=True,
                    padding=ft.Padding.symmetric(horizontal=6, vertical=6),
                    border_radius=8,
                    bgcolor=bg,
                    border=ft.Border.all(1, border_c),
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        label,
                        size=11,
                        weight=ft.FontWeight.BOLD if is_active else ft.FontWeight.W_600,
                        color=fg,
                        text_align=ft.TextAlign.CENTER,
                    ),
                )
            )
        return ft.Row(spacing=6, controls=pills)

    # ------------------------------------------------------------------
    # LAYER 1: Practical Preferences & Optional Student Profile (Skippable)
    # ------------------------------------------------------------------
    def build_layer1_controls() -> list[ft.Control]:
        available_locations = ["Any"] + list(controller.locations())
        cur_loc = saved_prefs.get("location") or "Any"
        if cur_loc not in available_locations:
            cur_loc = "Any"

        async def on_location_change(e):
            loc = None if e.control.value == "Any" else e.control.value
            saved_prefs["location"] = loc
            await controller.set_preferences(location=loc)

        location_dropdown = ft.Dropdown(
            label="Preferred Municipality / City in Camarines Sur",
            value=cur_loc,
            options=[ft.dropdown.Option(key=loc, text=loc) for loc in available_locations],
            on_text_change=on_location_change,
        )

        async def on_tuition_free_change(e):
            saved_prefs["prefers_tuition_free"] = e.control.value
            await controller.set_preferences(prefers_tuition_free=e.control.value)

        tuition_free_switch = ft.Switch(
            label="Prefer tuition-free institutions (SUCs / RA 10931)",
            value=bool(saved_prefs.get("prefers_tuition_free", False)),
            on_change=on_tuition_free_change,
        )

        async def on_relocate_change(e):
            saved_prefs["willing_to_relocate"] = e.control.value
            await controller.set_preferences(willing_to_relocate=e.control.value)

        relocate_switch = ft.Switch(
            label="Willing to relocate or commute outside preferred town",
            value=bool(saved_prefs.get("willing_to_relocate", False)),
            on_change=on_relocate_change,
        )

        async def on_scholarship_change(e):
            saved_prefs["scholarship_need"] = e.control.value
            await controller.set_preferences(scholarship_need=e.control.value)

        scholarship_switch = ft.Switch(
            label="Actively seeking scholarships or financial aid",
            value=bool(saved_prefs.get("scholarship_need", False)),
            on_change=on_scholarship_change,
        )

        strand_options = [
            "STEM",
            "ABM",
            "HUMSS",
            "GAS",
            "TVL - ICT",
            "TVL - Home Economics",
            "TVL - Agri-Fishery",
            "TVL - Industrial Arts",
            "Arts & Design / Sports",
            "Prefer not to say",
        ]

        async def on_strand_change(e):
            val = None if e.control.value == "Prefer not to say" else e.control.value
            saved_profile["strand"] = val
            await controller.set_profile(strand=val)

        strand_dropdown = ft.Dropdown(
            label="SHS Strand (Optional)",
            value=saved_profile.get("strand") or "Prefer not to say",
            options=[ft.dropdown.Option(key=s, text=s) for s in strand_options],
            on_text_change=on_strand_change,
        )

        grade_options = ["95-100", "90-94", "85-89", "80-84", "75-79", "Prefer not to say"]

        async def on_grade_change(e):
            val = None if e.control.value == "Prefer not to say" else e.control.value
            saved_profile["grade_band"] = val
            await controller.set_profile(grade_band=val)

        grade_dropdown = ft.Dropdown(
            label="Latest GWA Band (Optional)",
            value=saved_profile.get("grade_band") or "Prefer not to say",
            options=[ft.dropdown.Option(key=g, text=g) for g in grade_options],
            on_text_change=on_grade_change,
        )

        gender_options = ["Female", "Male", "Non-binary / Other", "Prefer not to say"]

        async def on_gender_change(e):
            val = None if e.control.value == "Prefer not to say" else e.control.value
            saved_profile["gender"] = val
            await controller.set_profile(gender=val)

        gender_dropdown = ft.Dropdown(
            label="Gender (Optional — excluded from matching)",
            value=saved_profile.get("gender") or "Prefer not to say",
            options=[ft.dropdown.Option(key=gen, text=gen) for gen in gender_options],
            on_text_change=on_gender_change,
        )

        async def go_layer2(e):
            await controller.set_step(2)
            current_step["value"] = 2
            render_step()
            await reset_scroll()

        return [
            ft.Container(height=2),
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Text("Preferences & Profile", size=18, weight=ft.FontWeight.BOLD, expand=True),
                    ft.TextButton("Skip", icon=ft.Icons.SKIP_NEXT, on_click=go_layer2),
                ],
            ),
            ft.Text(
                "All fields here are optional. Preferences help rank schools in Camarines Sur; "
                "profile fields never affect program matching.",
                size=12,
                color=colors["muted_text"],
            ),
            ft.Container(
                padding=14,
                border_radius=12,
                bgcolor=colors["header_bg"],
                border=ft.Border.all(1, colors["card_border"]),
                content=ft.Column(
                    spacing=10,
                    controls=[
                        ft.Text(
                            "School & Financial Preferences",
                            weight=ft.FontWeight.BOLD,
                            size=14,
                            color=colors["accent_text"],
                        ),
                        location_dropdown,
                        tuition_free_switch,
                        relocate_switch,
                        scholarship_switch,
                    ],
                ),
            ),
            ft.Container(
                padding=14,
                border_radius=12,
                bgcolor=colors["header_bg"],
                border=ft.Border.all(1, colors["card_border"]),
                content=ft.Column(
                    spacing=10,
                    controls=[
                        ft.Text(
                            "Optional Student Profile",
                            weight=ft.FontWeight.BOLD,
                            size=14,
                            color=colors["accent_text"],
                        ),
                        strand_dropdown,
                        grade_dropdown,
                        gender_dropdown,
                    ],
                ),
            ),
            ft.Container(height=4),
        ]

    # ------------------------------------------------------------------
    # LAYER 2: 18-Item Assessment Grouped Under Collapsible Trait Cards
    # ------------------------------------------------------------------
    def build_layer2_controls() -> list[ft.Control]:
        controls: list[ft.Control] = [
            ft.Container(height=2),
            ft.Text("Interests, Strengths & Subjects", size=18, weight=ft.FontWeight.BOLD),
            ft.Text(
                "Tap a circle on each statement from Disagree (1) to Agree (5). "
                "These identify your top academic fields.",
                size=12,
                color=colors["muted_text"],
            ),
        ]

        for idx, trait in enumerate(controller.trait_catalog()):
            t_key = trait["key"]
            questions = LAYER2_TRAIT_QUESTIONS.get(t_key, [])
            q_ids = [q["id"] for q in questions]

            any_rated = any(qid in rated_layer2_items for qid in q_ids)
            init_trait_avg = int(round(sum(item_scores[qid] for qid in q_ids) / len(q_ids))) if q_ids else 3
            t_bg, t_fg = score_badge_style(init_trait_avg, rated=any_rated)
            trait_badge = ft.Container(
                padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                border_radius=10,
                bgcolor=t_bg,
                content=ft.Text(
                    f"Score: {init_trait_avg} / 5" if any_rated else "Unrated",
                    size=11,
                    weight=ft.FontWeight.BOLD,
                    color=t_fg,
                ),
            )

            question_widgets: list[ft.Control] = []
            for q in questions:
                qid = q["id"]
                is_q_rated = qid in rated_layer2_items
                init_q_val = item_scores[qid] if is_q_rated else None

                q_val_text = ft.Text(
                    f"{item_scores[qid]} / 5" if is_q_rated else "—",
                    size=12,
                    weight=ft.FontWeight.BOLD,
                    color=colors["accent_text"] if is_q_rated else colors["muted_text"],
                )

                def make_item_handler(
                    item_id: str,
                    trait_k: str,
                    trait_qids: list[str],
                    item_label: ft.Text,
                    summary_badge: ft.Container,
                ):
                    async def on_pick(val: int):
                        item_scores[item_id] = val
                        rated_layer2_items.add(item_id)
                        item_label.value = f"{val} / 5"
                        item_label.color = colors["accent_text"]

                        avg_score = int(round(sum(item_scores[k] for k in trait_qids) / len(trait_qids)))
                        saved_traits[trait_k] = avg_score
                        new_bg, new_fg = score_badge_style(avg_score, rated=True)
                        summary_badge.bgcolor = new_bg
                        summary_badge.content.value = f"Score: {avg_score} / 5"
                        summary_badge.content.color = new_fg
                        await controller.set_trait(trait_k, avg_score)
                        page.update()

                    return on_pick

                circle_selector = build_likert_circles(
                    initial_value=init_q_val,
                    on_select=make_item_handler(qid, t_key, q_ids, q_val_text, trait_badge),
                )

                question_widgets.append(
                    ft.Container(
                        padding=ft.Padding.only(top=10),
                        content=ft.Column(
                            spacing=4,
                            controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Text(
                                            f"{qid} • {q['dimension']}",
                                            size=11,
                                            weight=ft.FontWeight.W_600,
                                            color=colors["muted_text"],
                                        ),
                                        q_val_text,
                                    ],
                                ),
                                ft.Text(q["prompt"], size=13, color=body_text_color),
                                circle_selector,
                            ],
                        ),
                    )
                )

            is_open = {"value": idx == 0}
            chevron = ft.Icon(
                ft.Icons.EXPAND_LESS if is_open["value"] else ft.Icons.EXPAND_MORE,
                color=colors["muted_text"],
            )

            accordion_body = ft.Container(
                visible=is_open["value"],
                padding=ft.Padding.only(left=14, right=14, bottom=14),
                content=ft.Column(
                    spacing=6,
                    controls=[
                        ft.Divider(height=6, color=colors["card_border"]),
                        *question_widgets,
                    ],
                ),
            )

            def make_toggle_handler(state_box: dict, body: ft.Container, icon: ft.Icon):
                def on_toggle(e):
                    state_box["value"] = not state_box["value"]
                    body.visible = state_box["value"]
                    icon.name = ft.Icons.EXPAND_LESS if state_box["value"] else ft.Icons.EXPAND_MORE
                    page.update()

                return on_toggle

            accordion_header = ft.Container(
                padding=14,
                ink=True,
                on_click=make_toggle_handler(is_open, accordion_body, chevron),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=8,
                    controls=[
                        ft.Column(
                            spacing=2,
                            expand=True,
                            controls=[
                                ft.Text(trait["label"], weight=ft.FontWeight.BOLD, size=15),
                                ft.Text(trait["hint"], size=12, color=colors["muted_text"]),
                            ],
                        ),
                        trait_badge,
                        chevron,
                    ],
                ),
            )

            controls.append(
                ft.Container(
                    border_radius=12,
                    bgcolor=colors["header_bg"],
                    border=ft.Border.all(1, colors["card_border"]),
                    content=ft.Column(
                        spacing=0,
                        controls=[accordion_header, accordion_body],
                    ),
                )
            )

        controls.append(ft.Container(height=4))
        return controls

    # ------------------------------------------------------------------
    # LAYER 3: Adaptive Follow-up Questions (Question-only UI)
    # ------------------------------------------------------------------
    def build_layer3_controls() -> list[ft.Control]:
        top_fields = controller.top_colleges()
        skills = controller.skill_catalog()
        latest_skills = controller.answers().get("skills", {}).get("values", {})
        saved_skills.update(latest_skills)

        field_summary: list[ft.Control] = []
        for idx, col in enumerate(top_fields, start=1):
            field_summary.append(
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(f"#{idx} {col['name']}", size=12, color=body_text_color, expand=True),
                        ft.Text(
                            f"{int(col.get('fit_pct', 0))}%",
                            size=12,
                            weight=ft.FontWeight.BOLD,
                            color=colors["accent_text"],
                        ),
                    ],
                )
            )

        controls: list[ft.Control] = [
            ft.Container(height=2),
            ft.Text("Follow-up Questions", size=18, weight=ft.FontWeight.BOLD),
            ft.Text(
                "Tap a circle on each statement from Disagree (1) to Agree (5) "
                "to help fine-tune your program recommendations.",
                size=12,
                color=colors["muted_text"],
            ),
            ft.Container(
                padding=12,
                border_radius=10,
                bgcolor=colors["info_bg"],
                border=ft.Border.all(1, colors["info_border"]),
                content=ft.Column(
                    spacing=4,
                    controls=[
                        ft.Text(
                            "Top Matched Academic Fields",
                            weight=ft.FontWeight.BOLD,
                            size=13,
                            color=colors["accent_text"],
                        ),
                        *field_summary,
                    ],
                ),
            ),
        ]

        for q_idx, sk in enumerate(skills, start=1):
            s_key = sk["key"]
            answered = s_key in saved_skills
            init_val = int(saved_skills[s_key]) if answered else None
            prompt_text = resolve_skill_prompt(sk)

            badge_bg, badge_fg = score_badge_style(init_val or 3, rated=answered)
            skill_badge = ft.Container(
                padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                border_radius=10,
                bgcolor=badge_bg,
                content=ft.Text(
                    f"{init_val} / 5" if answered else "Unrated",
                    size=11,
                    weight=ft.FontWeight.BOLD,
                    color=badge_fg,
                ),
            )

            question_card = ft.Container(
                padding=14,
                border_radius=12,
                bgcolor=colors["header_bg"],
                border=ft.Border.all(
                    1,
                    colors["info_border"] if answered else colors["card_border"],
                ),
            )

            def make_skill_handler(skill_k: str, summary_badge: ft.Container, card_box: ft.Container):
                async def on_pick(val: int):
                    saved_skills[skill_k] = val
                    new_bg, new_fg = score_badge_style(val, rated=True)
                    summary_badge.bgcolor = new_bg
                    summary_badge.content.value = f"{val} / 5"
                    summary_badge.content.color = new_fg
                    card_box.border = ft.Border.all(1, colors["info_border"])
                    await controller.set_skill(skill_k, val)
                    page.update()

                return on_pick

            circle_selector = build_likert_circles(
                initial_value=init_val,
                on_select=make_skill_handler(s_key, skill_badge, question_card),
            )

            question_card.content = ft.Column(
                spacing=6,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.START,
                        spacing=8,
                        controls=[
                            ft.Text(
                                f"Q{q_idx}. {prompt_text}",
                                size=14,
                                weight=ft.FontWeight.W_500,
                                color=body_text_color,
                                expand=True,
                            ),
                            skill_badge,
                        ],
                    ),
                    circle_selector,
                ],
            )

            controls.append(question_card)

        controls.append(ft.Container(height=4))
        return controls

    # ------------------------------------------------------------------
    # Docked Bottom Navigation Controls
    # ------------------------------------------------------------------
    def build_bottom_controls(step: int) -> ft.Row:
        async def go_home(e):
            await on_home()

        async def go_step1(e):
            await controller.set_step(1)
            current_step["value"] = 1
            render_step()
            await reset_scroll()

        async def go_step2(e):
            await controller.set_step(2)
            current_step["value"] = 2
            render_step()
            await reset_scroll()

        async def go_step3(e):
            await controller.set_step(3)
            current_step["value"] = 3
            render_step()
            await reset_scroll()

        async def handle_submit(e):
            results = await controller.submit()
            on_results_ready(results)

        if step == 1:
            return ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.TextButton("Home", icon=ft.Icons.HOME_OUTLINED, on_click=go_home),
                    ft.FilledButton("Next: Traits", icon=ft.Icons.ARROW_FORWARD, on_click=go_step2),
                ],
            )
        if step == 2:
            return ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.OutlinedButton("Back", icon=ft.Icons.ARROW_BACK, on_click=go_step1),
                    ft.FilledButton("Next: Follow-up", icon=ft.Icons.ARROW_FORWARD, on_click=go_step3),
                ],
            )
        return ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.OutlinedButton("Back", icon=ft.Icons.ARROW_BACK, on_click=go_step2),
                ft.FilledButton("Get Recommendations", icon=ft.Icons.CHECK, on_click=handle_submit),
            ],
        )

    def render_step():
        step = current_step["value"]
        stepper_host.content = build_stepper(step)
        if step == 1:
            content_host.controls = build_layer1_controls()
        elif step == 2:
            content_host.controls = build_layer2_controls()
        else:
            content_host.controls = build_layer3_controls()
        bottom_bar.content = build_bottom_controls(step)
        page.update()

    render_step()
    return ft.Container(
        expand=True,
        content=ft.Column(
            spacing=0,
            expand=True,
            controls=[
                stepper_host,
                content_host,
                bottom_bar,
            ],
        ),
    )