# Changelog

This project follows a human-maintained changelog. Entries describe repository changes and do not imply that a public release was published.

## [Unreleased]

### Added

- Structured project documentation by purpose under `docs/`, including generated evidence outputs.
- Layer-boundary and traceability-reference checks under `tools/`, also run in CI.

### Changed

- Captured pytest and branch-coverage results from annotated tag `v1.0.1` and reorganized the CS 3110 documentation links.
- Clarified that repository/package version `1.0.1` is unreleased and corrected local build examples to match it.

## [1.0.1] - 2026-12-09

### Fixed

- Android builds no longer package `flet[all]` (and therefore `flet-cli`/`watchdog`, which has no Android wheels). `flet build` installs `pyproject.toml` `[project] dependencies`, so that list now pins plain `flet==0.86.5`; desktop/CLI extras remain in `requirements.txt` for host tooling.
- Windows builds no longer fail with `UnicodeEncodeError` when Flet's Rich output writes emoji to a cp1252 console (`--no-rich-output` plus UTF-8 stdio).
- Native builds override `jni` to `1.2.1`, because Flet 0.86.5's build template pins `jni: 1.0.0` while current Flutter plugins generate bindings that require `jni >= 1.2.0` (fixed upstream in Flet 1.0.4, flet-dev/flet#6920).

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
- Standalone package and clean-machine verification status is recorded in `docs/testing/test-evidence.md`.
