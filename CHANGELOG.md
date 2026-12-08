# Changelog

This project follows a human-maintained changelog. Entries describe repository changes and do not imply that a public release was published.

## [1.0.0] - Unreleased

### Added

- Python project metadata, pinned runtime/development dependencies, Ruff and coverage configuration.
- A separate pinned packaging dependency set for standalone Windows builds.
- GitHub Actions quality workflow for Ruff and pytest on every push and pull request.
- Responsive welcome-screen screenshots and complete setup, testing, architecture, privacy, and project-status documentation.
- CS 3110 manuscript draft, requirements traceability matrix, Mermaid UML suite, architecture decisions, and test evidence.

### Changed

- Removed duplicate controller/validator implementations and used shared validation helpers.
- Recomputed summary metrics from current stored state and corrected feedback for unsuccessful undo operations.
- Aligned application log placement with the platform/Flet data directory.

### Release status

- Pre-release builds `v1.0.0-beta.1` and `v1.0.0-beta.2` were published on 7 December 2026 with Windows and Android artifacts.
- No stable `v1.0.0` release has been published.
- Standalone package and clean-machine verification status is recorded in `docs/cs3110/test-evidence.md`.
