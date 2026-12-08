import json

import pytest

from app.controller.pathai_controller import PathAIController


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
async def test_controller_can_submit_before_any_answers_are_saved(storage_repository):
    controller = PathAIController(storage_repository)
    await controller.initialize()

    results = await controller.submit()

    assert results
    assert await controller.last_results() == json.loads(json.dumps(results))


@pytest.mark.asyncio
async def test_controller_uses_skill_answers_when_submitting(storage_repository):
    controller = PathAIController(storage_repository)
    await controller.initialize()
    all_college_ids = [college["id"] for college in controller.college_catalog()]
    for skill in controller.skill_catalog(all_college_ids):
        await controller.set_skill(skill["key"], 5)

    results = await controller.submit()

    assert results
    assert all(result["fit_basis"] == "skills" for result in results)


@pytest.mark.asyncio
async def test_controller_rejects_unknown_skills(storage_repository):
    controller = PathAIController(storage_repository)
    await controller.initialize()

    with pytest.raises(ValueError, match="Unknown skill"):
        await controller.set_skill("not-a-skill", 3)


@pytest.mark.asyncio
async def test_saved_plan_workflow_is_persisted_and_undoable(storage_repository):
    controller = PathAIController(storage_repository)
    await controller.initialize()
    await controller.set_preferences(location="Naga City", prefers_tuition_free=True)
    assessment_id = await controller.save_assessment_with_results(
        "Student A",
        "Shortlist notes",
        [
            {
                "program": {"id": "bsit", "name": "Information Technology"},
                "college": {"id": "computing", "name": "Computing"},
                "match_pct": 87,
                "heis": [
                    {
                        "name": "Camarines Sur Polytechnic Colleges",
                        "campus": "Nabua",
                    }
                ],
            }
        ],
    )

    plans = await controller.list_assessments()
    assert len(plans) == 1
    assert plans[0]["id"] == assessment_id
    assert plans[0]["status"] == "Completed"
    assert plans[0]["preferred_municipality"] == "Naga City"
    assert plans[0]["prefers_tuition_free"] is True
    assert plans[0]["items"][0]["degree_name"] == "Information Technology"

    succeeded, _ = await controller.transition_assessment_status(
        assessment_id, "Reviewed"
    )
    assert succeeded
    undone, message = await controller.undo_last_action()
    assert undone
    assert message == "Restored previous workflow status."
    assert (await controller.list_assessments())[0]["status"] == "Completed"


@pytest.mark.asyncio
async def test_controller_reports_when_there_is_nothing_to_undo(storage_repository):
    controller = PathAIController(storage_repository)
    await controller.initialize()

    undone, message = await controller.undo_last_action()

    assert not undone
    assert message == "Nothing to undo."
