"""Resolve the SQLite database location from Flet's application storage."""
import os
from pathlib import Path

from app.model.storage_repository import SQLiteStorageRepository


class FletStorageAdapter(SQLiteStorageRepository):
    DATABASE_FILENAME = "pathai.sqlite3"

    def __init__(self):
        storage_directory = os.environ.get("FLET_APP_STORAGE_DATA")
        if not storage_directory:
            raise RuntimeError(
                "FLET_APP_STORAGE_DATA is not set; launch Path.AI through Flet "
                "to initialize local storage."
            )
        super().__init__(Path(storage_directory) / self.DATABASE_FILENAME)
