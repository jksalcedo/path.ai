"""Check that application imports respect the model/controller/view boundaries."""

from __future__ import annotations

import argparse
import ast
import importlib.util
import sys
from pathlib import Path


def _module_name(source_path: Path, root: Path) -> str:
    parts = list(source_path.relative_to(root).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _imported_module(node: ast.Import | ast.ImportFrom, current_module: str) -> list[str]:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]

    if node.level == 0:
        return [node.module or ""]

    package = current_module
    if not package.endswith(".__init__") and not package.endswith("app"):
        package = package.rpartition(".")[0]
    relative_name = "." * node.level + (node.module or "")
    try:
        return [importlib.util.resolve_name(relative_name, package)]
    except ImportError:
        return [relative_name]


def check_layers(root: Path) -> tuple[list[str], int, int]:
    app_dir = root / "app"
    if not app_dir.is_dir():
        return [f"Application source directory not found: {app_dir}"], 0, 0

    forbidden = {
        "app.model": ("app.controller", "app.view", "flet"),
        "app.controller": ("app.view", "flet"),
    }
    violations: list[str] = []
    checked_files = 0
    checked_imports = 0

    for layer, blocked_prefixes in forbidden.items():
        layer_dir = root.joinpath(*layer.split("."))
        for source_path in sorted(layer_dir.rglob("*.py")):
            checked_files += 1
            current_module = _module_name(source_path, root)
            try:
                tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
            except (OSError, SyntaxError) as exc:
                violations.append(f"{source_path.relative_to(root)}: cannot parse source: {exc}")
                continue

            for node in ast.walk(tree):
                if not isinstance(node, (ast.Import, ast.ImportFrom)):
                    continue
                imported_modules = _imported_module(node, current_module)
                checked_imports += len(imported_modules)
                for imported_module in imported_modules:
                    if any(
                        imported_module == prefix or imported_module.startswith(f"{prefix}.")
                        for prefix in blocked_prefixes
                    ):
                        violations.append(
                            f"{source_path.relative_to(root)}:{node.lineno}: "
                            f"forbidden {layer} dependency on {imported_module}"
                        )

    return violations, checked_files, checked_imports


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="repository source root (defaults to this checkout)",
    )
    args = parser.parse_args()
    root = args.root.resolve()

    violations, checked_files, checked_imports = check_layers(root)
    if violations:
        print(f"FAIL: {len(violations)} layer boundary violation(s) in {root}")
        print("\n".join(violations))
        return 1

    print(f"PASS: layer boundaries hold for {checked_files} source files.")
    print(f"Checked {checked_imports} imports under app.model and app.controller.")
    print("Model has no controller/view/Flet imports; controller has no view/Flet imports.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
