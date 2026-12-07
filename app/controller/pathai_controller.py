"""PathAIController — the internal API the Flet View layer calls.
In-process, offline, no HTTP"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from app.model.dataset_repository import DatasetRepository
from app.model.entities import TRAIT_INFO, IntakeAnswers
from app.model.matching_engine import (
    JsonDecisionTreeEngine,
    MatchingEngine,
    RuleBasedEngine,
)
from app.model.storage_repository import (
    ASSESSMENT_STATUSES,
    ASSESSMENT_TRANSITIONS,
    SQLiteStorageRepository,
    get_user_db_path,
)

WORKFLOW_STATES = ("Draft", "Completed", "Reviewed", "Archived")

class PathAIController:
    def __init__(
        self,
        repository: Optional[SQLiteStorageRepository] = None,
        data_dir: Optional[str] = None,
    ):
        self._storage = repository or SQLiteStorageRepository(get_user_db_path())
        self._dataset = DatasetRepository(data_dir)
        try:
            self._engine: MatchingEngine = JsonDecisionTreeEngine(self._dataset)
        except (OSError, KeyError, TypeError, ValueError):
            # Missing or malformed model_rules.json must not block the app.
            self._engine = RuleBasedEngine(self._dataset)
        self.auto_purged = False
        self._answers = IntakeAnswers()
        self._undo_stack: List[dict] = []

    async def initialize(self) -> None:
        self.auto_purged = await self._storage.purge_if_expired()
        self._answers = await self._storage.load_answers() or IntakeAnswers()
        await self._storage.touch()
        self._undo_stack = await self._storage.load_undo_stack()

    # queries
    def trait_catalog(self) -> List[dict]:
        return [{"key": k, "label": l, "hint": h} for k, (l, h) in TRAIT_INFO.items()]

    def college_catalog(self) -> List[dict]:
        return [{"id": c.id, "name": c.name} for c in self._dataset.colleges()]

    def top_colleges(self, k: int = 3) -> List[dict]:
        scores = self._engine.cluster_scores(self._answers.traits.values)
        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:k]
        result = []
        for college_id, score in ranked:
            college = self._dataset.college(college_id)
            if college is None:
                continue
            result.append(
                {
                    "id": college.id,
                    "name": college.name,
                    "fit_pct": round(score * 100),
                }
            )
        return result

    def skill_catalog(self, college_ids: Optional[List[str]] = None) -> List[dict]:
        ids = college_ids or [c["id"] for c in self.top_colleges()]
        return [{"key": s.id, "label": s.label, "hint": s.hint, "college_id": s.college_id}
                for s in self._dataset.skills_for(ids)]

    async def set_skill(self, key: str, value: int) -> None:
        if key not in {s.id for s in self._dataset.skills()}:
            raise ValueError(f"Unknown skill: {key}")
        self._answers.skills.set(key, value)
        await self._persist()

    def locations(self) -> List[str]:
        return self._dataset.locations()

    async def has_saved(self) -> bool:
        return await self._storage.has_saved()

    def answers(self) -> dict:
        return self._answers.to_dict()

    async def last_results(self) -> List[dict]:
        return await self._storage.load_results()

    @property
    def summary_metrics(self) -> dict:
        return self._storage.get_summary_metrics()

    async def list_assessments(
        self, query: Optional[str] = None, status: Optional[str] = None
    ) -> List[dict]:
        assessments = await self._storage.search_assessments(
            query=query,
            status=status,
        )
        records = []
        for assessment in assessments:
            if assessment["id"] == self._storage.CURRENT_ASSESSMENT_ID:
                continue
            details = assessment["details"]
            recommendations = await self._storage.search_saved_recommendations(
                assessment_id=assessment["id"]
            )
            items = []
            for recommendation in recommendations:
                payload = recommendation["payload"]
                program = payload.get("degree") or payload.get("program") or {}
                college = payload.get("college") or {}
                heis = payload.get("heis") or payload.get("offerings") or []
                first_hei = heis[0] if heis else {}
                hei = first_hei.get("hei", first_hei)
                items.append(
                    {
                        "id": recommendation["id"],
                        "assessment_id": recommendation["assessment_id"],
                        "degree_name": recommendation["degree_name"] or program.get("name", "Program"),
                        "college_name": recommendation["college_name"] or college.get("name", ""),
                        "hei_name": hei.get("name", "Camarines Sur HEI"),
                        "campus": first_hei.get("campus") or hei.get("municipality", ""),
                        "match_pct": (
                            recommendation["match_pct"]
                            if recommendation["match_pct"] is not None
                            else payload.get("match_pct", 0)
                        ),
                    }
                )
            records.append(
                {
                    "id": assessment["id"],
                    "student_alias": details.get("student_alias", "Unnamed Plan"),
                    "preferred_municipality": details.get("preferred_municipality", "Any"),
                    "prefers_tuition_free": details.get("prefers_tuition_free", False),
                    "status": assessment["status"],
                    "notes": details.get("notes", ""),
                    "created_at": datetime.fromtimestamp(assessment["created_at"]).strftime(
                        "%Y-%m-%d %H:%M"
                    ),
                    "items": items,
                }
            )
        return records

    async def create_assessment(
        self,
        student_alias: str,
        preferred_municipality: str,
        prefers_tuition_free: bool,
        notes: str,
    ) -> str:
        assessment_id = await self._storage.create_assessment(IntakeAnswers())
        await self._storage.update_assessment_details(
            assessment_id,
            {
                "student_alias": student_alias,
                "preferred_municipality": preferred_municipality or "Any",
                "prefers_tuition_free": bool(prefers_tuition_free),
                "notes": notes,
            },
        )
        return assessment_id

    async def update_assessment(
        self, assessment_id: str, student_alias: str, notes: str
    ) -> bool:
        return await self._storage.update_assessment_details(
            assessment_id,
            {"student_alias": student_alias, "notes": notes},
        )

    async def save_assessment_with_results(
        self, student_alias: str, notes: str, results: List[dict]
    ) -> str:
        preferences = self._answers.preferences
        assessment_id = await self._storage.create_assessment_with_results(
            self._answers,
            results,
            details={
                "student_alias": student_alias,
                "preferred_municipality": preferences.location or "Any",
                "prefers_tuition_free": preferences.prefers_tuition_free,
                "notes": notes,
            },
        )
        self._undo_stack = await self._storage.load_undo_stack()
        return assessment_id

    async def transition_assessment_status(
        self, assessment_id: str, target_status: str
    ) -> tuple[bool, str]:
        assessment = await self._storage.get_assessment(assessment_id)
        if assessment is None or assessment["deleted"]:
            return False, f"Assessment not found: {assessment_id}"
        current_status = assessment["status"]
        allowed_status = ASSESSMENT_TRANSITIONS.get(current_status)
        if target_status not in ASSESSMENT_STATUSES or target_status != allowed_status:
            return (
                False,
                "[ERR-WF-001] Invalid transition "
                f"from {current_status} to {target_status}; "
                f"expected {allowed_status or 'no further status'}.",
            )
        await self._storage.transition_assessment_status(assessment_id, target_status)
        self._undo_stack = await self._storage.load_undo_stack()
        return True, f"Updated status from {current_status} to {target_status}."

    async def delete_assessment(self, assessment_id: str) -> bool:
        deleted = await self._storage.soft_delete_assessment(assessment_id)
        if deleted:
            self._undo_stack = await self._storage.load_undo_stack()
        return deleted

    async def delete_shortlist_item(self, recommendation_id: int) -> bool:
        deleted = await self._storage.soft_delete_saved_recommendation(recommendation_id)
        if deleted:
            self._undo_stack = await self._storage.load_undo_stack()
        return deleted

    async def undo_last_action(self) -> bool:
        action = await self._storage.undo_last_action()
        self._undo_stack = await self._storage.load_undo_stack()
        return action is not None

    # commands (each persists immediately)
    async def set_trait(self, key: str, value: int) -> None:
        self._answers.traits.set(key, value)
        await self._persist()

    async def set_preferences(self, **kwargs) -> None:
        for k, v in kwargs.items():
            if not hasattr(self._answers.preferences, k):
                raise ValueError(f"Unknown preference: {k}")
            if k in ("prefers_tuition_free", "willing_to_relocate", "scholarship_need"):
                v = bool(v)
            if k == "budget_cap":
                v = None if v is None else int(v)
            if k == "location" and not v:
                v = None
            setattr(self._answers.preferences, k, v)
        await self._persist()

    async def set_profile(self, **kwargs) -> None:
        for k, v in kwargs.items():
            if not hasattr(self._answers.profile, k):
                raise ValueError(f"Unknown profile field: {k}")
            setattr(self._answers.profile, k, v or None)
        await self._persist()

    async def set_step(self, step: int) -> None:
        self._answers.step = max(1, min(3, int(step)))
        await self._persist()

    async def submit(self) -> List[dict]:
        # Privacy by construction: only traits + preferences reach the engine.
        recs = self._engine.recommend(
            self._answers.traits,
            self._answers.preferences,
            skills=self._answers.skills,
        )
        payloads = [r.payload() for r in recs]
        await self._persist()
        await self._storage.save_results(payloads)
        return payloads

    async def clear_my_data(self) -> None:
        await self._storage.clear()
        self._answers = IntakeAnswers()

    async def _persist(self) -> None:
        await self._storage.save_answers(self._answers)
    async def _refresh_metrics_cache(self) -> None:
        """Recompute derived summary metrics dynamically from SQLite records and intake state (ST5)."""
        plans = await self.list_assessments()
        status_counts = {state: 0 for state in WORKFLOW_STATES}
        total_shortlisted = 0
        for plan in plans:
            status = plan.get("status", "Draft")
            if status in status_counts:
                status_counts[status] += 1
            total_shortlisted += len(plan.get("items", []))

        saved = self.answers()
        rated_traits = len(saved.get("traits", {}).get("values", {}))
        rated_skills = len(saved.get("skills", {}).get("values", {}))
        total_traits = len(list(self.trait_catalog()))

        top = self.top_colleges()
        top_cluster_name = top[0]["name"] if top else "Not yet rated"
        top_cluster_pct = int(top[0].get("fit_pct", 0)) if top else 0

        self._metrics_cache = {
            "total_plans": len(plans),
            "status_counts": status_counts,
            "total_shortlisted": total_shortlisted,
            "rated_traits": rated_traits,
            "total_traits": total_traits,
            "rated_skills": rated_skills,
            "top_cluster_name": top_cluster_name,
            "top_cluster_pct": top_cluster_pct,
        }

    @property
    def summary_metrics(self) -> dict:
        """Derived state exposed to multiple views without duplicating stored totals (ST1, ST5)."""
        if not hasattr(self, "_metrics_cache"):
            self._metrics_cache = {
                "total_plans": 0,
                "status_counts": {state: 0 for state in WORKFLOW_STATES},
                "total_shortlisted": 0,
                "rated_traits": 0,
                "total_traits": len(list(self.trait_catalog())),
                "rated_skills": 0,
                "top_cluster_name": "Not yet rated",
                "top_cluster_pct": 0,
            }
        return {
            **self._metrics_cache,
            "status_counts": dict(self._metrics_cache["status_counts"]),
        }

    async def create_assessment(
        self,
        student_alias: str,
        preferred_municipality: str = "Any",
        prefers_tuition_free: bool = False,
        notes: str = "",
    ):
        """Create a new Draft assessment plan in SQLite and refresh derived metrics."""
        from app.model.entities import IntakeAnswers

        intake = IntakeAnswers()
        intake.preferences.location = None if preferred_municipality == "Any" else preferred_municipality
        intake.preferences.prefers_tuition_free = bool(prefers_tuition_free)

        assessment_id = await self._storage.create_assessment(intake)
        await self._storage.update_assessment_details(
            assessment_id,
            {
                "student_alias": student_alias,
                "preferred_municipality": preferred_municipality or "Any",
                "prefers_tuition_free": bool(prefers_tuition_free),
                "notes": notes,
            },
        )
        await self._refresh_metrics_cache()
        return assessment_id

    async def update_assessment(
        self,
        assessment_id,
        student_alias: str,
        notes: str = "",
    ) -> bool:
        """Update an existing assessment's alias and notes in SQLite."""
        updated = await self._storage.update_assessment_details(
            assessment_id,
            {"student_alias": student_alias, "notes": notes},
        )
        await self._refresh_metrics_cache()
        return bool(updated)

    async def delete_assessment(self, assessment_id) -> bool:
        """Soft-delete an assessment in SQLite so Undo can restore it (ST3)."""
        deleted = await self._storage.soft_delete_assessment(assessment_id)
        await self._refresh_metrics_cache()
        return bool(deleted)

    async def delete_shortlist_item(self, recommendation_id) -> bool:
        """Soft-delete a saved program recommendation in SQLite so Undo can restore it (ST3)."""
        deleted = await self._storage.soft_delete_saved_recommendation(recommendation_id)
        await self._refresh_metrics_cache()
        return bool(deleted)

    async def transition_assessment_status(
        self,
        assessment_id,
        target_status: str,
    ) -> tuple[bool, str]:
        """Enforce 4-state workflow transitions and return (ok, user_message) (ST2)."""
        try:
            previous = await self._storage.transition_assessment_status(
                assessment_id,
                target_status,
            )
            await self._refresh_metrics_cache()
            return True, f"Updated status from {previous} to {target_status}."
        except ValueError as exc:
            return False, str(exc)

    async def undo_last_action(self) -> tuple[bool, str]:
        """Undo the most recent SQLite delete or status transition (ST3)."""
        action = await self._storage.undo_last_action()
        await self._refresh_metrics_cache()
        if not action:
            return False, "Nothing to undo."
        action_type = action.get("type", "")
        if action_type == "status_transition":
            return True, "Restored previous workflow status."
        if action_type == "assessment_delete":
            return True, "Restored deleted assessment plan."
        if action_type == "recommendation_delete":
            return True, "Restored removed program to shortlist."
        return True, "Last action undone."
