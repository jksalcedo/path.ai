"""Domain entities for Path.AI (Model layer — no Flet imports).

Three-layer intake:
  Layer 1 -> Preferences (model-adjacent) + StudentProfile (never matched)
  Layer 2 -> TraitProfile   (scores academic clusters)
  Layer 3 -> SkillProfile   (ranks degrees within a cluster)

Relational data model:
  HEI ──< Offering >── Degree ──> College
  College ──> Skill
"""
from __future__ import annotations
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TRAIT_KEYS = (
    "analytical", "creative", "technical",
    "people", "organizational", "entrepreneurial",
)

TRAIT_INFO: Dict[str, Tuple[str, str]] = {
    "analytical":      ("Analytical", "Logic, numbers, and problem-solving"),
    "creative":        ("Creative", "Design, writing, and original ideas"),
    "technical":       ("Technical", "Computers, tools, and building systems"),
    "people":          ("People-oriented", "Helping, teaching, and teamwork"),
    "organizational":  ("Organizational", "Planning, detail, and order"),
    "entrepreneurial": ("Entrepreneurial", "Business, selling, and leading ventures"),
}


# ---------------------------------------------------------------------------
# Reference data entities (read-only, loaded from embedded JSON)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class HEI:
    """Higher Education Institution."""
    id: str
    name: str
    municipality: str
    type: str                          # "SUC" | "LUC" | "Private"
    requires_tuition: bool
    scholarships: bool
    tuition_note: str

@dataclass(frozen=True)
class College:
    """Academic cluster (Layer 2 scoring target). 13 total."""
    id: str
    name: str
    trait_weights: Dict[str, int]      # trait_key -> 0..3


@dataclass(frozen=True)
class Skill:
    """Layer 3 skill item, bound to exactly one cluster."""
    id: str
    college_id: str
    label: str
    hint: str

@dataclass(frozen=True)
class Degree:
    """CHED-standardized degree program (ML prediction target).

    Trait/skill weights belong to the degree itself, not to any specific
    institution's offering — this is what makes the relational model work.
    """
    id: str
    name: str
    college_id: str
    trait_weights: Dict[str, int]      # trait_key -> 0..3
    skill_weights: Dict[str, int] = field(default_factory=dict)  # skill_id -> 0..3


@dataclass(frozen=True)
class Offering:
    """Junction: links an HEI to a Degree at a specific campus."""
    hei_id: str
    degree_id: str
    campus: Optional[str] = None       # None → falls back to HEI municipality

@dataclass(frozen=True)
class Offering:
    """Junction table: Maps an HEI to a Degree, with optional campus info."""
    hei_id: str
    degree_id: str
    campus: Optional[str] = None

# ---------------------------------------------------------------------------
# Student input entities
# ---------------------------------------------------------------------------

@dataclass
class TraitProfile:
    """Layer 2. Six traits, each rated 1–5."""
    values: Dict[str, int] = field(
        default_factory=lambda: {t: 3 for t in TRAIT_KEYS}
    )

    def set(self, key: str, value: int) -> None:
        if key not in TRAIT_KEYS: raise ValueError(f"Unknown trait: {key}")
        self.values[key] = max(1, min(5, int(value)))

@dataclass
class SkillProfile:
    """Layer 3. Sparse dict — only answered skills are stored."""
    values: Dict[str, int] = field(default_factory=dict)
    def set(self, key: str, value: int) -> None:
        self.values[key] = max(1, min(5, int(value)))

@dataclass
class Preferences:
    """Layer 1, model-adjacent only. These apply soft ranking boosts."""
    prefers_tuition_free: bool = False
    location: Optional[str] = None
    willing_to_relocate: bool = False
    scholarship_need: bool = False

@dataclass
class StudentProfile:
    strand: Optional[str] = None
    grade_band: Optional[str] = None
    gender: Optional[str] = None

@dataclass
class IntakeAnswers:
    """Complete intake state across all three layers."""
    preferences: Preferences = field(default_factory=Preferences)
    profile: StudentProfile = field(default_factory=StudentProfile)
    traits: TraitProfile = field(default_factory=TraitProfile)
    skills: SkillProfile = field(default_factory=SkillProfile)
    step: int = 1                      # 1 | 2 | 3

    def to_dict(self) -> dict: return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> IntakeAnswers:
        """Reconstruct from persisted JSON. Tolerates unknown keys from
        older schema versions (e.g., removed budget_cap field)."""
        traits = TraitProfile()
        traits.values.update(d.get("traits", {}).get("values", {}))

        prefs = {k: v for k, v in d.get("preferences", {}).items()
                 if k in Preferences.__dataclass_fields__}
        prof = {k: v for k, v in d.get("profile", {}).items()
                if k in StudentProfile.__dataclass_fields__}

        return cls(
            preferences=Preferences(**prefs), profile=StudentProfile(**prof),
            traits=traits, skills=SkillProfile(dict(d.get("skills", {}).get("values", {}))),
            step=d.get("step", 1),
        )


# ---------------------------------------------------------------------------
# Output entity
# ---------------------------------------------------------------------------

@dataclass
class Recommendation:
    """Single recommendation result returned by the engine.

    Payload shape consumed by the View layer:
      - degree + college: what was recommended and which field it belongs to
      - offerings: list of enriched dicts with full HEI details + campus
      - fit_basis: "skills" if Layer 3 contributed, "traits" otherwise
    """
    degree: Degree
    college: College
    match_pct: int                     # round(base * 100), displayed to user
    rank_score: float                  # base + bonus, used for sorting only
    badges: List[str]
    rationale: str
    offerings: List[dict]              # enriched via DatasetRepository.enrich_offerings()
    fit_basis: str = "traits"          # "skills" | "traits"

    def payload(self) -> dict:
        """JSON-safe, view-ready dict. Also what gets persisted."""
        return asdict(self)
