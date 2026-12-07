"""Read-only relational data repository over the embedded JSON collections."""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List, Optional

from app.model.entities import College, Degree, HEI, Offering, Skill


class DatasetRepository:
    def __init__(self, data_dir: Optional[str] = None):
        self._dir = (
            Path(data_dir)
            if data_dir
            else Path(__file__).resolve().parent.parent / "data"
        )
        self._heis: Dict[str, HEI] = {}
        self._colleges: Dict[str, College] = {}
        self._skills: List[Skill] = []
        self._degrees: Dict[str, Degree] = {}
        self._offerings_by_degree: Dict[str, List[Offering]] = defaultdict(list)
        self._load()

    def _read_collection(self, filename: str, collection: str) -> list:
        path = self._dir / filename
        data = json.loads(path.read_text(encoding="utf-8"))
        return data[collection]

    def _load(self) -> None:
        self._heis = {
            item["id"]: HEI(**item)
            for item in self._read_collection("heis.json", "heis")
        }
        self._colleges = {
            item["id"]: College(**item)
            for item in self._read_collection("colleges.json", "colleges")
        }
        self._skills = [
            Skill(**item)
            for item in self._read_collection("skills.json", "skills")
        ]
        self._degrees = {
            item["id"]: Degree(**item)
            for item in self._read_collection("degrees.json", "degrees")
        }
        self._offerings_by_degree.clear()
        for item in self._read_collection("offerings.json", "offerings"):
            offering = Offering(**item)
            self._offerings_by_degree[offering.degree_id].append(offering)

    def heis(self) -> List[HEI]:
        return list(self._heis.values())

    def hei(self, hei_id: str) -> Optional[HEI]:
        return self._heis.get(hei_id)

    def locations(self) -> List[str]:
        return sorted({hei.municipality for hei in self._heis.values()})

    def colleges(self) -> List[College]:
        return list(self._colleges.values())

    def college(self, college_id: str) -> Optional[College]:
        return self._colleges.get(college_id)

    def skills(self) -> List[Skill]:
        return list(self._skills)

    def skills_for(self, college_ids: List[str]) -> List[Skill]:
        ids = set(college_ids)
        return [skill for skill in self._skills if skill.college_id in ids]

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
                enriched.append({
                    "hei": asdict(hei),
                    "campus": offering.campus or hei.municipality,
                })
        return enriched
