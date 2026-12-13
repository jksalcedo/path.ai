# Path.AI Architecture Guide

## Context and runtime

Path.AI is a local Flet application. The Flet UI runs in-process and calls the controller directly; there is no HTTP API, application server, account service, cloud database, or runtime AI service. `main.py` configures the app shell, navigation, theme, logging, and controller lifecycle.

## Component view

```mermaid
flowchart LR
    U[Student] --> V[Flet views]
    V --> C[PathAIController]
    C --> D[DatasetRepository]
    D --> J[(Bundled JSON reference data)]
    C --> M[MatchingEngine]
    M --> R[RuleBasedEngine or JsonDecisionTreeEngine]
    M --> D
    C --> S[SQLiteStorageRepository]
    S --> DB[(Local SQLite database)]
```

### Responsibilities

| Component | Responsibility |
|---|---|
| `main.py` and `app/view/` | Build responsive navigation and screens; present intake, recommendations, saved plans, summaries, and app information. |
| `app/controller/pathai_controller.py` | Application boundary between views, reference data, matching, and persistence; validates and coordinates user actions. |
| `app/model/dataset_repository.py` | Load bundled JSON and expose HEIs, degrees, clusters, skills, locations, and offerings as model entities. |
| `app/model/matching_engine.py` | Abstract matching strategy, weighted scoring and ranking, preference adjustments, and rationale generation. |
| `app/model/storage_repository.py` | SQLite schema, transactions, CRUD, workflow state, expiry, summaries, and undo history. |
| `app/model/entities.py` | Typed domain objects for preferences, profiles, traits, skills, HEIs, degrees, and recommendations. |
| `app/data/*.json` | Read-only bundled reference data and exported decision-tree rules. |

## Request and persistence flow

```mermaid
sequenceDiagram
    actor Student
    participant View as Flet view
    participant Controller as PathAIController
    participant Store as SQLiteStorageRepository
    participant Data as DatasetRepository
    participant Engine as MatchingEngine
    Student->>View: Enter preferences and ratings
    View->>Controller: Set a value
    Controller->>Store: Persist current intake
    Student->>View: Request recommendations
    View->>Controller: submit()
    Controller->>Engine: traits, preferences, skills
    Engine->>Data: read clusters, degrees, offerings, HEIs
    Engine-->>Controller: ranked recommendations
    Controller->>Store: Save current answers and results
    Controller-->>View: recommendation payloads
    View-->>Student: Results with fit, rationale, and offerings
```

## Matching strategy

Stage A ranks academic clusters either with the bundled JSON decision tree or, if that file cannot be loaded, the weighted-rule fallback. Stage B filters degrees to the selected clusters, computes skill fit when relevant skill ratings exist (otherwise trait fit), and combines it with cluster fit. Preference bonuses are soft ranking adjustments; they do not hard-filter offerings. The displayed match percentage is based on the unadjusted base fit, while ranking uses the preference-adjusted score.

Student profile fields (including strand, grade band, and gender) are deliberately not passed to the matching engine. The model rules and weights are prototype data and have not been independently validated.

## State and data boundaries

- The current intake, saved assessments, recommendation payloads, and undo state are stored in SQLite at the platform application-data location; `FLET_APP_STORAGE_DATA` overrides that path when configured.
- The current intake is purged after 30 days without activity. Saved assessment plans are not subject to that current-intake expiry; Clear My Data removes local records.
- The JSON reference datasets are loaded at startup and are not modified by the app.
- The data model is local-first. The application has no user account or network service in its regular workflow.

## Quality attributes and constraints

- **Privacy:** scoring receives traits, preferences, and optional skills, not profile identifiers.
- **Portability:** Flet targets desktop and mobile layouts; CI currently validates Python 3.12 on Ubuntu and local evidence includes Windows.
- **Testability:** matching and repository logic are separated from the UI; automated tests cover application/model/storage behavior.
- **Release limitation:** Windows one-file packaging and clean-machine execution are separate release checks and must not be inferred from source tests.

The CS 3110 materials are organized by document type under [`docs/`](docs/README.md), with generated run outputs in [`docs/evidence/`](docs/evidence/README.md).
