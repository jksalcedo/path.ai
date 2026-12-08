# Dependency and License Review

## Project license

The repository's `LICENSE` begins with the GNU General Public License, Version 3 (29 June 2007). Project metadata declares `GPL-3.0-only` in `pyproject.toml`. Those declarations are consistent. The license file does not identify a project-specific copyright holder; the team must confirm ownership and any required attribution before publishing.

## Direct dependency metadata

License identifiers below were read from installed distribution metadata for the exact versions pinned by this project. The `setuptools` build backend version is pinned in `pyproject.toml`; its MIT license identifier is based on the upstream project metadata and must be reconfirmed if that pin changes.

| Dependency | Pinned version | License reported / identifier |
|---|---:|---|
| Flet | 0.86.5 | Apache-2.0 |
| HTTPX | 0.28.1 | BSD-3-Clause |
| FastAPI | 0.115.12 | MIT |
| Starlette | 0.46.2 | BSD-3-Clause |
| pytest | 9.2.0 | MIT |
| pytest-asyncio | 1.5.0 | Apache-2.0 |
| pytest-cov | 7.1.0 | MIT |
| coverage.py | 7.18.0 | Apache-2.0 |
| Ruff | 0.17.6 | MIT |
| PyInstaller | 6.22.3 | GPL-2.0-or-later with a special exception for distributing programs built with PyInstaller |
| setuptools (build backend) | 80.9.0 | MIT |

The runtime packages and all their transitive dependencies are not exhaustively audited here. Flet's `[all]` extra installs additional packages; a distribution should include an SBOM/notices inventory for the complete resolved dependency graph and retain required third-party notices. This document is a metadata review, not legal advice or a substitute for checking each license's text and compatibility.
