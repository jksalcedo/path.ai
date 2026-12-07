import sqlite3

import pytest

from app.model.entities import IntakeAnswers
from app.model.storage_repository import SQLiteStorageRepository
from app.view.flet_storage_adapter import FletStorageAdapter


@pytest.mark.asyncio
async def test_assessments_support_crud_search_and_filters(storage_repository):
    answers = IntakeAnswers(step=2)
    answers.profile.strand = "STEM"
    assessment_id = await storage_repository.create_assessment(answers, "assessment-1")

    created = await storage_repository.get_assessment(assessment_id)
    assert created["answers"]["profile"]["strand"] == "STEM"
    assert created["step"] == 2
    assert await storage_repository.search_assessments(query="STEM", step=2)
    assert await storage_repository.search_assessments(query="' OR 1=1 --") == []

    answers.step = 3
    assert await storage_repository.update_assessment(assessment_id, answers) is True
    assert (await storage_repository.get_assessment(assessment_id))["step"] == 3
    assert await storage_repository.delete_assessment(assessment_id) is True
    assert await storage_repository.get_assessment(assessment_id) is None
    assert await storage_repository.delete_assessment(assessment_id) is False


@pytest.mark.asyncio
async def test_saved_recommendations_crud_search_and_cascade(storage_repository):
    assessment_id = await storage_repository.create_assessment({}, "assessment-1")
    second_assessment_id = await storage_repository.create_assessment({}, "assessment-2")
    payload = {
        "degree": {"id": "bsit", "name": "Information Technology"},
        "college": {"id": "cics", "name": "Computing"},
        "match_pct": 92,
    }
    recommendation_id = await storage_repository.create_saved_recommendation(
        assessment_id, payload
    )

    saved = await storage_repository.get_saved_recommendation(recommendation_id)
    assert saved["payload"] == payload
    assert len(await storage_repository.search_saved_recommendations(
        assessment_id=assessment_id,
        query="Information",
        college_id="cics",
        min_match_pct=90,
    )) == 1
    assert await storage_repository.search_saved_recommendations(
        assessment_id=second_assessment_id
    ) == []

    updated_payload = {**payload, "match_pct": 72}
    assert await storage_repository.update_saved_recommendation(
        recommendation_id, updated_payload
    )
    assert (await storage_repository.get_saved_recommendation(recommendation_id))[
        "match_pct"
    ] == 72
    assert await storage_repository.delete_saved_recommendation(recommendation_id)
    assert await storage_repository.get_saved_recommendation(recommendation_id) is None

    cascade_id = await storage_repository.create_saved_recommendation(
        assessment_id, payload
    )
    assert await storage_repository.delete_assessment(assessment_id)
    assert await storage_repository.get_saved_recommendation(cascade_id) is None


@pytest.mark.asyncio
async def test_foreign_keys_are_enabled_and_only_two_tables_exist(storage_repository):
    with pytest.raises(sqlite3.IntegrityError):
        await storage_repository.create_saved_recommendation("missing-assessment", {})

    with sqlite3.connect(storage_repository.database_path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = ? AND name NOT LIKE ?",
                ("table", "sqlite_%"),
            )
        }
    assert tables == {"assessments", "saved_recommendations"}


@pytest.mark.asyncio
async def test_expired_current_assessment_and_recommendations_are_cleared(
    storage_repository, monkeypatch
):
    now = 2_000_000_000
    monkeypatch.setattr("app.model.storage_repository.time.time", lambda: now)
    await storage_repository.create_assessment({}, "current")
    await storage_repository.create_saved_recommendation("current", {})
    monkeypatch.setattr(
        "app.model.storage_repository.time.time",
        lambda: now + SQLiteStorageRepository.TTL_SECONDS + 1,
    )

    assert await storage_repository.purge_if_expired()
    assert await storage_repository.has_saved() is False
    assert await storage_repository.search_saved_recommendations() == []


def test_flet_adapter_uses_application_storage_directory(tmp_path, monkeypatch):
    monkeypatch.setenv("FLET_APP_STORAGE_DATA", str(tmp_path))

    storage = FletStorageAdapter()

    assert storage.database_path == tmp_path / "pathai.sqlite3"


def test_flet_adapter_requires_application_storage_directory(monkeypatch):
    monkeypatch.delenv("FLET_APP_STORAGE_DATA", raising=False)

    with pytest.raises(RuntimeError, match="FLET_APP_STORAGE_DATA"):
        FletStorageAdapter()
