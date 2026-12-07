import pytest

from app.model.storage_repository import SQLiteStorageRepository


@pytest.fixture
def storage_repository(tmp_path):
    return SQLiteStorageRepository(tmp_path / "test_pathai.db")
