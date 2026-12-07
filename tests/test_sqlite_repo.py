import pytest

from app.model.entities import IntakeAnswers


@pytest.mark.asyncio
async def test_assessment_create_read_and_update(storage_repository):
    assessment_id = await storage_repository.create_assessment(
        IntakeAnswers(), "synthetic-assessment"
    )

    created = await storage_repository.get_assessment(assessment_id)
    assert created is not None
    assert created["status"] == "Draft"
    assert created["answers"]["step"] == 1

    assert await storage_repository.update_assessment(
        assessment_id, {"step": 3, "profile": {"strand": "STEM"}}
    )
    updated = await storage_repository.get_assessment(assessment_id)
    assert updated is not None
    assert updated["step"] == 3
    assert updated["answers"]["profile"]["strand"] == "STEM"


@pytest.mark.asyncio
async def test_saved_recommendation_create_read_update_and_delete(storage_repository):
    assessment_id = await storage_repository.create_assessment(
        IntakeAnswers(), "recommendation-parent"
    )
    payload = {
        "degree": {"id": "synthetic-degree", "name": "Synthetic Degree"},
        "college": {"id": "synthetic-college", "name": "Synthetic College"},
        "match_pct": 72,
    }

    recommendation_id = await storage_repository.create_saved_recommendation(
        assessment_id, payload
    )
    created = await storage_repository.get_saved_recommendation(recommendation_id)
    assert created is not None
    assert created["assessment_id"] == assessment_id
    assert created["degree_name"] == "Synthetic Degree"
    assert created["match_pct"] == 72

    updated_payload = {
        **payload,
        "degree": {"id": "synthetic-degree", "name": "Updated Synthetic Degree"},
        "match_pct": 91,
    }
    assert await storage_repository.update_saved_recommendation(
        recommendation_id, updated_payload
    )
    updated = await storage_repository.get_saved_recommendation(recommendation_id)
    assert updated is not None
    assert updated["degree_name"] == "Updated Synthetic Degree"
    assert updated["match_pct"] == 91

    assert await storage_repository.delete_saved_recommendation(recommendation_id)
    assert await storage_repository.get_saved_recommendation(recommendation_id) is None


@pytest.mark.asyncio
async def test_foreign_keys_are_enabled_and_parent_delete_cascades(storage_repository):
    assessment_id = await storage_repository.create_assessment(
        IntakeAnswers(), "cascade-parent"
    )
    recommendation_id = await storage_repository.create_saved_recommendation(
        assessment_id, {"degree": {"name": "Synthetic Degree"}, "match_pct": 80}
    )

    with storage_repository._connect() as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        connection.execute("DELETE FROM assessments WHERE id = ?", (assessment_id,))

    assert (
        await storage_repository.get_saved_recommendation(recommendation_id) is None
    )


@pytest.mark.asyncio
async def test_assessment_and_recommendation_queries_filter_by_text_and_status(
    storage_repository,
):
    reviewed_id = await storage_repository.create_assessment(
        IntakeAnswers(), "reviewed-synthetic"
    )
    await storage_repository.update_assessment_details(
        reviewed_id, {"student_alias": "Synthetic Student Alpha"}
    )
    await storage_repository.transition_assessment_status(reviewed_id, "Completed")
    await storage_repository.transition_assessment_status(reviewed_id, "Reviewed")
    await storage_repository.create_saved_recommendation(
        reviewed_id,
        {
            "degree": {"id": "synthetic-a", "name": "Synthetic Computing"},
            "college": {"id": "computing", "name": "Synthetic College"},
            "match_pct": 86,
        },
    )

    draft_id = await storage_repository.create_assessment(
        IntakeAnswers(), "draft-synthetic"
    )
    await storage_repository.update_assessment_details(
        draft_id, {"student_alias": "Synthetic Student Beta"}
    )

    assessments = await storage_repository.search_assessments(
        query="Alpha", status="Reviewed"
    )
    assert [assessment["id"] for assessment in assessments] == [reviewed_id]
    assert await storage_repository.search_assessments(status="Draft") == [
        await storage_repository.get_assessment(draft_id)
    ]

    recommendations = await storage_repository.search_saved_recommendations(
        assessment_id=reviewed_id,
        query="Computing",
        college_id="computing",
        min_match_pct=80,
        max_match_pct=90,
    )
    assert len(recommendations) == 1
    assert recommendations[0]["match_pct"] == 86
    assert (
        await storage_repository.search_saved_recommendations(
            query="Computing", min_match_pct=90
        )
        == []
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("target", ["assessments", "recommendations"])
async def test_search_query_is_parameterized_against_sql_injection(
    storage_repository, target
):
    assessment_id = await storage_repository.create_assessment(
        IntakeAnswers(), "injection-parent"
    )
    await storage_repository.create_saved_recommendation(
        assessment_id,
        {
            "degree": {"name": "Synthetic Degree"},
            "college": {"name": "Synthetic College"},
            "match_pct": 80,
        },
    )
    injection = "'; DROP TABLE assessments; --"

    if target == "assessments":
        assert await storage_repository.search_assessments(query=injection) == []
    else:
        assert (
            await storage_repository.search_saved_recommendations(query=injection)
            == []
        )

    with storage_repository._connect() as connection:
        table_names = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = ?", ("table",)
            )
        }
    assert {"assessments", "saved_recommendations"} <= table_names
    assert await storage_repository.get_assessment(assessment_id) is not None
