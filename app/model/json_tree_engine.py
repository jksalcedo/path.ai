"""On-device decision tree inference over exported JSON rules.
"""
import json
from pathlib import Path
from typing import Dict, List, Optional

from app.model.dataset_repository import DatasetRepository
from app.model.entities import Preferences, Recommendation, SkillProfile, TraitProfile
from app.model.matching_engine import RuleBasedEngine


class JsonDecisionTreeEngine(RuleBasedEngine):
    """Replaces Stage A (cluster ranking) with a trained decision tree.
    Stage B (degree ranking within clusters) and preference bonuses are
    inherited unchanged from RuleBasedEngine."""

    def __init__(self, dataset: DatasetRepository, rules_path: Optional[str] = None):
        super().__init__(dataset)
        p = (Path(rules_path) if rules_path
             else Path(__file__).resolve().parent.parent / "data" / "model_rules.json")
        rules = json.loads(p.read_text(encoding="utf-8"))
        self._nodes: Dict[int, dict] = {n["id"]: n for n in rules["nodes"]}
        self._root: int = rules.get("root", 0)

    def cluster_scores(self, traits: dict) -> dict:
        """Walk the tree to a leaf; return the class distribution as scores."""
        node = self._nodes[self._root]
        while not node.get("leaf"):
            v = traits.get(node["feature"], 3)
            node = self._nodes[node["left"] if v <= node["threshold"] else node["right"]]
        dist = node.get("distribution") or {node["class"]: 1.0}
        # Ensure every cluster has a score so Stage B never KeyErrors
        base = super().cluster_scores(traits)
        base.update(dist)
        return base
    