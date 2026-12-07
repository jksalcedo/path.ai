import pytest

from app.model.entities import IntakeAnswers
from app.model.storage_repository import SQLiteStorageRepository


@pytest.mark.asyncio
async def test_answers_and_results_round_trip(storage_repository):
    answers = IntakeAnswers(step=3)
    answers.traits.set("creative", 5)
    payloads = [{"program": {"id": "bsit", "name": "Information Technology"}}]

    await storage_repository.save_answers(answers)
    await storage_repository.save_results(payloads)

    reopened = SQLiteStorageRepository(storage_repository.database_path)
    restored = await reopened.load_answers()
    assert restored is not None
    assert restored.step == 3
    assert restored.traits.values["creative"] == 5
    assert await reopened.load_results() == payloads


@pytest.mark.asyncio
async def test_expired_current_assessment_is_cleared_but_saved_plans_remain(
    storage_repository, monkeypatch
):
    now = 2_000_000_000
    monkeypatch.setattr("app.model.storage_repository.time.time", lambda: now)
    await storage_repository.save_answers(IntakeAnswers())
    await storage_repository.create_assessment(IntakeAnswers(), "saved-plan")
    monkeypatch.setattr(
        "app.model.storage_repository.time.time",
        lambda: now + SQLiteStorageRepository.TTL_SECONDS + 1,
    )

    assert await storage_repository.purge_if_expired() is True
    assert await storage_repository.has_saved() is False
    assert await storage_repository.get_assessment("saved-plan") is not None


@pytest.mark.asyncio
async def test_assessment_and_recommendation_deletes_can_be_undone(storage_repository):
    assessment_id = await storage_repository.create_assessment(
        IntakeAnswers(), "assessment-1"
    )
    await storage_repository.update_assessment_details(
        assessment_id, {"student_alias": "Student A"}
    )
    recommendation_id = await storage_repository.create_saved_recommendation(
        assessment_id,
        {
            "program": {"id": "bsit", "name": "Information Technology"},
            "college": {"id": "computing", "name": "Computing"},
            "match_pct": 87,
        },
    )

    assert await storage_repository.soft_delete_saved_recommendation(
        recommendation_id
    )
    assert await storage_repository.search_saved_recommendations(
        assessment_id=assessment_id
    ) == []
    assert await storage_repository.undo_last_action()
    assert len(
        await storage_repository.search_saved_recommendations(
            assessment_id=assessment_id
        )
    ) == 1

    assert await storage_repository.soft_delete_assessment(assessment_id)
    assert await storage_repository.search_assessments() == []
    assert await storage_repository.undo_last_action()
    restored = await storage_repository.get_assessment(assessment_id)
    assert restored is not None
    assert restored["details"]["student_alias"] == "Student A"
