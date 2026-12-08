# Path.AI

**Offline-first college program and higher education institution recommender for Camarines Sur**

| | |
|---|---|
| Team | Git-Ling |
| Courses | CCCS 106 — Application Development and Emerging Technologies; CS 3110 — Software Engineering 1 |
| Members | Kurt Rainier B. Aquino, Chris Jericho Francisco, Jaressen Kyle Salcedo |
| Current version | 1.0.0 (local project version; no public release published) |

Path.AI helps senior high school students explore degree programs and HEIs that may suit their interests, self-reported strengths, and preferences. It is a decision-support prototype, not a validated career assessment and not a substitute for guidance from students, families, counselors, or HEIs.

## Screenshots

| Desktop (1280 px) | Mobile-width (390 px) |
|---|---|
| ![Path.AI welcome screen at desktop width](docs/screenshots/desktop.png) | ![Path.AI welcome screen at mobile width](docs/screenshots/mobile.png) |

These are screenshots of the local welcome screen; they contain no submitted student profile.

## Features

- Three-stage intake: preferences, 18 Likert items across six traits, and an adaptive skills follow-up.
- Ranks degree programs across selected academic clusters, including fit percentage, rationale, preference badges, and local HEI/campus offerings.
- Lets users review and save assessment plans, manage shortlist entries, and use supported workflow statuses and undo.
- Provides a summary dashboard, responsive navigation, and light/dark themes.
- Runs recommendation and persistence locally. No account or network service is required for the app's normal workflow.

## Requirements

- Python 3.12 or later (the CI workflow currently tests Python 3.12).
- Windows, macOS, or Linux for running from source. Windows is the configured standalone target.
- An internet connection for the initial dependency installation only.

## Install and run from source

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
flet run main.py
```

For browser-based local development:

```powershell
flet run --web main.py
```

On macOS/Linux, create and activate `.venv` with the platform's standard `python3.12 -m venv .venv` and activation command.

## Development and tests

```powershell
python -m ruff check .
python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-fail-under=80
```

The same Ruff and pytest checks run in GitHub Actions on every push and pull request. CI uses Python 3.12 and enforces the configured 80% application coverage floor.

## Build a standalone Windows app

Install the project's pinned Flet dependencies, then run:

```powershell
python -m pip install -r requirements-pack.txt
flet pack main.py --name PathAI --product-name "Path.AI" `
  --product-version 1.0.0 --company-name "Git-Ling" `
  --add-data "app/data:app/data" --distpath dist --yes
```

Flet/PyInstaller produces a standalone executable in `dist`. Verify it on a Windows machine that does not have Python installed before distributing it. Packaging, checksum, and clean-machine verification status are tracked in [the CS 3110 evidence report](docs/cs3110/test-evidence.md).

## How recommendations work

1. Preferences and ratings are saved to the local SQLite store as the student progresses.
2. The matching engine selects up to three academic clusters using the bundled JSON decision-tree rules. If those rules cannot be loaded, the app uses the bundled weighted-rule fallback.
3. Degree programs in the selected clusters are ranked by a weighted combination of cluster fit and trait or skill fit. Tuition, location, and scholarship preferences add or subtract small ranking adjustments; profile fields such as strand, grade band, and gender are not passed to the scoring engine.
4. Results include a match percentage, rationale, badges, and the HEIs/campuses found in the bundled reference data.

The percentages and rules are prototype heuristics; they are not calibrated probabilities or evidence of educational outcomes. Dataset and rubric review by qualified local advisers is still required.

## Architecture

The Flet view layer calls `PathAIController`, which coordinates read-only JSON dataset access, the matching strategy, and SQLite persistence. The matching engine and repositories can be tested independently of the UI. See [the architecture guide](ARCHITECTURE.md), [the CS 3110 architecture decisions](docs/cs3110/architecture-decisions.md), and [the UML suite](docs/cs3110/uml.md).

## Data, privacy, and limitations

- Intake data, saved plans, recommendations, and undo state are stored in a SQLite database under the operating system's application-data location (or Flet's configured app-data directory).
- The current unsaved intake is automatically removed after 30 days of inactivity. Users can also clear local data in the app. Saved plans remain until cleared by the user.
- No name, contact detail, account, or remote AI API is required. Saved-plan aliases and notes are optional and remain local.
- Bundled JSON files provide the program, HEI, campus, skill, and scoring reference data. They are read-only at runtime.
- The project has no documented external stakeholder validation or user-acceptance results. Program data and scoring criteria require local expert review. Recommendations must not be used as admissions, scholarship, or employment decisions.

## State and workflow

Saved assessment plans support the states **Draft → Completed → Reviewed → Archived**. The repository enforces forward transitions; supported delete/status operations can be undone through the persisted undo history. These are app workflow states, not proof that a plan was reviewed by a real adviser.

## Project documentation

- [CS 3110 manuscript draft](docs/cs3110/manuscript.md)
- [Requirements traceability matrix](docs/cs3110/traceability-matrix.md)
- [UML suite](docs/cs3110/uml.md)
- [Test and evidence report](docs/cs3110/test-evidence.md)
- [Architecture decisions](docs/cs3110/architecture-decisions.md)
- [Dependency license review](docs/dependency-licenses.md)
- [Changelog](CHANGELOG.md)
- [License](LICENSE) — GNU GPL version 3.0 only, as declared in project metadata.

## Team

| Member | Repository-stated focus |
|---|---|
| Kurt Rainier B. Aquino | UI/UX, responsive Flet views, intake, and requirements engineering |
| Jaressen Kyle Salcedo | Data modeling, relational reference data, SQLite persistence, and validation |
| Chris Jericho Francisco | Matching engine, testing, CI, and release engineering |

These role descriptions are repository metadata and should be confirmed by the team before academic submission.

## Credits and AI-use disclosure

The project is authored by Team Git-Ling. It uses Python, Flet, SQLite, pytest, Ruff, and their transitive dependencies; see the dependency manifests and license metadata for versions and license identifiers. Generative AI assistance was used during repository analysis, documentation drafting, code cleanup, and test/packaging verification in this development session. The team should review, validate, and disclose tool use in the format required by the course.

## Release status

Version `1.0.0` is currently the local application version. No GitHub Release or public `v1.0.0` tag has been created. Do not treat this repository state as a published release until the team has reviewed the branch and its release evidence.
