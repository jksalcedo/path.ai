"""Validate the requirements matrix and the repository paths it cites."""

from __future__ import annotations

import argparse
import glob
import re
import sys
from pathlib import Path

PATH_SUFFIXES = (".py", ".md", ".png", ".csv", ".yml", ".yaml", ".json")


def _is_path_reference(value: str) -> bool:
    return (
        "/" in value
        or value.endswith(PATH_SUFFIXES)
        or value.startswith(("./", "../"))
    )


def _reference_exists(root: Path, reference: str) -> bool:
    candidate = root.joinpath(*Path(reference).parts)
    if "*" in reference or "?" in reference:
        return bool(glob.glob(str(candidate), recursive=True))
    return candidate.exists()


def check_matrix(root: Path, matrix_path: Path) -> tuple[list[str], int, int]:
    if not matrix_path.is_file():
        return [f"Traceability matrix not found: {matrix_path}"], 0, 0

    errors: list[str] = []
    rows: list[list[str]] = []
    for line_number, line in enumerate(matrix_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 5 or cells[0] in {"ID", "---"} or set(cells[0]) <= {"-", ":"}:
            continue
        rows.append(cells)

    identifiers: set[str] = set()
    reference_count = 0
    for row_number, cells in enumerate(rows, 1):
        identifier = cells[0].strip("`")
        if not identifier or identifier in identifiers:
            errors.append(f"Matrix row {row_number}: missing or duplicate requirement ID {identifier!r}")
        identifiers.add(identifier)

        if not cells[2] or not cells[3]:
            errors.append(f"{identifier}: implementation and verification evidence columns must be filled")

        for cell in cells[2:4]:
            for match in re.finditer(r"`([^`]+)`", cell):
                reference = match.group(1).strip().rstrip(".,;:")
                if not _is_path_reference(reference):
                    continue
                reference_count += 1
                if not _reference_exists(root, reference):
                    errors.append(f"{identifier}: cited path does not exist: {reference}")

    if not rows:
        errors.append("No requirement rows found in the traceability matrix.")
    return errors, len(rows), reference_count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="repository source root (defaults to this checkout)",
    )
    parser.add_argument(
        "--matrix",
        type=Path,
        help="matrix to validate (defaults to docs/requirements/traceability-matrix.md)",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    matrix_path = args.matrix.resolve() if args.matrix else root / "docs" / "requirements" / "traceability-matrix.md"
    if not args.matrix and not matrix_path.is_file():
        matrix_path = root / "docs" / "cs3110" / "traceability-matrix.md"

    errors, row_count, reference_count = check_matrix(root, matrix_path)
    if errors:
        print(f"FAIL: traceability check found {len(errors)} issue(s).")
        print("\n".join(errors))
        return 1

    print(f"PASS: validated {row_count} requirement rows and {reference_count} cited paths.")
    try:
        matrix_label = matrix_path.relative_to(Path.cwd())
    except ValueError:
        matrix_label = Path(matrix_path.name)
    print(f"Matrix: {matrix_label}")
    print(f"Source root: {root.name}")
    print("This checks matrix structure and path existence, not requirement behavior or test coverage.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
