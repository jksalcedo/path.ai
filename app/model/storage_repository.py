"""SQLite persistence for assessments and their saved recommendations."""
from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import List, Optional, Union

from app.model.entities import IntakeAnswers, Preferences, StudentProfile


class SQLiteStorageRepository:
    CURRENT_ASSESSMENT_ID = "current"
    TTL_SECONDS = 30 * 24 * 60 * 60

    def __init__(self, database_path: Union[str, Path]):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS assessments (
                    id TEXT PRIMARY KEY,
                    answers_json TEXT NOT NULL,
                    step INTEGER NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    last_active REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS saved_recommendations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    assessment_id TEXT NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
                    payload_json TEXT NOT NULL,
                    degree_id TEXT,
                    degree_name TEXT NOT NULL DEFAULT '',
                    college_id TEXT,
                    college_name TEXT NOT NULL DEFAULT '',
                    match_pct INTEGER,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_assessments_updated
                    ON assessments(updated_at);
                CREATE INDEX IF NOT EXISTS idx_saved_recommendations_assessment
                    ON saved_recommendations(assessment_id);
                CREATE INDEX IF NOT EXISTS idx_saved_recommendations_filter
                    ON saved_recommendations(college_id, match_pct);
                """
            )

    @staticmethod
    def _answers_dict(answers: Union[IntakeAnswers, dict]) -> dict:
        data = answers.to_dict() if isinstance(answers, IntakeAnswers) else answers
        if not isinstance(data, dict):
            raise TypeError("Assessment answers must be an IntakeAnswers instance or dict")
        return data

    @staticmethod
    def _assessment_dict(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "answers": json.loads(row["answers_json"]),
            "step": row["step"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "last_active": row["last_active"],
        }

    @staticmethod
    def _recommendation_columns(payload: dict) -> tuple:
        degree = payload.get("degree") or {}
        college = payload.get("college") or {}
        match_pct = payload.get("match_pct")
        if match_pct is not None:
            match_pct = int(match_pct)
        return (
            degree.get("id"),
            degree.get("name", ""),
            college.get("id"),
            college.get("name", ""),
            match_pct,
        )

    @staticmethod
    def _recommendation_dict(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "assessment_id": row["assessment_id"],
            "payload": json.loads(row["payload_json"]),
            "degree_id": row["degree_id"],
            "degree_name": row["degree_name"],
            "college_id": row["college_id"],
            "college_name": row["college_name"],
            "match_pct": row["match_pct"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    async def create_assessment(
        self, answers: Union[IntakeAnswers, dict], assessment_id: Optional[str] = None
    ) -> str:
        data = self._answers_dict(answers)
        assessment_id = assessment_id or str(uuid.uuid4())
        now = time.time()
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO assessments
                   (id, answers_json, step, created_at, updated_at, last_active)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (assessment_id, json.dumps(data), int(data.get("step", 1)), now, now, now),
            )
        return assessment_id

    async def get_assessment(self, assessment_id: str) -> Optional[dict]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM assessments WHERE id = ?", (assessment_id,)
            ).fetchone()
        return self._assessment_dict(row) if row else None

    async def update_assessment(self, assessment_id: str, answers: Union[IntakeAnswers, dict]) -> bool:
        data = self._answers_dict(answers)
        now = time.time()
        with self._connect() as connection:
            cursor = connection.execute(
                """UPDATE assessments
                   SET answers_json = ?, step = ?, updated_at = ?, last_active = ?
                   WHERE id = ?""",
                (json.dumps(data), int(data.get("step", 1)), now, now, assessment_id),
            )
        return cursor.rowcount > 0

    async def delete_assessment(self, assessment_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM assessments WHERE id = ?", (assessment_id,)
            )
        return cursor.rowcount > 0

    async def search_assessments(
        self,
        query: Optional[str] = None,
        step: Optional[int] = None,
        updated_after: Optional[float] = None,
        updated_before: Optional[float] = None,
        limit: int = 100,
    ) -> List[dict]:
        clauses = []
        parameters = []
        if query:
            clauses.append("answers_json LIKE ?")
            parameters.append(f"%{query}%")
        if step is not None:
            clauses.append("step = ?")
            parameters.append(int(step))
        if updated_after is not None:
            clauses.append("updated_at >= ?")
            parameters.append(float(updated_after))
        if updated_before is not None:
            clauses.append("updated_at <= ?")
            parameters.append(float(updated_before))
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        parameters.append(max(1, int(limit)))
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM assessments{where} ORDER BY updated_at DESC LIMIT ?",
                parameters,
            ).fetchall()
        return [self._assessment_dict(row) for row in rows]

    async def create_saved_recommendation(self, assessment_id: str, payload: dict) -> int:
        if not isinstance(payload, dict):
            raise TypeError("Recommendation payload must be a dict")
        now = time.time()
        columns = self._recommendation_columns(payload)
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO saved_recommendations
                   (assessment_id, payload_json, degree_id, degree_name, college_id,
                    college_name, match_pct, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (assessment_id, json.dumps(payload), *columns, now, now),
            )
        return int(cursor.lastrowid)

    async def get_saved_recommendation(self, recommendation_id: int) -> Optional[dict]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM saved_recommendations WHERE id = ?",
                (int(recommendation_id),),
            ).fetchone()
        return self._recommendation_dict(row) if row else None

    async def update_saved_recommendation(self, recommendation_id: int, payload: dict) -> bool:
        if not isinstance(payload, dict):
            raise TypeError("Recommendation payload must be a dict")
        now = time.time()
        columns = self._recommendation_columns(payload)
        with self._connect() as connection:
            cursor = connection.execute(
                """UPDATE saved_recommendations
                   SET payload_json = ?, degree_id = ?, degree_name = ?, college_id = ?,
                       college_name = ?, match_pct = ?, updated_at = ?
                   WHERE id = ?""",
                (json.dumps(payload), *columns, now, int(recommendation_id)),
            )
        return cursor.rowcount > 0

    async def delete_saved_recommendation(self, recommendation_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM saved_recommendations WHERE id = ?",
                (int(recommendation_id),),
            )
        return cursor.rowcount > 0

    async def search_saved_recommendations(
        self,
        assessment_id: Optional[str] = None,
        query: Optional[str] = None,
        college_id: Optional[str] = None,
        min_match_pct: Optional[int] = None,
        max_match_pct: Optional[int] = None,
        limit: int = 100,
    ) -> List[dict]:
        clauses = []
        parameters = []
        if assessment_id is not None:
            clauses.append("assessment_id = ?")
            parameters.append(assessment_id)
        if query:
            clauses.append("(degree_name LIKE ? OR college_name LIKE ?)")
            parameters.extend((f"%{query}%", f"%{query}%"))
        if college_id is not None:
            clauses.append("college_id = ?")
            parameters.append(college_id)
        if min_match_pct is not None:
            clauses.append("match_pct >= ?")
            parameters.append(int(min_match_pct))
        if max_match_pct is not None:
            clauses.append("match_pct <= ?")
            parameters.append(int(max_match_pct))
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        parameters.append(max(1, int(limit)))
        with self._connect() as connection:
            rows = connection.execute(
                f"""SELECT * FROM saved_recommendations{where}
                    ORDER BY match_pct DESC, id ASC LIMIT ?""",
                parameters,
            ).fetchall()
        return [self._recommendation_dict(row) for row in rows]

    async def touch(self) -> None:
        now = time.time()
        with self._connect() as connection:
            connection.execute(
                "UPDATE assessments SET last_active = ? WHERE id = ?",
                (now, self.CURRENT_ASSESSMENT_ID),
            )

    async def purge_if_expired(self) -> bool:
        assessment = await self.get_assessment(self.CURRENT_ASSESSMENT_ID)
        if assessment and time.time() - assessment["last_active"] > self.TTL_SECONDS:
            await self.delete_assessment(self.CURRENT_ASSESSMENT_ID)
            return True
        return False

    async def clear(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM assessments")

    async def has_saved(self) -> bool:
        return await self.get_assessment(self.CURRENT_ASSESSMENT_ID) is not None

    async def save_answers(self, answers: IntakeAnswers) -> None:
        data = self._answers_dict(answers)
        if not await self.update_assessment(self.CURRENT_ASSESSMENT_ID, data):
            await self.create_assessment(data, self.CURRENT_ASSESSMENT_ID)

    async def load_answers(self) -> Optional[IntakeAnswers]:
        assessment = await self.get_assessment(self.CURRENT_ASSESSMENT_ID)
        if assessment is None:
            return None
        data = assessment["answers"]
        preference_data = data.get("preferences", {})
        if isinstance(preference_data, dict):
            data["preferences"] = {
                key: value for key, value in preference_data.items()
                if key in Preferences.__dataclass_fields__
            }
        profile_data = data.get("profile", {})
        if isinstance(profile_data, dict):
            data["profile"] = {
                key: value for key, value in profile_data.items()
                if key in StudentProfile.__dataclass_fields__
            }
        return IntakeAnswers.from_dict(data)

    async def save_results(self, payloads: List[dict]) -> None:
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM saved_recommendations WHERE assessment_id = ?",
                (self.CURRENT_ASSESSMENT_ID,),
            )
            now = time.time()
            for payload in payloads:
                if not isinstance(payload, dict):
                    raise TypeError("Recommendation payloads must be dicts")
                columns = self._recommendation_columns(payload)
                connection.execute(
                    """INSERT INTO saved_recommendations
                       (assessment_id, payload_json, degree_id, degree_name, college_id,
                        college_name, match_pct, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (self.CURRENT_ASSESSMENT_ID, json.dumps(payload), *columns, now, now),
                )

    async def load_results(self) -> List[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT payload_json FROM saved_recommendations
                   WHERE assessment_id = ? ORDER BY id ASC""",
                (self.CURRENT_ASSESSMENT_ID,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]
