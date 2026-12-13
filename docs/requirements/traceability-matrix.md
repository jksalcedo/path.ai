# Requirements Traceability Matrix

**Status:** Repository-grounded draft. The official course rubric/template was not available alongside this repository; confirm identifiers and wording against the instructor's current rubric.

| ID | Requirement / acceptance intent | Implementation evidence | Verification evidence | Status / gap |
|---|---|---|---|---|
| FR-01 | Collect preferences and profile fields through the intake workflow. | `app/view/intake_view.py`, `app/model/entities.py`, `app/controller/pathai_controller.py` | `tests/test_controller.py`, `tests/test_validation_security.py` | Implemented; no student usability study recorded. |
| FR-02 | Collect 18 ratings across six trait dimensions. | `app/view/intake_questions.py`, `app/view/intake_view.py` | `tests/test_validation_security.py`, `tests/test_recommender.py` | Implemented; the six modeled traits each have three prompts. |
| FR-03 | Offer skill follow-up and use relevant ratings when available. | `app/view/intake_view.py`, `app/view/intake_questions.py`, `app/model/matching_engine.py` | `tests/test_recommender.py`, `tests/test_model.py` | Implemented; adaptive prompt usability not user-tested. |
| FR-04 | Rank programs and show fit, rationale, HEI/campus offerings, and preference badges. | `app/model/matching_engine.py`, `app/model/dataset_repository.py`, `app/view/results_view.py` | `tests/test_recommender.py`, `tests/test_model.py` | Implemented against bundled data; data accuracy and scoring validity require expert review. |
| FR-05 | Persist intake and recommendations locally; expire inactive current intake after 30 days. | `app/model/storage_repository.py`, `app/controller/pathai_controller.py` | `tests/test_sqlite_repo.py`, `tests/test_storage_repository.py`, `tests/test_controller.py` | Implemented; retention disclosure and platform paths need release acceptance checks. |
| FR-06 | Save and manage assessment plans, status transitions, deletes, and undo. | `app/model/storage_repository.py`, `app/controller/pathai_controller.py`, `app/view/saved_plans_view.py` | `tests/test_storage_repository.py`, `tests/test_workflow_undo.py`, `tests/test_controller.py` | Implemented; no external workflow evaluation recorded. |
| FR-07 | Let users clear local data and provide privacy information. | `app/controller/pathai_controller.py`, `app/view/welcome_view.py`, `app/view/about_view.py` | `tests/test_controller.py`, `tests/test_validation_security.py` | Implemented; privacy notice must be reviewed against final distribution behavior. |
| NFR-01 | Operate without a runtime network or external inference service. | `main.py`, `app/model/`, bundled `app/data/*.json` | Source inspection; local web startup; automated unit tests | Design is local; source inspection is not a network-isolation certification. |
| NFR-02 | Use maintainable separation between UI, controller, matching, data, and persistence. | `main.py`, `app/controller/`, `app/model/`, `app/view/` | Ruff and automated tests | Implemented; architectural quality is not an independent review. |
| NFR-03 | Preserve usable layout on mobile-width and desktop-width screens. | `main.py` responsive shell and `app/view/` | `docs/screenshots/mobile.png`, `docs/screenshots/desktop.png` | Rendered at 390 px and 1280 px; broader device/accessibility tests remain. |
| NFR-04 | Enforce baseline automated quality checks on each push and pull request. | `.github/workflows/ci.yml`, `pyproject.toml` | Local Ruff and pytest/coverage run | Workflow configured; GitHub-hosted CI run evidence is pending. |
| NFR-05 | Provide a standalone Windows distribution that works on a clean machine. | Packaging command documented in `README.md` | See [test-evidence.md](../testing/test-evidence.md) | Pending until packaging and clean-machine execution evidence are recorded. |

## Traceability gaps

- Confirm these requirements and their priority against the official CS 3110 instructions and CCCS 106 rubric.
- Add stakeholder-approved acceptance criteria and an instructor-approved requirements baseline.
- Record user acceptance and expert dataset/scoring validation only after it has actually taken place.
- Add a CI run link and clean-machine package verification details when those checks are performed.
