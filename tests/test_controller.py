import json

import pytest

from app.controller.pathai_controller import PathAIController
from app.model.dataset_repository import DatasetRepository


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("requested_step", "expected_step"),
    [(0, 1), (1, 1), (2, 2), (3, 3), (4, 3)],
)
async def test_controller_clamps_and_persists_valid_intake_steps(
    storage_repository, requested_step, expected_step
):
    controller = PathAIController(storage_repository)
    await controller.initialize()

    await controller.set_step(requested_step)

    assert controller.answers()["step"] == expected_step
    restored = PathAIController(storage_repository)
    await restored.initialize()
    assert restored.answers()["step"] == expected_step


@pytest.mark.asyncio
async def test_controller_persists_answers_and_submitted_results(storage_repository):
    controller = PathAIController(storage_repository)
    await controller.initialize()

    await controller.set_trait("analytical", 5)
    await controller.set_profile(strand="STEM")
    await controller.set_preferences(prefers_tuition_free=True)
    results = await controller.submit()

    restored = PathAIController(storage_repository)
    await restored.initialize()
    answers = restored.answers()

    assert answers["traits"]["values"]["analytical"] == 5
    assert answers["profile"]["strand"] == "STEM"
    assert answers["preferences"]["prefers_tuition_free"] is True
    assert await restored.last_results() == json.loads(json.dumps(results))


@pytest.mark.asyncio
async def test_controller_persists_skill_answers_without_degree_skill_weights(
    storage_repository,
):
    controller = PathAIController(storage_repository)
    await controller.initialize()
    all_college_ids = [college["id"] for college in controller.college_catalog()]
    skills = controller.skill_catalog(all_college_ids)
    for skill in skills:
        await controller.set_skill(skill["key"], 5)

    assert all(
        controller.answers()["skills"]["values"][skill["key"]] == 5
        for skill in skills
    )
    results = await controller.submit()

    assert results
    assert all(result["fit_basis"] == "traits" for result in results)


@pytest.mark.asyncio
async def test_controller_rejects_unknown_skills(storage_repository):
    controller = PathAIController(storage_repository)
    await controller.initialize()

    with pytest.raises(ValueError, match="Unknown skill"):
        await controller.set_skill("not-a-skill", 3)


@pytest.mark.asyncio
async def test_assessment_workflow_and_undo_persist(storage_repository):
    controller = PathAIController(storage_repository)
    await controller.initialize()
    await controller.set_step(2)
    assessment_id = storage_repository.CURRENT_ASSESSMENT_ID

    await controller.transition_assessment_status(assessment_id, "Completed")
    with pytest.raises(ValueError, match=r"\[ERR-WF-001\] Invalid transition"):
        await controller.transition_assessment_status(assessment_id, "Archived")
    await controller.transition_assessment_status(assessment_id, "Reviewed")
    await controller.transition_assessment_status(assessment_id, "Archived")

    restored = PathAIController(storage_repository)
    await restored.initialize()
    assert restored._undo_stack
    assert await restored.undo_last_action()
    assessment = await storage_repository.get_assessment(assessment_id)
    assert assessment["status"] == "Reviewed"
    assert await restored.undo_last_action()
    assert (await storage_repository.get_assessment(assessment_id))["status"] == "Completed"
    assert await restored.undo_last_action()
    assessment = await storage_repository.get_assessment(assessment_id)
    assert assessment["status"] == "Draft"

    recommendation_id = (
        await restored.save_recommendation_plan(
            [{"degree": {"id": "bsit", "name": "Information Technology"},
              "college": {"id": "computing", "name": "Computing"},
              "match_pct": 87}]
        )
    )[0]
    assert await restored.delete_recommendation(recommendation_id)
    assert await storage_repository.search_saved_recommendations() == []
    assert await restored.delete_assessment(assessment_id)
    assert await restored.search_assessments() == []

    restarted = PathAIController(storage_repository)
    await restarted.initialize()
    assert await restarted.undo_last_action()
    assert await restarted.search_assessments()
    assert await restarted.undo_last_action()
    assert await storage_repository.search_saved_recommendations()
