# Path.AI: An Offline College Program and HEI Recommender for Camarines Sur

**CS 3110 Software Engineering 1 — manuscript draft**  
**Team:** Git-Ling  
**Authors:** Kurt Rainier B. Aquino, Chris Jericho Francisco, Jaressen Kyle Salcedo  
**Document status:** Evidence-based draft for team and instructor review; the official course manuscript template was not present in the repository or the inspected Downloads location.

> **Evidence notice:** This draft describes the implementation currently present in the repository. It does not claim stakeholder interviews, expert validation, user-acceptance testing, deployment, or release publication. The team must provide or confirm those items before submission.

## Abstract

Path.AI is an offline-first application prototype intended to help senior high school students in Camarines Sur explore college degree programs and local higher education institutions (HEIs). The application gathers student preferences, six self-rated trait dimensions, and adaptive skill ratings, then ranks programs using bundled cluster rules, weighted fit, and soft preference adjustments. A Flet interface communicates with an in-process controller, a read-only JSON reference-data repository, a matching engine, and a local SQLite repository. Automated tests, linting, and continuous integration provide repeatable software checks. The current evidence establishes implementation behavior and test results, not the predictive validity of the scoring model or its suitability as professional career guidance.

**Keywords:** offline-first, recommender, Flet, Python, SQLite, software engineering, college guidance

## 1. Introduction

Choosing a post-secondary program can be difficult when students have limited access to structured guidance or localized information. Path.AI organizes program and HEI information for Camarines Sur and gives users an explainable starting point based on self-reported interests, strengths, and preferences.

The application is a prototype decision-support tool. Its recommendations must be interpreted as exploration prompts; they do not represent admissions decisions, professional assessment, or measured student outcomes.

## 2. Problem and objectives

### 2.1 Problem statement

Students may have difficulty comparing programs that share academic demands and identifying local institutions that offer programs of interest. A single trait or subject preference may not sufficiently distinguish among these options.

### 2.2 Objectives

1. Collect multi-dimensional trait and preference information through a guided interface.
2. Rank candidate degree programs and show local HEI/campus offerings with an explanation.
3. Keep intake and saved plans on the user's device with explicit clear-data and expiry behavior.
4. Support repeatable development through automated tests, linting, and CI.

### 2.3 Scope and limitations

The current app includes a three-stage intake, local recommendation, saved-plan workflow, SQLite persistence, summary view, and bundled local datasets. It does not provide accounts, cloud synchronization, verified admissions information, generative-AI inference, or outcome prediction. Data and rubric weights require review by local HEIs, counselors, and subject-matter experts.

## 3. Stakeholders and use context

| Stakeholder | Interest / responsibility |
|---|---|
| Prospective students | Explore programs using their own ratings and preferences. |
| Families and guidance counselors | Discuss options and contextualize results; not represented as validated participants in this draft. |
| Camarines Sur HEIs | Confirm program, campus, tuition, and scholarship data before the data is treated as authoritative. |
| Student development team | Maintain code, dataset provenance, privacy behavior, and course evidence. |
| Course instructor/evaluator | Assess implementation and evidence against the official assignment rubric. |

No interview transcripts, signed data confirmations, or UAT records were found among the repository artifacts inspected for this draft.

## 4. Requirements summary

Requirements are identified in the [traceability matrix](../requirements/traceability-matrix.md). The principal functional requirements are guided intake, multi-trait and skill-based scoring, ranked results, local persistence, saved-plan workflow management, undo, and clearing local data. Key quality requirements are offline operation, privacy by construction, maintainable separation of concerns, and responsive presentation.

## 5. Architecture and design

The application is an in-process layered system. Flet views call `PathAIController`; the controller coordinates `DatasetRepository`, `MatchingEngine`, and `SQLiteStorageRepository`. JSON collections are bundled as read-only reference data. The persistence repository uses SQLite transactions and stores assessment answers, details, recommendation payloads, and undo state.

The engine first selects academic clusters using a JSON decision-tree representation, falling back to a weighted-rule implementation if decision-tree rules are unavailable or invalid. It then ranks degrees in selected clusters using trait or skill fit and soft preference adjustments. Profile fields such as strand, grade band, and gender are not passed into the scoring call.

See the [architecture guide](../../ARCHITECTURE.md), [architecture decisions](../architecture/architecture-decisions.md), and [UML suite](../design/uml.md).

## 6. Implementation

The application is implemented in Python 3.12+ with Flet 0.86.5. SQLite is accessed through the standard library. The runtime recommendation path evaluates bundled JSON rules and does not require a remote API. Development checks use pytest, pytest-cov/coverage, and Ruff. Exact direct dependency pins are recorded in `pyproject.toml` and `requirements*.txt`.

The saved-plan workflow supports Draft, Completed, Reviewed, and Archived states with forward transitions, soft deletion, and undo. The current intake is purged after 30 days of inactivity; saved plans remain until the user clears local data.

## 7. Verification and evidence

On the current Windows development environment (Python 3.12.7), the automated suite reported 58 passing tests and 83.24% application branch coverage. Ruff reported no violations. The local Flet web app responded with HTTP 200 and rendered at 1280 px and 390 px widths; screenshots are in `docs/screenshots/`.

These are engineering checks, not user-acceptance results. The [test-evidence report](../testing/test-evidence.md) lists environment details, observed outputs, and the remaining packaging/release checks. No independent clean-machine execution or signed expert/UAT validation is claimed unless later recorded there.

## 8. Privacy, safety, and ethical considerations

The app does not require a student identity or account. Answers and saved plans remain in local storage and can be cleared; the current intake is subject to inactivity expiry. Recommendation scoring does not consume strand, grade band, or gender. Nevertheless, self-report bias, incomplete program data, unvalidated weights, and differences in access to education could make results misleading. The app must explain uncertainty and must not be used to deny educational opportunities or make high-stakes decisions.

Before any real-world pilot, the team should obtain appropriate institutional and participant permissions, review the data source and retention policy, test accessibility, and validate both data and scoring with qualified advisers and students.

## 9. Conclusion and future work

The repository demonstrates a local recommender prototype with a separated application boundary, persistence, workflow operations, and automated verification. The evidence supports software behavior claims only. Highest-priority follow-up work is to confirm dataset provenance and accuracy with local HEIs, conduct documented usability and expert validation, complete the official course-template mapping, verify the standalone Windows build on a clean machine, and review licensing/release details with the team.

## References and artifacts

- Project source and bundled datasets: repository `app/`.
- Automated tests: repository `tests/`.
- Architecture and design diagrams: [ARCHITECTURE.md](../../ARCHITECTURE.md), [architecture decisions](../architecture/architecture-decisions.md), [UML suite](../design/uml.md).
- Test and release evidence: [test-evidence.md](../testing/test-evidence.md).
- Course instructions: supplied by the team outside this repository; they must be cited in the final submission using the course's required format.
