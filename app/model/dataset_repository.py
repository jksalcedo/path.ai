"""Read-only 'database' over the embedded JSON collections."""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

from app.model.entities import HEI, Degree, College, Skill, Offering


class DatasetRepository:
    def __init__(self, data_dir: Optional[str] = None):
        self._dir = Path(data_dir) if data_dir else Path(__file__).resolve().parent.parent / "data"
        self._heis = {}
        self._degrees: List[Degree] = []
        self._hei_ids_by_degree = {}
        self._colleges = {}
        self._skills: List[Skill] = []
        self._load()

    def _load(self) -> None:
        raw_h = json.loads((self._dir / "heis.json").read_text(encoding="utf-8"))["heis"]
        raw_p = json.loads((self._dir / "programs.json").read_text(encoding="utf-8"))["programs"]
        raw_c = json.loads((self._dir / "colleges.json").read_text(encoding="utf-8"))["colleges"]
        raw_s = json.loads((self._dir / "skills.json").read_text(encoding="utf-8"))["skills"]
        self._heis = {h["id"]: HEI(**h) for h in raw_h}
        self._degrees = [
            Degree(id=p["id"], name=p["name"], college_id=p["college_id"],
                    trait_weights=p["trait_weights"], skill_weights=p.get("skill_weights", {}))
            for p in raw_p
        ]
        self._hei_ids_by_degree = {p["id"]: p.get("hei_ids", []) for p in raw_p}
        self._colleges = {c["id"]: College(**c) for c in raw_c}
        self._skills = [Skill(**s) for s in raw_s]

    def heis(self) -> List[HEI]:
        return list(self._heis.values())

    def degrees(self) -> List[Degree]:
        return self._degrees

    def hei(self, hei_id: str) -> Optional[HEI]:
        return self._heis.get(hei_id)

    def offerings_for(self, degree: Degree) -> List[Offering]:
        return [
            Offering(hei_id=hei_id, degree_id=degree.id)
            for hei_id in self._hei_ids_by_degree.get(degree.id, [])
            if hei_id in self._heis
        ]

    def enrich_offerings(self, offerings: List[Offering]) -> List[dict]:
        return [
            {"hei": self._heis[offering.hei_id].__dict__, "campus": offering.campus}
            for offering in offerings
            if offering.hei_id in self._heis
        ]

    def locations(self) -> List[str]:
        return sorted({h.municipality for h in self._heis.values()})
        
    def colleges(self) -> List[College]:
        return list(self._colleges.values())
    
    def college(self, cid) -> Optional[College]: 
        return self._colleges.get(cid)
    
    def skills(self) -> List[Skill]: 
        return self._skills
    
    def skills_for(self, college_ids) -> List[Skill]:
        return [s for s in self._skills if s.college_id in set(college_ids)]