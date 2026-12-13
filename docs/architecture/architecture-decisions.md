# Architecture Decisions

These records summarize decisions observable in the implementation. They are documentation of the current design, not proof that the choices were formally approved before implementation.

## ADR-001: Local layered application with Flet

- **Status:** Implemented.
- **Context:** The project requires a student-facing application that runs without an account or remote recommendation service.
- **Decision:** Use Python/Flet views calling an in-process controller, with model and persistence logic separated from the UI.
- **Consequences:** Shared Python code and no app API deployment; UI/controller coupling is limited to the controller boundary. Flet packaging and runtime compatibility must be verified for each target platform.
- **Evidence:** `main.py`, `app/controller/pathai_controller.py`, `app/view/`.

## ADR-002: JSON reference dataset and SQLite user data

- **Status:** Implemented.
- **Context:** Reference data is bundled with the app; student intake and saved plans require local persistence.
- **Decision:** Keep static HEI/program/rule data in JSON and user-generated data in SQLite under the OS/Flet application-data directory.
- **Consequences:** Offline access and no hosted student database; reference data updates require a new app build, while local data requires expiry/clear behavior and database migration care.
- **Evidence:** `app/data/*.json`, `app/model/dataset_repository.py`, `app/model/storage_repository.py`.

## ADR-003: Strategy-based scoring with pure-Python JSON rules

- **Status:** Implemented.
- **Context:** Recommendation logic should work offline and be testable independently of the UI.
- **Decision:** Use a shared `MatchingEngine` ranking implementation with `JsonDecisionTreeEngine` for cluster scores and `RuleBasedEngine` as a fallback.
- **Consequences:** No external inference service or runtime numerical stack is required for recommendation. Rule quality, data provenance, and score calibration remain open validation risks.
- **Evidence:** `app/model/matching_engine.py`, `app/data/model_rules.json`, `tests/test_recommender.py`.

## ADR-004: SQLite transaction and workflow boundary

- **Status:** Implemented.
- **Context:** Saved plans need to support state transitions and undoable delete operations without a server.
- **Decision:** Store assessments, recommendation payloads, status, and undo state in SQLite; centralize persistence in `SQLiteStorageRepository`.
- **Consequences:** Local transactional behavior and deterministic tests; backups, multi-device synchronization, and recovery after device loss are out of scope.
- **Evidence:** `app/model/storage_repository.py`, `tests/test_storage_repository.py`, `tests/test_workflow_undo.py`.

## ADR-005: GPL-3.0-only project license declaration

- **Status:** Declared; team copyright/ownership details need review.
- **Context:** A GNU GPL version 3 license text exists in the repository.
- **Decision:** Preserve that `LICENSE` file and declare `GPL-3.0-only` in `pyproject.toml`.
- **Consequences:** Distribution must comply with GPL-3.0-only obligations; maintainers should confirm authorship, dependency/license compatibility, and whether this is the intended course/team license before publishing.
- **Evidence:** `LICENSE`, `pyproject.toml`.
