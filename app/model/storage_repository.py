"""SQLite persistence for assessments and their saved recommendations."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
import uuid
from pathlib import Path
from typing import List, Optional, Union

from app.model.entities import IntakeAnswers, Preferences, StudentProfile


class StorageBackend(Protocol):
    async def get(self, key: str) -> Optional[str]: ...
    async def set(self, key: str, value: str) -> None: ...
    async def remove(self, key: str) -> None: ...
    async def keys(self, prefix: str) -> List[str]: ...


class LocalStorageRepository:
    PREFIX = "pathai."
    TTL_SECONDS = 30 * 24 * 60 * 60  # 30-day inactivity purge

    def __init__(self, backend: StorageBackend):
        self._b = backend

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

    async def save_answers(self, answers: IntakeAnswers) -> None:
        data = self._answers_dict(answers)
        if not await self.update_assessment(self.CURRENT_ASSESSMENT_ID, data):
            await self.create_assessment(data, self.CURRENT_ASSESSMENT_ID)

    async def load_answers(self) -> Optional[IntakeAnswers]:
        raw = await self._b.get(self.PREFIX + "answers")
        if not raw:
            return None
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            await self._b.remove(self.PREFIX + "answers")
            return None
        if not isinstance(data, dict):
            await self._b.remove(self.PREFIX + "answers")
            return None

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
                """DELETE FROM saved_recommendations
                   WHERE assessment_id = ? AND deleted_at IS NULL""",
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
