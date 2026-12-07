"""PathAIController — the internal API the Flet View layer calls.
In-process, offline, no HTTP"""
from __future__ import annotations

import inspect
from typing import Callable, List, Optional

from app.model.dataset_repository import DatasetRepository
from app.model.entities import TRAIT_INFO, IntakeAnswers, SkillProfile
from app.model.matching_engine import RuleBasedEngine, JsonDecisionTreeEngine
from app.model.storage_repository import (
    ASSESSMENT_TRANSITIONS,
    ASSESSMENT_STATUSES,
    SQLiteRepository,
    get_user_db_path,
)


class PathAIController:
    def __init__(
        self,
        repo: Optional[SQLiteRepository] = None,
        data_dir: Optional[str] = None,
    ):
        self._storage = repo or SQLiteRepository(get_user_db_path())
        self._dataset = DatasetRepository(data_dir)
        try:
            from app.model.json_tree_engine import JsonDecisionTreeEngine
            self._engine = JsonDecisionTreeEngine(self._dataset)
        except (FileNotFoundError, KeyError, ImportError):
            from app.model.matching_engine import RuleBasedEngine
            self._engine = RuleBasedEngine(self._dataset)
        self.auto_purged = False
        self._answers = IntakeAnswers()
        self._undo_stack: List[dict] = []
        self._listeners: List[Callable[[], object]] = []

    async def initialize(self) -> None:
        self.auto_purged = await self._storage.purge_if_expired()
        self._answers = await self._storage.load_answers() or IntakeAnswers()
        await self._storage.touch()
        self._undo_stack = await self._storage.load_undo_stack()

    def add_listener(self, listener: Callable[[], object]) -> Callable[[], None]:
        if not callable(listener):
            raise TypeError("Listener must be callable")
        if listener not in self._listeners:
            self._listeners.append(listener)

        def unsubscribe() -> None:
            self.remove_listener(listener)

        return unsubscribe

    def remove_listener(self, listener: Callable[[], object]) -> None:
        if listener in self._listeners:
            self._listeners.remove(listener)

    async def _notify_listeners(self) -> None:
        for listener in tuple(self._listeners):
            result = listener()
            if inspect.isawaitable(result):
                await result

    # queries
    def trait_catalog(self) -> List[dict]:
        return [{"key": k, "label": l, "hint": h} for k, (l, h) in TRAIT_INFO.items()]

    def college_catalog(self) -> List[dict]:
        return [{"id": c.id, "name": c.name} for c in self._dataset.colleges()]

    def top_colleges(self, k: int = 3) -> List[dict]:
        scores = self._engine.cluster_scores(self._answers.traits.values)
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:k]
        return [{"id": cid, "name": self._dataset.college(cid).name,
                "fit_pct": round(score * 100)} for cid, score in ranked]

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

    async def save_recommendation_plan(
        self, recommendations: List[dict], assessment_id: Optional[str] = None
    ) -> List[int]:
        assessment_id = assessment_id or self._storage.CURRENT_ASSESSMENT_ID
        if assessment_id == self._storage.CURRENT_ASSESSMENT_ID:
            await self._persist()
        recommendation_ids = [
            await self._storage.create_saved_recommendation(assessment_id, payload)
            for payload in recommendations
        ]
        await self._notify_listeners()
        return recommendation_ids

    async def search_assessments(self, **filters) -> List[dict]:
        return await self._storage.search_assessments(**filters)

    async def update_assessment_details(
        self, assessment_id: str, details: Optional[dict] = None, **updates
    ) -> bool:
        merged_details = dict(details or {})
        merged_details.update(updates)
        updated = await self._storage.update_assessment_details(
            assessment_id, merged_details
        )
        if updated:
            await self._notify_listeners()
        return updated

    async def transition_assessment_status(
        self, assessment_id: str, new_status: str
    ) -> str:
        assessment = await self._storage.get_assessment(assessment_id)
        if assessment is None or assessment["deleted"]:
            raise KeyError(f"Assessment not found: {assessment_id}")
        current_status = assessment["status"]
        allowed_status = ASSESSMENT_TRANSITIONS.get(current_status)
        if new_status not in ASSESSMENT_STATUSES or new_status != allowed_status:
            raise ValueError(
                "[ERR-WF-001] Invalid transition "
                f"from {current_status} to {new_status}; "
                f"expected {allowed_status or 'no further status'}."
            )
        previous_status = await self._storage.transition_assessment_status(
            assessment_id, new_status
        )
        if previous_status is None:
            raise KeyError(f"Assessment not found: {assessment_id}")
        self._undo_stack = await self._storage.load_undo_stack()
        await self._notify_listeners()
        return new_status

    async def delete_assessment(self, assessment_id: str) -> bool:
        deleted = await self._storage.soft_delete_assessment(assessment_id)
        if deleted:
            self._undo_stack = await self._storage.load_undo_stack()
            await self._notify_listeners()
        return deleted

    async def delete_recommendation(self, recommendation_id: int) -> bool:
        deleted = await self._storage.soft_delete_saved_recommendation(
            recommendation_id
        )
        if deleted:
            self._undo_stack = await self._storage.load_undo_stack()
            await self._notify_listeners()
        return deleted

    async def undo_last_action(self) -> bool:
        action = await self._storage.undo_last_action()
        self._undo_stack = await self._storage.load_undo_stack()
        if action is None:
            return False
        await self._notify_listeners()
        return True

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
        await self._notify_listeners()
        return payloads

    async def clear_my_data(self) -> None:
        await self._storage.clear()
        self._answers = IntakeAnswers()
        self._undo_stack = []
        await self._notify_listeners()

    async def _persist(self) -> None:
        await self._storage.save_answers(self._answers)
        await self._notify_listeners()
