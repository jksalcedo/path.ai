"""Computed assessment, workflow, and academic cluster affinity summary view (DataTable)."""

import inspect

import flet as ft

from app.view.saved_plans_view import WORKFLOW_STATES, _get_fallback_bucket
from app.view.theme import is_dark, palette


async def build_summary_view(
    page: ft.Page,
    controller,
    on_go_intake,
    on_view_results,
) -> ft.Container:
    colors = palette(page)
    dark = is_dark(page)
    body_text_color = ft.Colors.GREY_200 if dark else ft.Colors.GREY_900

    saved = controller.answers()
    saved_traits = saved.get("traits", {}).get("values", {})
    saved_skills = saved.get("skills", {}).get("values", {})
    saved_results = await controller.last_results()

    # Fetch saved plans for workflow status counts
    if hasattr(controller, "list_assessments"):
        res = controller.list_assessments()
        assessments = await res if inspect.isawaitable(res) else list(res)
    else:
        assessments = list(_get_fallback_bucket(controller)["assessments"])

    status_counts = {st: 0 for st in WORKFLOW_STATES}
    total_shortlisted_programs = 0
    for rec in assessments:
        st = rec.get("status", "Draft")
        if st in status_counts:
            status_counts[st] += 1
        total_shortlisted_programs += len(rec.get("items", []))

    trait_catalog = list(controller.trait_catalog())
    total_traits = len(trait_catalog)
    rated_traits_count = len(saved_traits)
    rated_skills_count = len(saved_skills)

    # Merge top_colleges() fit percentages with the full 13-cluster catalog
    top_map = {
        col["id"]: int(col.get("fit_pct", 0))
        for col in controller.top_colleges()
    }
    raw_colleges = controller.college_catalog() if hasattr(controller, "college_catalog") else []
    all_colleges = await raw_colleges if inspect.isawaitable(raw_colleges) else list(raw_colleges)

    ranked_clusters: list[dict] = []
    for col in all_colleges:
        cid = col.get("id", "")
        weights = col.get("trait_weights", {})
        primary_traits = [
            k.capitalize()
            for k, w in sorted(weights.items(), key=lambda kv: kv[1], reverse=True)
            if w >= 2
        ]
        ranked_clusters.append(
            {
                "name": col.get("name", cid),
                "primary_traits": ", ".join(primary_traits[:3]) or "Balanced",
                "fit_pct": top_map.get(cid, 0),
            }
        )

    ranked_clusters.sort(key=lambda item: (-item["fit_pct"], item["name"]))
    top_cluster_name = (
        ranked_clusters[0]["name"]
        if ranked_clusters and ranked_clusters[0]["fit_pct"] > 0
        else "Not yet rated"
    )
    top_cluster_pct = (
        f"{ranked_clusters[0]['fit_pct']}% Fit"
        if ranked_clusters and ranked_clusters[0]["fit_pct"] > 0
        else "Complete Step 2"
    )

    def kpi_card(title: str, value: str, subtitle: str, icon_name: str) -> ft.Container:
        return ft.Container(
            col={"xs": 12, "sm": 6, "lg": 3},
            padding=14,
            border_radius=12,
            bgcolor=colors["header_bg"],
            border=ft.Border.all(1, colors["card_border"]),
            content=ft.Column(
                spacing=4,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(title, size=11, weight=ft.FontWeight.W_600, color=colors["muted_text"]),
                            ft.Icon(icon_name, size=18, color=colors["accent_text"]),
                        ],
                    ),
                    ft.Text(value, size=18, weight=ft.FontWeight.BOLD, color=body_text_color),
                    ft.Text(subtitle, size=11, color=colors["accent_text"]),
                ],
            ),
        )

    kpi_grid = ft.ResponsiveRow(
        spacing=10,
        run_spacing=10,
        controls=[
            kpi_card(
                "Saved Plans",
                f"{len(assessments)} Plans",
                f"{total_shortlisted_programs} shortlisted programs",
                ft.Icons.BOOKMARK_ADDED_OUTLINED,
            ),
            kpi_card(
                "Traits Assessed",
                f"{rated_traits_count} / {total_traits}",
                f"{rated_skills_count} follow-up items rated",
                ft.Icons.PSYCHOLOGY_OUTLINED,
            ),
            kpi_card(
                "Top Field Match",
                top_cluster_pct,
                top_cluster_name,
                ft.Icons.TRENDING_UP,
            ),
            kpi_card(
                "CamSur Coverage",
                f"{len(all_colleges)} Clusters",
                "26 HEIs • 87 Programs",
                ft.Icons.SCHOOL_OUTLINED,
            ),
        ],
    )

    # Table 1: Saved Plans by Workflow State
    total_plans = max(1, len(assessments))
    workflow_rows = [
        ft.DataRow(
            cells=[
                ft.DataCell(ft.Text(st, size=12, weight=ft.FontWeight.W_600, color=body_text_color)),
                ft.DataCell(ft.Text(str(status_counts[st]), size=12, color=body_text_color)),
                ft.DataCell(
                    ft.Text(
                        f"{int(round((status_counts[st] / total_plans) * 100))}%"
                        if assessments
                        else "0%",
                        size=12,
                        color=colors["accent_text"],
                    )
                ),
            ]
        )
        for st in WORKFLOW_STATES
    ]

    workflow_table = ft.DataTable(
        heading_row_color=colors["info_bg"],
        border=ft.Border.all(1, colors["card_border"]),
        border_radius=10,
        column_spacing=24,
        columns=[
            ft.DataColumn(ft.Text("Workflow State", size=12, weight=ft.FontWeight.BOLD, color=colors["accent_text"])),
            ft.DataColumn(ft.Text("Plan Count", size=12, weight=ft.FontWeight.BOLD, color=colors["accent_text"]), numeric=True),
            ft.DataColumn(ft.Text("Share", size=12, weight=ft.FontWeight.BOLD, color=colors["accent_text"]), numeric=True),
        ],
        rows=workflow_rows,
    )

    # Table 2: 13-Cluster Academic Fit Breakdown
    cluster_rows: list[ft.DataRow] = []
    for idx, entry in enumerate(ranked_clusters, start=1):
        pct = entry["fit_pct"]
        pct_text = f"{pct}%" if pct > 0 else "—"
        cluster_rows.append(
            ft.DataRow(
                cells=[
                    ft.DataCell(ft.Text(f"#{idx}", size=12, weight=ft.FontWeight.BOLD, color=body_text_color)),
                    ft.DataCell(ft.Text(entry["name"], size=12, color=body_text_color)),
                    ft.DataCell(ft.Text(entry["primary_traits"], size=11, color=colors["muted_text"])),
                    ft.DataCell(
                        ft.Text(
                            pct_text,
                            size=12,
                            weight=ft.FontWeight.BOLD,
                            color=colors["accent_text"] if pct > 0 else colors["muted_text"],
                        )
                    ),
                ]
            )
        )

    cluster_table = ft.DataTable(
        heading_row_color=colors["info_bg"],
        border=ft.Border.all(1, colors["card_border"]),
        border_radius=10,
        column_spacing=18,
        columns=[
            ft.DataColumn(ft.Text("Rank", size=12, weight=ft.FontWeight.BOLD, color=colors["accent_text"])),
            ft.DataColumn(ft.Text("Academic Cluster", size=12, weight=ft.FontWeight.BOLD, color=colors["accent_text"])),
            ft.DataColumn(ft.Text("Key Rubric Traits", size=12, weight=ft.FontWeight.BOLD, color=colors["accent_text"])),
            ft.DataColumn(ft.Text("Fit Score", size=12, weight=ft.FontWeight.BOLD, color=colors["accent_text"]), numeric=True),
        ],
        rows=cluster_rows,
    )

    def go_intake(e):
        on_go_intake()

    def go_results(e):
        on_view_results(saved_results)

    action_row: list[ft.Control] = [
        ft.OutlinedButton("Edit Assessment", icon=ft.Icons.EDIT_OUTLINED, on_click=go_intake),
    ]
    if saved_results:
        action_row.append(
            ft.FilledButton("View Top 3 Programs", icon=ft.Icons.LIST_ALT_ROUNDED, on_click=go_results)
        )

    return ft.Container(
        expand=True,
        content=ft.Column(
            scroll=ft.ScrollMode.AUTO,
            expand=True,
            spacing=14,
            controls=[
                ft.Text("Assessment & Field Fit Summary", size=20, weight=ft.FontWeight.BOLD),
                ft.Text(
                    "Computed totals across saved plans and your current trait profile across all 13 Camarines Sur clusters.",
                    size=12,
                    color=colors["muted_text"],
                ),
                kpi_grid,
                ft.Text("Saved Plans by Workflow Status", size=15, weight=ft.FontWeight.BOLD),
                ft.Container(
                    border_radius=10,
                    bgcolor=colors["header_bg"],
                    content=ft.Row(scroll=ft.ScrollMode.AUTO, controls=[workflow_table]),
                ),
                ft.Text("Cluster Affinity Breakdown", size=15, weight=ft.FontWeight.BOLD),
                ft.Container(
                    border_radius=10,
                    bgcolor=colors["header_bg"],
                    content=ft.Row(scroll=ft.ScrollMode.AUTO, controls=[cluster_table]),
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=action_row,
                ),
            ],
        ),
    )