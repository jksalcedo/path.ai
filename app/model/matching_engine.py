"""Two-stage hierarchical matching engine.

Stage A: cluster selection (rule-based or trained decision tree)
Stage B: degree ranking within gated clusters (skill/trait fit + preference bonuses)

Both RuleBasedEngine and JsonDecisionTreeEngine share Stage B logic through
inheritance — only cluster_scores() differs.
"""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Optional

from app.model.dataset_repository import DatasetRepository
from app.model.entities import (
    TRAIT_INFO,
    Preferences,
    Recommendation,
    SkillProfile,
    TraitProfile,
)


class MatchingEngine(ABC):
    """Strategy interface. All engines must implement cluster_scores()."""

    def __init__(self, dataset: DatasetRepository):
        self._ds = dataset

    @abstractmethod
    def cluster_scores(self, traits: dict) -> Dict[str, float]:
        """Return {college_id: score} for all 13 clusters. Scores in [0, 1]."""
        ...

    # --- Shared Stage B logic (inherited by all engines) ---

    @staticmethod
    def _fit(values: dict, weights: dict) -> float:
        total = sum(weights.values()) or 1
        return sum(values.get(k, 3) * w for k, w in weights.items()) / (5 * total)

    @staticmethod
    def _rationale(traits: TraitProfile, weights: dict) -> str:
        ranked = sorted(weights, key=weights.get, reverse=True)
        strong = [t for t in ranked if traits.values.get(t, 3) >= 4][:2]
        labels = " and ".join(TRAIT_INFO[t][0].lower() for t in (strong or ranked[:2]))
        return f"Your {labels} interests line up with the core demands of this field."

    def recommend(
        self,
        traits: TraitProfile,
        prefs: Preferences,
        skills: Optional[SkillProfile] = None,
        top_n: int = 3,
        college_k: int = 3,
    ) -> List[Recommendation]:
        # ---- Stage A: cluster gating ----
        scores = self.cluster_scores(traits.values)
        top_ids = set(
            sorted(scores, key=scores.get, reverse=True)[:college_k]
        )

        # ---- Stage B: degree ranking within gated clusters ----
        results: List[Recommendation] = []
        for degree in self._ds.degrees():
            if degree.college_id not in top_ids:
                continue

            offerings = self._ds.offerings_for(degree)
            offering_heis = [
                self._ds.hei(offering.hei_id)
                for offering in offerings
                if self._ds.hei(offering.hei_id)
            ]
            if not offering_heis:
                continue

            # Degree-level fit: skills if available, else traits.
            skill_weights = degree.skill_weights
            if (
                skills
                and skill_weights
                and any(key in skills.values for key in skill_weights)
            ):
                prog_fit, basis = self._fit(skills.values, skill_weights), "skills"
            else:
                prog_fit, basis = self._fit(traits.values, degree.trait_weights), "traits"

            base = 0.4 * scores[degree.college_id] + 0.6 * prog_fit

            # Preference bonuses (soft, never filter).
            bonus, badges = 0.0, []
            if prefs.prefers_tuition_free and any(
                not hei.requires_tuition for hei in offering_heis
            ):
                bonus += 0.05
                badges.append("Tuition-free option")
            if prefs.budget_cap == 0 and any(
                not hei.requires_tuition for hei in offering_heis
            ):
                bonus += 0.05
                if "Tuition-free option" not in badges:
                    badges.append("Tuition-free option")
            if prefs.location and any(
                hei.municipality == prefs.location for hei in offering_heis
            ):
                bonus += 0.05
                badges.append("Preferred location")
            elif prefs.location and not prefs.willing_to_relocate:
                bonus -= 0.03
            if prefs.scholarship_need and any(
                hei.scholarships for hei in offering_heis
            ):
                bonus += 0.03
                badges.append("Scholarships available")

            results.append(
                Recommendation(
                    degree=degree,
                    college=self._ds.college(degree.college_id),
                    match_pct=round(base * 100),
                    rank_score=min(base + bonus, 1.0),
                    fit_basis=basis,
                    badges=badges,
                    rationale=self._rationale(traits, degree.trait_weights),
                    offerings=self._ds.enrich_offerings(offerings),
                )
            )

        results.sort(key=lambda result: result.rank_score, reverse=True)
        return results[:top_n]


# ---------------------------------------------------------------------------
# Engine 1: Rule-based (CHED rubric dot-product)
# ---------------------------------------------------------------------------

class RuleBasedEngine(MatchingEngine):
    """Cluster scores from normalized weighted dot-product against CHED rubric."""

    def cluster_scores(self, traits: dict) -> Dict[str, float]:
        return {
            college.id: self._fit(traits, college.trait_weights)
            for college in self._ds.colleges()
        }


# ---------------------------------------------------------------------------
# Engine 2: Trained decision tree (JSON rules, pure-Python inference)
# ---------------------------------------------------------------------------

class JsonDecisionTreeEngine(MatchingEngine):
    """Cluster scores from an exported decision tree. No numpy/scipy at runtime.

    Every cluster receives a score (0.0 when absent from the leaf distribution)
    so Stage B never KeyErrors.
    """

    def __init__(self, dataset: DatasetRepository, rules_path: Optional[str] = None):
        super().__init__(dataset)
        path = (
            Path(rules_path)
            if rules_path
            else Path(__file__).resolve().parent.parent / "data" / "model_rules.json"
        )
        rules = json.loads(path.read_text(encoding="utf-8"))
        self._nodes: Dict[int, dict] = {n["id"]: n for n in rules["nodes"]}
        self._root: int = rules.get("root", 0)

    def cluster_scores(self, traits: dict) -> Dict[str, float]:
        node = self._nodes[self._root]
        while not node.get("leaf"):
            value = traits.get(node["feature"], 3)
            node = self._nodes[
                node["left"] if value <= node["threshold"] else node["right"]
            ]
        distribution = node.get("distribution") or {node["class"]: 1.0}
        scores = {college.id: 0.0 for college in self._ds.colleges()}
        scores.update(
            {label: float(score) for label, score in distribution.items()}
        )
        return scores
