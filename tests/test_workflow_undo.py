import pytest

from app.model.entities import IntakeAnswers


@pytest.mark.asyncio
async def test_assessment_follows_all_valid_status_transitions(storage_repository):
    assessment_id = await storage_repository.create_assessment(IntakeAnswers())

    for status in ("Completed", "Reviewed", "Archived"):
        previous_status = await storage_repository.transition_assessment_status(
            assessment_id, status
        )
        assert previous_status is not None
        assessment = await storage_repository.get_assessment(assessment_id)
        assert assessment is not None
        assert assessment["status"] == status


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("starting_status", "target_status"),
    [("Draft", "Reviewed"), ("Draft", "Archived"), ("Archived", "Draft")],
)
async def test_invalid_transitions_raise_workflow_error(
    storage_repository, starting_status, target_status
):
    assessment_id = await storage_repository.create_assessment(IntakeAnswers())
    if starting_status == "Archived":
        for status in ("Completed", "Reviewed", "Archived"):
            await storage_repository.transition_assessment_status(
                assessment_id, status
            )

    with pytest.raises(ValueError, match=r"\[ERR-WF-001\]"):
        await storage_repository.transition_assessment_status(
            assessment_id, target_status
        )


@pytest.mark.asyncio
async def test_undo_restores_deleted_parent_and_child_records(storage_repository):
    assessment_id = await storage_repository.create_assessment(
        IntakeAnswers(), "undo-parent"
    )
    recommendation_id = await storage_repository.create_saved_recommendation(
        assessment_id,
        {
            "degree": {"name": "Synthetic Degree"},
            "college": {"name": "Synthetic College"},
            "match_pct": 84,
        },
    )
    assert await storage_repository.soft_delete_saved_recommendation(
        recommendation_id
    )
    assert await storage_repository.soft_delete_assessment(assessment_id)

    assert await storage_repository.search_assessments() == []
    assert await storage_repository.search_saved_recommendations() == []

    parent_delete = await storage_repository.undo_last_action()
    assert parent_delete is not None
    assert parent_delete["type"] == "assessment_delete"
    assert await storage_repository.get_assessment(assessment_id) is not None
    assert await storage_repository.search_saved_recommendations() == []

    recommendation_delete = await storage_repository.undo_last_action()
    assert recommendation_delete is not None
    assert recommendation_delete["type"] == "recommendation_delete"
    restored = await storage_repository.search_saved_recommendations(
        assessment_id=assessment_id
    )
    assert [item["id"] for item in restored] == [recommendation_id]


@pytest.mark.asyncio
async def test_undo_reverts_assessment_status_in_sqlite(storage_repository):
    assessment_id = await storage_repository.create_assessment(IntakeAnswers())
    await storage_repository.transition_assessment_status(assessment_id, "Completed")
    completed = await storage_repository.get_assessment(assessment_id)
    assert completed is not None
    assert completed["status"] == "Completed"

    action = await storage_repository.undo_last_action()

    assert action is not None
    assert action["type"] == "status_transition"
    restored = await storage_repository.get_assessment(assessment_id)
    assert restored is not None
    assert restored["status"] == "Draft"
