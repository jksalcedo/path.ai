"""SQLite persistence for assessments and their saved recommendations."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, List, Optional, Union

from app.model.entities import IntakeAnswers, Preferences, StudentProfile


ASSESSMENT_STATUSES = ("Draft", "Completed", "Reviewed", "Archived")
ASSESSMENT_TRANSITIONS = {
    "Draft": "Completed",
    "Completed": "Reviewed",
    "Reviewed": "Archived",
}


def get_user_db_path() -> Path:
    """Return the app database path, honoring Flet's platform storage location."""
    storage_directory = os.environ.get("FLET_APP_STORAGE_DATA")
    if storage_directory:
        return Path(storage_directory) / "pathai.sqlite3"
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "Path.AI" / "pathai.sqlite3"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Path.AI" / "pathai.sqlite3"
    data_home = Path(
        os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")
    )
    return data_home / "path.ai" / "pathai.sqlite3"


class SQLiteStorageRepository:
    CURRENT_ASSESSMENT_ID = "current"
    TTL_SECONDS = 30 * 24 * 60 * 60

    def __init__(self, database_path: Optional[Union[str, Path]] = None):
        database_path = database_path or get_user_db_path()
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Open a connection, commit/roll back on exit, and always close it."""
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()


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
                    last_active REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Draft',
                    details_json TEXT NOT NULL DEFAULT '{}',
                    deleted_at REAL,
                    undo_stack_json TEXT NOT NULL DEFAULT '[]'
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
                    updated_at REAL NOT NULL,
                    deleted_at REAL
                );
                CREATE INDEX IF NOT EXISTS idx_assessments_updated
                    ON assessments(updated_at);
                CREATE INDEX IF NOT EXISTS idx_saved_recommendations_assessment
                    ON saved_recommendations(assessment_id);
                CREATE INDEX IF NOT EXISTS idx_saved_recommendations_filter
                    ON saved_recommendations(college_id, match_pct);
                """
            )
            self._ensure_column(
                connection, "assessments", "status", "TEXT NOT NULL DEFAULT 'Draft'"
            )
            self._ensure_column(
                connection, "assessments", "details_json", "TEXT NOT NULL DEFAULT '{}'"
            )
            self._ensure_column(connection, "assessments", "deleted_at", "REAL")
            self._ensure_column(
                connection, "assessments", "undo_stack_json", "TEXT NOT NULL DEFAULT '[]'"
            )
            self._ensure_column(
                connection, "saved_recommendations", "deleted_at", "REAL"
            )

    @staticmethod
    def _ensure_column(
        connection: sqlite3.Connection, table: str, column: str, declaration: str
    ) -> None:
        columns = {
            row["name"] for row in connection.execute(f"PRAGMA table_info({table})")
        }
        if column not in columns:
            connection.execute(
                f"ALTER TABLE {table} ADD COLUMN {column} {declaration}"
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
            "status": row["status"],
            "details": json.loads(row["details_json"]),
            "deleted": row["deleted_at"] is not None,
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
            "deleted": row["deleted_at"] is not None,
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

    async def create_assessment_with_results(
        self,
        answers: Union[IntakeAnswers, dict],
        results: List[dict],
        details: Optional[dict] = None,
        assessment_id: Optional[str] = None,
    ) -> str:
        """Create a completed assessment and its recommendations atomically.

        Used by the saved-plan workflow so a failure while writing any
        recommendation rolls the whole plan back instead of leaving a partial
        assessment behind.
        """
        data = self._answers_dict(answers)
        assessment_id = assessment_id or str(uuid.uuid4())
        details = details or {}
        if not isinstance(details, dict):
            raise TypeError("Assessment details must be a dict")
        now = time.time()
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO assessments
                   (id, answers_json, step, created_at, updated_at, last_active,
                    status, details_json)
                   VALUES (?, ?, ?, ?, ?, ?, 'Draft', ?)""",
                (
                    assessment_id,
                    json.dumps(data),
                    int(data.get("step", 1)),
                    now,
                    now,
                    now,
                    json.dumps(details),
                ),
            )
            self._push_undo(
                connection,
                assessment_id,
                {
                    "type": "status_transition",
                    "assessment_id": assessment_id,
                    "previous_status": "Draft",
                    "new_status": "Completed",
                },
            )
            connection.execute(
                "UPDATE assessments SET status = 'Completed', updated_at = ? WHERE id = ?",
                (now, assessment_id),
            )
            for payload in results:
                if not isinstance(payload, dict):
                    raise TypeError("Recommendation payloads must be dicts")
                columns = self._recommendation_columns(payload)
                connection.execute(
                    """INSERT INTO saved_recommendations
                       (assessment_id, payload_json, degree_id, degree_name, college_id,
                        college_name, match_pct, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (assessment_id, json.dumps(payload), *columns, now, now),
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
                   WHERE id = ? AND deleted_at IS NULL""",
                (json.dumps(data), int(data.get("step", 1)), now, now, assessment_id),
            )
        return cursor.rowcount > 0

    async def delete_assessment(self, assessment_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM assessments WHERE id = ?", (assessment_id,)
            )
        return cursor.rowcount > 0

    @staticmethod
    def _push_undo(
        connection: sqlite3.Connection, assessment_id: str, action: dict
    ) -> None:
        row = connection.execute(
            "SELECT undo_stack_json FROM assessments WHERE id = ?",
            (assessment_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"Assessment not found: {assessment_id}")
        stack = json.loads(row["undo_stack_json"])
        action["timestamp"] = time.time()
        stack.append(action)
        connection.execute(
            "UPDATE assessments SET undo_stack_json = ? WHERE id = ?",
            (json.dumps(stack), assessment_id),
        )

    async def update_assessment_details(self, assessment_id: str, details: dict) -> bool:
        if not isinstance(details, dict):
            raise TypeError("Assessment details must be a dict")
        now = time.time()
        with self._connect() as connection:
            row = connection.execute(
                """SELECT details_json FROM assessments
                   WHERE id = ? AND deleted_at IS NULL""",
                (assessment_id,),
            ).fetchone()
            if row is None:
                return False
            updated = json.loads(row["details_json"])
            updated.update(details)
            cursor = connection.execute(
                """UPDATE assessments
                   SET details_json = ?, updated_at = ?
                   WHERE id = ? AND deleted_at IS NULL""",
                (json.dumps(updated), now, assessment_id),
            )
        return cursor.rowcount > 0

    async def transition_assessment_status(
        self, assessment_id: str, new_status: str
    ) -> Optional[str]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT status FROM assessments
                   WHERE id = ? AND deleted_at IS NULL""",
                (assessment_id,),
            ).fetchone()
            if row is None:
                return None
            previous_status = row["status"]
            expected_status = ASSESSMENT_TRANSITIONS.get(previous_status)
            if new_status not in ASSESSMENT_STATUSES or new_status != expected_status:
                raise ValueError(
                    "[ERR-WF-001] Invalid transition "
                    f"from {previous_status} to {new_status}; "
                    f"expected {expected_status or 'no further status'}."
                )
            self._push_undo(
                connection,
                assessment_id,
                {
                    "type": "status_transition",
                    "assessment_id": assessment_id,
                    "previous_status": previous_status,
                    "new_status": new_status,
                },
            )
            connection.execute(
                """UPDATE assessments SET status = ?, updated_at = ?
                   WHERE id = ? AND deleted_at IS NULL""",
                (new_status, time.time(), assessment_id),
            )
        return previous_status

    async def soft_delete_assessment(self, assessment_id: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT status FROM assessments
                   WHERE id = ? AND deleted_at IS NULL""",
                (assessment_id,),
            ).fetchone()
            if row is None:
                return False
            self._push_undo(
                connection,
                assessment_id,
                {
                    "type": "assessment_delete",
                    "assessment_id": assessment_id,
                    "previous_status": row["status"],
                },
            )
            now = time.time()
            connection.execute(
                """UPDATE assessments SET deleted_at = ?, updated_at = ?
                   WHERE id = ?""",
                (now, now, assessment_id),
            )
        return True

    async def search_assessments(
        self,
        query: Optional[str] = None,
        step: Optional[int] = None,
        updated_after: Optional[float] = None,
        updated_before: Optional[float] = None,
        status: Optional[str] = None,
        include_deleted: bool = False,
        limit: int = 100,
    ) -> List[dict]:
        clauses = [] if include_deleted else ["deleted_at IS NULL"]
        parameters = []
        if query:
            clauses.append("(answers_json LIKE ? OR details_json LIKE ?)")
            parameters.extend((f"%{query}%", f"%{query}%"))
        if step is not None:
            clauses.append("step = ?")
            parameters.append(int(step))
        if updated_after is not None:
            clauses.append("updated_at >= ?")
            parameters.append(float(updated_after))
        if updated_before is not None:
            clauses.append("updated_at <= ?")
            parameters.append(float(updated_before))
        if status is not None:
            if status not in ASSESSMENT_STATUSES:
                raise ValueError(f"Unknown assessment status: {status}")
            clauses.append("status = ?")
            parameters.append(status)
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

    async def soft_delete_saved_recommendation(self, recommendation_id: int) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT assessment_id FROM saved_recommendations
                   WHERE id = ? AND deleted_at IS NULL""",
                (int(recommendation_id),),
            ).fetchone()
            if row is None:
                return False
            self._push_undo(
                connection,
                row["assessment_id"],
                {
                    "type": "recommendation_delete",
                    "assessment_id": row["assessment_id"],
                    "recommendation_id": int(recommendation_id),
                },
            )
            now = time.time()
            connection.execute(
                """UPDATE saved_recommendations SET deleted_at = ?, updated_at = ?
                   WHERE id = ?""",
                (now, now, int(recommendation_id)),
            )
        return True

    async def search_saved_recommendations(
        self,
        assessment_id: Optional[str] = None,
        query: Optional[str] = None,
        college_id: Optional[str] = None,
        min_match_pct: Optional[int] = None,
        max_match_pct: Optional[int] = None,
        include_deleted: bool = False,
        limit: int = 100,
    ) -> List[dict]:
        clauses = [] if include_deleted else [
            "deleted_at IS NULL",
            "assessment_id IN (SELECT id FROM assessments WHERE deleted_at IS NULL)",
        ]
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
                """UPDATE assessments SET last_active = ?
                   WHERE id = ? AND deleted_at IS NULL""",
                (now, self.CURRENT_ASSESSMENT_ID),
            )

    async def purge_if_expired(self) -> bool:
        assessment = await self.get_assessment(self.CURRENT_ASSESSMENT_ID)
        if (
            assessment
            and not assessment["deleted"]
            and time.time() - assessment["last_active"] > self.TTL_SECONDS
        ):
            await self.delete_assessment(self.CURRENT_ASSESSMENT_ID)
            return True
        return False

    async def clear(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM assessments")

    async def has_saved(self) -> bool:
        assessment = await self.get_assessment(self.CURRENT_ASSESSMENT_ID)
        return assessment is not None and not assessment["deleted"]

    async def save_answers(self, answers: Union[IntakeAnswers, dict]) -> None:
        data = self._answers_dict(answers)
        now = time.time()
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO assessments
                   (id, answers_json, step, created_at, updated_at, last_active,
                    deleted_at)
                   VALUES (?, ?, ?, ?, ?, ?, NULL)
                   ON CONFLICT(id) DO UPDATE SET
                       answers_json = excluded.answers_json,
                       step = excluded.step,
                       updated_at = excluded.updated_at,
                       last_active = excluded.last_active,
                       deleted_at = NULL""",
                (
                    self.CURRENT_ASSESSMENT_ID,
                    json.dumps(data),
                    int(data.get("step", 1)),
                    now,
                    now,
                    now,
                ),
            )

    async def load_answers(self) -> Optional[IntakeAnswers]:
        assessment = await self.get_assessment(self.CURRENT_ASSESSMENT_ID)
        if assessment is None or assessment["deleted"]:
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
        now = time.time()
        with self._connect() as connection:
            # Recommendations are owned by the current assessment; make sure
            # the parent row exists even if save_answers() was never called.
            connection.execute(
                """INSERT INTO assessments
                   (id, answers_json, step, created_at, updated_at, last_active)
                   VALUES (?, ?, 1, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                       deleted_at = NULL,
                       updated_at = excluded.updated_at,
                       last_active = excluded.last_active""",
                (
                    self.CURRENT_ASSESSMENT_ID,
                    json.dumps(IntakeAnswers().to_dict()),
                    now,
                    now,
                    now,
                ),
            )
            connection.execute(
                """DELETE FROM saved_recommendations
                   WHERE assessment_id = ? AND deleted_at IS NULL""",
                (self.CURRENT_ASSESSMENT_ID,),
            )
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
                   WHERE assessment_id = ? AND deleted_at IS NULL
                     AND assessment_id IN (
                         SELECT id FROM assessments WHERE deleted_at IS NULL
                     )
                   ORDER BY id ASC""",
                (self.CURRENT_ASSESSMENT_ID,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def get_summary_metrics(self) -> dict:
        with self._connect() as connection:
            status_rows = connection.execute(
                """SELECT status, COUNT(*) AS count FROM assessments
                   WHERE deleted_at IS NULL GROUP BY status"""
            ).fetchall()
            assessment_total = connection.execute(
                "SELECT COUNT(*) FROM assessments WHERE deleted_at IS NULL"
            ).fetchone()[0]
            recommendation_row = connection.execute(
                """SELECT COUNT(*) AS count, AVG(match_pct) AS average_match_pct
                   FROM saved_recommendations
                   WHERE deleted_at IS NULL
                     AND assessment_id IN (
                         SELECT id FROM assessments WHERE deleted_at IS NULL
                     )"""
            ).fetchone()
        status_counts = {status: 0 for status in ASSESSMENT_STATUSES}
        status_counts.update({row["status"]: row["count"] for row in status_rows})
        return {
            "total_assessments": assessment_total,
            "status_counts": status_counts,
            "total_recommendations": recommendation_row["count"],
            "average_match_pct": recommendation_row["average_match_pct"],
            "workflow": {
                "total_assessments": assessment_total,
                "status_counts": status_counts,
            },
            "assessments": {
                "total": assessment_total,
                "draft": status_counts["Draft"],
                "completed": status_counts["Completed"],
                "reviewed": status_counts["Reviewed"],
                "archived": status_counts["Archived"],
            },
            "recommendations": {
                "total": recommendation_row["count"],
                "average_match_pct": recommendation_row["average_match_pct"],
            },
        }

    async def load_undo_stack(self) -> List[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, undo_stack_json FROM assessments WHERE undo_stack_json != '[]'"
            ).fetchall()
        actions = []
        for row in rows:
            for action in json.loads(row["undo_stack_json"]):
                actions.append({**action, "_owner_assessment_id": row["id"]})
        return sorted(actions, key=lambda action: action["timestamp"])

    async def undo_last_action(self) -> Optional[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, undo_stack_json FROM assessments WHERE undo_stack_json != '[]'"
            ).fetchall()
            latest = None
            owner_id = None
            owner_stack = None
            for row in rows:
                stack = json.loads(row["undo_stack_json"])
                if stack and (
                    latest is None
                    or stack[-1]["timestamp"] > latest["timestamp"]
                ):
                    latest = stack[-1]
                    owner_id = row["id"]
                    owner_stack = stack
            if latest is None:
                return None
            owner_stack.pop()
            connection.execute(
                "UPDATE assessments SET undo_stack_json = ? WHERE id = ?",
                (json.dumps(owner_stack), owner_id),
            )
            action = latest
            if action["type"] == "status_transition":
                connection.execute(
                    """UPDATE assessments SET status = ?, updated_at = ?
                       WHERE id = ?""",
                    (action["previous_status"], time.time(), action["assessment_id"]),
                )
            elif action["type"] == "assessment_delete":
                connection.execute(
                    """UPDATE assessments SET deleted_at = NULL, status = ?, updated_at = ?
                       WHERE id = ?""",
                    (action["previous_status"], time.time(), action["assessment_id"]),
                )
            elif action["type"] == "recommendation_delete":
                connection.execute(
                    """UPDATE saved_recommendations
                       SET deleted_at = NULL, updated_at = ?
                       WHERE id = ? AND assessment_id = ?""",
                    (time.time(), action["recommendation_id"], action["assessment_id"]),
                )
            else:
                raise ValueError(f"Unsupported undo action: {action['type']}")
            return {**action, "_owner_assessment_id": owner_id}


SQLiteRepository = SQLiteStorageRepository


ASSESSMENT_STATUSES = ("Draft", "Completed", "Reviewed", "Archived")
ASSESSMENT_TRANSITIONS = {
    "Draft": "Completed",
    "Completed": "Reviewed",
    "Reviewed": "Archived",
}


def get_user_db_path() -> Path:
    """Return the app database path, honoring Flet's platform storage location."""
    storage_directory = os.environ.get("FLET_APP_STORAGE_DATA")
    if storage_directory:
        return Path(storage_directory) / "pathai.sqlite3"
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "Path.AI" / "pathai.sqlite3"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Path.AI" / "pathai.sqlite3"
    data_home = Path(
        os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")
    )
    return data_home / "path.ai" / "pathai.sqlite3"


class SQLiteStorageRepository:
    CURRENT_ASSESSMENT_ID = "current"
    TTL_SECONDS = 30 * 24 * 60 * 60

    def __init__(self, database_path: Optional[Union[str, Path]] = None):
        database_path = database_path or get_user_db_path()
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Open a connection, commit/roll back on exit, and always close it."""
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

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
                    last_active REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Draft',
                    details_json TEXT NOT NULL DEFAULT '{}',
                    deleted_at REAL,
                    undo_stack_json TEXT NOT NULL DEFAULT '[]'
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
                    updated_at REAL NOT NULL,
                    deleted_at REAL
                );
                CREATE INDEX IF NOT EXISTS idx_assessments_updated
                    ON assessments(updated_at);
                CREATE INDEX IF NOT EXISTS idx_saved_recommendations_assessment
                    ON saved_recommendations(assessment_id);
                CREATE INDEX IF NOT EXISTS idx_saved_recommendations_filter
                    ON saved_recommendations(college_id, match_pct);
                """
            )
            self._ensure_column(
                connection, "assessments", "status", "TEXT NOT NULL DEFAULT 'Draft'"
            )
            self._ensure_column(
                connection, "assessments", "details_json", "TEXT NOT NULL DEFAULT '{}'"
            )
            self._ensure_column(connection, "assessments", "deleted_at", "REAL")
            self._ensure_column(
                connection, "assessments", "undo_stack_json", "TEXT NOT NULL DEFAULT '[]'"
            )
            self._ensure_column(
                connection, "saved_recommendations", "deleted_at", "REAL"
            )

    @staticmethod
    def _ensure_column(
        connection: sqlite3.Connection, table: str, column: str, declaration: str
    ) -> None:
        columns = {
            row["name"] for row in connection.execute(f"PRAGMA table_info({table})")
        }
        if column not in columns:
            connection.execute(
                f"ALTER TABLE {table} ADD COLUMN {column} {declaration}"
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
            "status": row["status"],
            "details": json.loads(row["details_json"]),
            "deleted": row["deleted_at"] is not None,
        }

    @staticmethod
    def _recommendation_columns(payload: dict) -> tuple:
        degree = payload.get("degree") or payload.get("program") or {}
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
            "deleted": row["deleted_at"] is not None,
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

    async def create_assessment_with_results(
        self,
        answers: Union[IntakeAnswers, dict],
        results: List[dict],
        details: Optional[dict] = None,
        assessment_id: Optional[str] = None,
    ) -> str:
        """Create a completed assessment and its recommendations atomically.

        Used by the saved-plan workflow so a failure while writing any
        recommendation rolls the whole plan back instead of leaving a partial
        assessment behind.
        """
        data = self._answers_dict(answers)
        assessment_id = assessment_id or str(uuid.uuid4())
        details = details or {}
        if not isinstance(details, dict):
            raise TypeError("Assessment details must be a dict")
        now = time.time()
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO assessments
                   (id, answers_json, step, created_at, updated_at, last_active,
                    status, details_json)
                   VALUES (?, ?, ?, ?, ?, ?, 'Draft', ?)""",
                (
                    assessment_id,
                    json.dumps(data),
                    int(data.get("step", 1)),
                    now,
                    now,
                    now,
                    json.dumps(details),
                ),
            )
            self._push_undo(
                connection,
                assessment_id,
                {
                    "type": "status_transition",
                    "assessment_id": assessment_id,
                    "previous_status": "Draft",
                    "new_status": "Completed",
                },
            )
            connection.execute(
                "UPDATE assessments SET status = 'Completed', updated_at = ? WHERE id = ?",
                (now, assessment_id),
            )
            for payload in results:
                if not isinstance(payload, dict):
                    raise TypeError("Recommendation payloads must be dicts")
                columns = self._recommendation_columns(payload)
                connection.execute(
                    """INSERT INTO saved_recommendations
                       (assessment_id, payload_json, degree_id, degree_name, college_id,
                        college_name, match_pct, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (assessment_id, json.dumps(payload), *columns, now, now),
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
                   WHERE id = ? AND deleted_at IS NULL""",
                (json.dumps(data), int(data.get("step", 1)), now, now, assessment_id),
            )
        return cursor.rowcount > 0

    async def delete_assessment(self, assessment_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM assessments WHERE id = ?", (assessment_id,)
            )
        return cursor.rowcount > 0

    @staticmethod
    def _push_undo(
        connection: sqlite3.Connection, assessment_id: str, action: dict
    ) -> None:
        row = connection.execute(
            "SELECT undo_stack_json FROM assessments WHERE id = ?",
            (assessment_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"Assessment not found: {assessment_id}")
        stack = json.loads(row["undo_stack_json"])
        action["timestamp"] = time.time()
        stack.append(action)
        connection.execute(
            "UPDATE assessments SET undo_stack_json = ? WHERE id = ?",
            (json.dumps(stack), assessment_id),
        )

    async def update_assessment_details(self, assessment_id: str, details: dict) -> bool:
        if not isinstance(details, dict):
            raise TypeError("Assessment details must be a dict")
        now = time.time()
        with self._connect() as connection:
            row = connection.execute(
                """SELECT details_json FROM assessments
                   WHERE id = ? AND deleted_at IS NULL""",
                (assessment_id,),
            ).fetchone()
            if row is None:
                return False
            updated = json.loads(row["details_json"])
            updated.update(details)
            cursor = connection.execute(
                """UPDATE assessments
                   SET details_json = ?, updated_at = ?
                   WHERE id = ? AND deleted_at IS NULL""",
                (json.dumps(updated), now, assessment_id),
            )
        return cursor.rowcount > 0

    async def transition_assessment_status(
        self, assessment_id: str, new_status: str
    ) -> Optional[str]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT status FROM assessments
                   WHERE id = ? AND deleted_at IS NULL""",
                (assessment_id,),
            ).fetchone()
            if row is None:
                return None
            previous_status = row["status"]
            expected_status = ASSESSMENT_TRANSITIONS.get(previous_status)
            if new_status not in ASSESSMENT_STATUSES or new_status != expected_status:
                raise ValueError(
                    "[ERR-WF-001] Invalid transition "
                    f"from {previous_status} to {new_status}; "
                    f"expected {expected_status or 'no further status'}."
                )
            self._push_undo(
                connection,
                assessment_id,
                {
                    "type": "status_transition",
                    "assessment_id": assessment_id,
                    "previous_status": previous_status,
                    "new_status": new_status,
                },
            )
            connection.execute(
                """UPDATE assessments SET status = ?, updated_at = ?
                   WHERE id = ? AND deleted_at IS NULL""",
                (new_status, time.time(), assessment_id),
            )
        return previous_status

    async def soft_delete_assessment(self, assessment_id: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT status FROM assessments
                   WHERE id = ? AND deleted_at IS NULL""",
                (assessment_id,),
            ).fetchone()
            if row is None:
                return False
            self._push_undo(
                connection,
                assessment_id,
                {
                    "type": "assessment_delete",
                    "assessment_id": assessment_id,
                    "previous_status": row["status"],
                },
            )
            now = time.time()
            connection.execute(
                """UPDATE assessments SET deleted_at = ?, updated_at = ?
                   WHERE id = ?""",
                (now, now, assessment_id),
            )
        return True

    async def search_assessments(
        self,
        query: Optional[str] = None,
        step: Optional[int] = None,
        updated_after: Optional[float] = None,
        updated_before: Optional[float] = None,
        status: Optional[str] = None,
        include_deleted: bool = False,
        limit: int = 100,
    ) -> List[dict]:
        clauses = [] if include_deleted else ["deleted_at IS NULL"]
        parameters = []
        if query:
            clauses.append("(answers_json LIKE ? OR details_json LIKE ?)")
            parameters.extend((f"%{query}%", f"%{query}%"))
        if step is not None:
            clauses.append("step = ?")
            parameters.append(int(step))
        if updated_after is not None:
            clauses.append("updated_at >= ?")
            parameters.append(float(updated_after))
        if updated_before is not None:
            clauses.append("updated_at <= ?")
            parameters.append(float(updated_before))
        if status is not None:
            if status not in ASSESSMENT_STATUSES:
                raise ValueError(f"Unknown assessment status: {status}")
            clauses.append("status = ?")
            parameters.append(status)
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

    async def soft_delete_saved_recommendation(self, recommendation_id: int) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT assessment_id FROM saved_recommendations
                   WHERE id = ? AND deleted_at IS NULL""",
                (int(recommendation_id),),
            ).fetchone()
            if row is None:
                return False
            self._push_undo(
                connection,
                row["assessment_id"],
                {
                    "type": "recommendation_delete",
                    "assessment_id": row["assessment_id"],
                    "recommendation_id": int(recommendation_id),
                },
            )
            now = time.time()
            connection.execute(
                """UPDATE saved_recommendations SET deleted_at = ?, updated_at = ?
                   WHERE id = ?""",
                (now, now, int(recommendation_id)),
            )
        return True

    async def search_saved_recommendations(
        self,
        assessment_id: Optional[str] = None,
        query: Optional[str] = None,
        college_id: Optional[str] = None,
        min_match_pct: Optional[int] = None,
        max_match_pct: Optional[int] = None,
        include_deleted: bool = False,
        limit: int = 100,
    ) -> List[dict]:
        clauses = [] if include_deleted else [
            "deleted_at IS NULL",
            "assessment_id IN (SELECT id FROM assessments WHERE deleted_at IS NULL)",
        ]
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
                """UPDATE assessments SET last_active = ?
                   WHERE id = ? AND deleted_at IS NULL""",
                (now, self.CURRENT_ASSESSMENT_ID),
            )

    async def purge_if_expired(self) -> bool:
        assessment = await self.get_assessment(self.CURRENT_ASSESSMENT_ID)
        if (
            assessment
            and not assessment["deleted"]
            and time.time() - assessment["last_active"] > self.TTL_SECONDS
        ):
            await self.delete_assessment(self.CURRENT_ASSESSMENT_ID)
            return True
        return False

    async def clear(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM assessments")

    async def has_saved(self) -> bool:
        assessment = await self.get_assessment(self.CURRENT_ASSESSMENT_ID)
        return assessment is not None and not assessment["deleted"]

    async def save_answers(self, answers: Union[IntakeAnswers, dict]) -> None:
        data = self._answers_dict(answers)
        now = time.time()
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO assessments
                   (id, answers_json, step, created_at, updated_at, last_active,
                    deleted_at)
                   VALUES (?, ?, ?, ?, ?, ?, NULL)
                   ON CONFLICT(id) DO UPDATE SET
                       answers_json = excluded.answers_json,
                       step = excluded.step,
                       updated_at = excluded.updated_at,
                       last_active = excluded.last_active,
                       deleted_at = NULL""",
                (
                    self.CURRENT_ASSESSMENT_ID,
                    json.dumps(data),
                    int(data.get("step", 1)),
                    now,
                    now,
                    now,
                ),
            )

    async def load_answers(self) -> Optional[IntakeAnswers]:
        assessment = await self.get_assessment(self.CURRENT_ASSESSMENT_ID)
        if assessment is None or assessment["deleted"]:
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
        now = time.time()
        with self._connect() as connection:
            # Recommendations are owned by the current assessment; make sure
            # the parent row exists even if save_answers() was never called.
            connection.execute(
                """INSERT INTO assessments
                   (id, answers_json, step, created_at, updated_at, last_active)
                   VALUES (?, ?, 1, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                       deleted_at = NULL,
                       updated_at = excluded.updated_at,
                       last_active = excluded.last_active""",
                (
                    self.CURRENT_ASSESSMENT_ID,
                    json.dumps(IntakeAnswers().to_dict()),
                    now,
                    now,
                    now,
                ),
            )
            connection.execute(
                """DELETE FROM saved_recommendations
                   WHERE assessment_id = ? AND deleted_at IS NULL""",
                (self.CURRENT_ASSESSMENT_ID,),
            )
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
                   WHERE assessment_id = ? AND deleted_at IS NULL
                     AND assessment_id IN (
                         SELECT id FROM assessments WHERE deleted_at IS NULL
                     )
                   ORDER BY id ASC""",
                (self.CURRENT_ASSESSMENT_ID,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def get_summary_metrics(self) -> dict:
        with self._connect() as connection:
            status_rows = connection.execute(
                """SELECT status, COUNT(*) AS count FROM assessments
                   WHERE deleted_at IS NULL GROUP BY status"""
            ).fetchall()
            assessment_total = connection.execute(
                "SELECT COUNT(*) FROM assessments WHERE deleted_at IS NULL"
            ).fetchone()[0]
            recommendation_row = connection.execute(
                """SELECT COUNT(*) AS count, AVG(match_pct) AS average_match_pct
                   FROM saved_recommendations
                   WHERE deleted_at IS NULL
                     AND assessment_id IN (
                         SELECT id FROM assessments WHERE deleted_at IS NULL
                     )"""
            ).fetchone()
        status_counts = {status: 0 for status in ASSESSMENT_STATUSES}
        status_counts.update({row["status"]: row["count"] for row in status_rows})
        return {
            "total_assessments": assessment_total,
            "status_counts": status_counts,
            "total_recommendations": recommendation_row["count"],
            "average_match_pct": recommendation_row["average_match_pct"],
            "workflow": {
                "total_assessments": assessment_total,
                "status_counts": status_counts,
            },
            "assessments": {
                "total": assessment_total,
                "draft": status_counts["Draft"],
                "completed": status_counts["Completed"],
                "reviewed": status_counts["Reviewed"],
                "archived": status_counts["Archived"],
            },
            "recommendations": {
                "total": recommendation_row["count"],
                "average_match_pct": recommendation_row["average_match_pct"],
            },
        }

    async def load_undo_stack(self) -> List[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, undo_stack_json FROM assessments WHERE undo_stack_json != '[]'"
            ).fetchall()
        actions = []
        for row in rows:
            for action in json.loads(row["undo_stack_json"]):
                actions.append({**action, "_owner_assessment_id": row["id"]})
        return sorted(actions, key=lambda action: action["timestamp"])

    async def undo_last_action(self) -> Optional[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, undo_stack_json FROM assessments WHERE undo_stack_json != '[]'"
            ).fetchall()
            latest = None
            owner_id = None
            owner_stack = None
            for row in rows:
                stack = json.loads(row["undo_stack_json"])
                if stack and (
                    latest is None
                    or stack[-1]["timestamp"] > latest["timestamp"]
                ):
                    latest = stack[-1]
                    owner_id = row["id"]
                    owner_stack = stack
            if latest is None:
                return None
            owner_stack.pop()
            connection.execute(
                "UPDATE assessments SET undo_stack_json = ? WHERE id = ?",
                (json.dumps(owner_stack), owner_id),
            )
            action = latest
            if action["type"] == "status_transition":
                connection.execute(
                    """UPDATE assessments SET status = ?, updated_at = ?
                       WHERE id = ?""",
                    (action["previous_status"], time.time(), action["assessment_id"]),
                )
            elif action["type"] == "assessment_delete":
                connection.execute(
                    """UPDATE assessments SET deleted_at = NULL, status = ?, updated_at = ?
                       WHERE id = ?""",
                    (action["previous_status"], time.time(), action["assessment_id"]),
                )
            elif action["type"] == "recommendation_delete":
                connection.execute(
                    """UPDATE saved_recommendations
                       SET deleted_at = NULL, updated_at = ?
                       WHERE id = ? AND assessment_id = ?""",
                    (time.time(), action["recommendation_id"], action["assessment_id"]),
                )
            else:
                raise ValueError(f"Unsupported undo action: {action['type']}")
            return {**action, "_owner_assessment_id": owner_id}


SQLiteRepository = SQLiteStorageRepository
