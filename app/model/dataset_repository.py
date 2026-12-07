"""Read-only relational repository over the embedded JSON collections.

Reference model:
    HEI --< Offering >-- Degree --> College
    College --> Skill
"""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List, Optional

from app.model.entities import College, Degree, HEI, Offering, Program, Skill


class DatasetRepository:
    def __init__(self, data_dir: Optional[str] = None):
        self._dir = Path(data_dir) if data_dir else Path(__file__).resolve().parent.parent / "data"
        self._heis: Dict[str, HEI] = {}
        self._programs: List[Program] = []
        self._degrees: Dict[str, Degree] = {}
        self._offerings_by_degree: Dict[str, List[Offering]] = defaultdict(list)
        self._colleges: Dict[str, College] = {}
        self._skills: List[Skill] = []
        self._load()

    def _read_collection(self, filename: str, collection: str) -> list:
        path = self._dir / filename
        if not path.exists():
            return []
        data = json.loads(path.read_text(encoding="utf-8"))
        return data.get(collection, [])

    def _load(self) -> None:
        raw_h = self._read_collection("heis.json", "heis")
        raw_p = self._read_collection("programs.json", "programs")
        raw_d = self._read_collection("degrees.json", "degrees")
        raw_o = self._read_collection("offerings.json", "offerings")
        raw_c = self._read_collection("colleges.json", "colleges")
        raw_s = self._read_collection("skills.json", "skills")

        self._heis = {h["id"]: HEI(**h) for h in raw_h}
        self._colleges = {c["id"]: College(**c) for c in raw_c}
        self._skills = [Skill(**s) for s in raw_s]
        # programs.json is a legacy/compatibility export. It is only used to
        # seed a relational dataset that is missing degrees.json, or to fill
        # degree skill weights in an older data directory.
        seed_programs = [
            Program(
                id=p["id"],
                name=p["name"],
                college_id=p["college_id"],
                trait_weights=p["trait_weights"],
                hei_ids=tuple(p["hei_ids"]),
                skill_weights=p.get("skill_weights", {}),
            )
            for p in raw_p
        ]

        # programs.json carries the Layer 3 skill weights; degrees.json is the
        # canonical relational record, so merge the skill weights by degree ID.
        program_by_id = {p.id.casefold(): p for p in seed_programs}
        self._degrees = {}
        for item in raw_d:
            skill_weights = item.get("skill_weights") or {}
            if not skill_weights:
                program = program_by_id.get(item["id"].casefold())
                if program is not None:
                    skill_weights = program.skill_weights
            self._degrees[item["id"]] = Degree(
                id=item["id"],
                name=item["name"],
                college_id=item["college_id"],
                trait_weights=item["trait_weights"],
                skill_weights=skill_weights,
            )

        # Older datasets may only ship programs.json; derive degrees from it so
        # the relational engine still works with a legacy data directory.
        if not self._degrees:
            for program in seed_programs:
                self._degrees[program.id] = Degree(
                    id=program.id,
                    name=program.name,
                    college_id=program.college_id,
                    trait_weights=program.trait_weights,
                    skill_weights=program.skill_weights,
                )

        degree_id_by_casefold = {
            degree_id.casefold(): degree_id for degree_id in self._degrees
        }
        self._offerings_by_degree.clear()
        for item in raw_o:
            degree_id = degree_id_by_casefold.get(
                item["degree_id"].casefold(), item["degree_id"]
            )
            self._offerings_by_degree[degree_id].append(
                Offering(
                    hei_id=item["hei_id"],
                    degree_id=degree_id,
                    campus=item.get("campus"),
                )
            )

        # Legacy datasets embed HEI IDs directly on each program and have no
        # offerings.json; synthesize the junction rows so Stage B still works.
        if not raw_o:
            for program in seed_programs:
                degree_id = degree_id_by_casefold.get(
                    program.id.casefold(), program.id
                )
                self._offerings_by_degree[degree_id] = [
                    Offering(hei_id=hei_id, degree_id=degree_id)
                    for hei_id in program.hei_ids
                    if hei_id in self._heis
                ]

        # The canonical model is relational. Always expose the legacy Program
        # API by deriving it from degrees + offerings, so programs.json cannot
        # drift from degrees.json at runtime.
        hei_ids_by_degree = {
            degree_id: tuple(
                offering.hei_id for offering in offerings
            )
            for degree_id, offerings in self._offerings_by_degree.items()
        }
        self._programs = [
            Program(
                id=degree.id,
                name=degree.name,
                college_id=degree.college_id,
                trait_weights=degree.trait_weights,
                hei_ids=hei_ids_by_degree.get(degree.id, ()),
                skill_weights=degree.skill_weights,
            )
            for degree in self._degrees.values()
        ]

    # --- HEIs ---

    def heis(self) -> List[HEI]:
        return list(self._heis.values())

    def hei(self, hei_id: str) -> Optional[HEI]:
        return self._heis.get(hei_id)

    def locations(self) -> List[str]:
        return sorted({heit.municipality for heit in self._heis.values()})

    # --- colleges / skills ---

    def colleges(self) -> List[College]:
        return list(self._colleges.values())

    def college(self, college_id: str) -> Optional[College]:
        return self._colleges.get(college_id)

    def skills(self) -> List[Skill]:
        return list(self._skills)

    def skills_for(self, college_ids: List[str]) -> List[Skill]:
        ids = set(college_ids)
        return [skill for skill in self._skills if skill.college_id in ids]

    # --- legacy flat program API (kept for compatibility) ---

    def programs(self) -> List[Program]:
        return list(self._programs)

    def heis_for(self, program: Program) -> List[HEI]:
        return [self._heis[i] for i in program.hei_ids if i in self._heis]

    # --- relational degree API ---

    def degrees(self) -> List[Degree]:
        return list(self._degrees.values())

    def offerings_for(self, degree: Degree) -> List[Offering]:
        return list(self._offerings_by_degree.get(degree.id, []))

    def enrich_offerings(self, offerings: List[Offering]) -> List[dict]:
        """Attach full HEI details and a campus fallback to each offering."""
        enriched = []
        for offering in offerings:
            hei = self.hei(offering.hei_id)
            if hei:
                enriched.append(
                    {
                        "hei": asdict(hei),
                        "campus": offering.campus or hei.municipality,
                    }
                )
        return enriched
