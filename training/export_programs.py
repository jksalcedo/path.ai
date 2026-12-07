"""Regenerate the legacy programs.json compatibility export.

The runtime model is relational (degrees.json + offerings.json). programs.json
only exists so older callers and tests that use the flat ``Program`` API keep
working. Never edit programs.json by hand: change degrees.json/offerings.json
and re-run this script.

Run from the repository root:
    python training/export_programs.py
"""
from __future__ import annotations

import json
from pathlib import Path

DATA = Path("app/data")
DEGREES = DATA / "degrees.json"
OFFERINGS = DATA / "offerings.json"
OUTPUT = DATA / "programs.json"

STATUS = (
    "Generated compatibility export of degrees.json + offerings.json; do not "
    "edit by hand. Run training/export_programs.py after changing the "
    "relational data. All weights DRAFT - requires expert labeling."
)


def main() -> None:
    degrees = json.loads(DEGREES.read_text(encoding="utf-8"))["degrees"]
    offerings = json.loads(OFFERINGS.read_text(encoding="utf-8"))["offerings"]

    heis_by_degree: dict[str, set[str]] = {}
    for offering in offerings:
        heis_by_degree.setdefault(offering["degree_id"].casefold(), set()).add(
            offering["hei_id"]
        )

    programs = [
        {
            "id": degree["id"],
            "name": degree["name"],
            "college_id": degree["college_id"],
            "trait_weights": degree["trait_weights"],
            "skill_weights": degree.get("skill_weights", {}),
            "hei_ids": sorted(heis_by_degree.get(degree["id"].casefold(), set())),
        }
        for degree in degrees
    ]

    lines = [
        "{",
        "  \"status\": " + json.dumps(STATUS, ensure_ascii=False) + ",",
        "  \"programs\": [",
    ]
    lines.append(
        ",\n".join(
            "    " + json.dumps(program, ensure_ascii=False) for program in programs
        )
    )
    lines.extend(["  ]", "}"])
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"{len(programs)} programs -> {OUTPUT}")


if __name__ == "__main__":
    main()
