# Path.AI

**Offline-first college program and higher education institution recommender for Camarines Sur**

## Demo video

> **Demo video:** _TODO — add the unlisted YouTube link to the 10–15 minute demo and code walkthrough here

## Project at a glance

| | |
|---|---|
| Team | Git-Ling |
| Courses | CCCS 106 — Application Development and Emerging Technologies; CS 3110 — Software Engineering 1 |
| Members | Kurt Rainier B. Aquino, Chris Jericho Francisco, Jaressen Kyle Salcedo |
| Latest published pre-release | [`v1.0.0-beta.2`](https://github.com/jksalcedo/path.ai/releases/tag/v1.0.0-beta.2) (7 December 2026) |
| Repository / package version (unreleased) | `1.0.1` |
| License | GNU GPL version 3.0 only (`GPL-3.0-only`) |

Path.AI helps senior high school students explore degree programs and higher education institutions (HEIs) that may suit their interests, self-reported strengths, and preferences. It combines a three-stage intake, a local recommendation engine, and a saved-plan workflow. The app is a decision-support prototype, not a validated career assessment and not a substitute for guidance from students, families, counselors, or HEIs.

## Screenshots

| Desktop-width view | Phone-width view |
|---|---|
| ![Path.AI welcome screen at desktop width](docs/screenshots/desktop.png) | ![Path.AI welcome screen at phone width](docs/screenshots/mobile.png) |

The screenshots show the welcome screen at desktop and phone widths. They contain no submitted student profile or saved-plan contents.

## Features

- **Integration option: State Option.** Application state is managed by the in-process `PathAIController` and persisted locally in SQLite. There is no runtime API, account service, cloud database, or remote AI call.
- **Three-stage intake:** preferences, 18 Likert items across six traits, and an adaptive skills follow-up.
- **Explainable recommendations:** ranks degree programs across selected academic clusters with fit percentage, rationale, preference badges, and local HEI/campus offerings.
- **Saved-plan workflow:** save and review assessment plans, manage shortlist entries, advance Draft → Completed → Reviewed → Archived, and undo supported delete/status actions.
- **Local-first privacy:** recommendation and persistence work offline; no name, contact detail, or login is required.
- **Responsive interface:** desktop and phone layouts, summary dashboard, and light/dark themes.

## Download and install

The latest published artifacts are the **pre-release** [`v1.0.0-beta.2`](https://github.com/jksalcedo/path.ai/releases/tag/v1.0.0-beta.2). The repository/package version is `1.0.1`, but it is not a published release; the only published builds are `v1.0.0-beta.1` and `v1.0.0-beta.2`. No stable release has been published.

| Asset | Platform | Size | SHA-256 |
|---|---|---:|---|
| [`Path.AI-Windows-v1.0.0-beta.2.zip`](https://github.com/jksalcedo/path.ai/releases/download/v1.0.0-beta.2/Path.AI-Windows-v1.0.0-beta.2.zip) | Windows 10/11, 64-bit | 83,721,932 bytes | `86a079e63db832d467d9eb33a820ec08020b9379a39e12e484067d4dab2deb76` |
| [`path_ai.apk`](https://github.com/jksalcedo/path.ai/releases/download/v1.0.0-beta.2/path_ai.apk) | Android | 136,608,857 bytes | `6d246fc844260717eadaf299baf30c49b327ae869437f5e20e8fbf73f508fba6` |

### System requirements

- **Windows package:** Windows 10 or Windows 11, 64-bit. Python is not required on the target machine.
- **Android package:** an Android device or emulator supported by the Flet 0.86.5 build. Physical-device testing is still pending.
- **From source:** Python 3.12 or later, on Windows, macOS, or Linux. An internet connection is needed only for the initial dependency installation.
- **Disk/network:** the Windows ZIP expands to roughly 212 MB; the app itself runs offline after installation.

### Install on Windows

1. Download `Path.AI-Windows-v1.0.0-beta.2.zip` from the release page.
2. Verify the SHA-256 checksum before extracting:

   ```powershell
   Get-FileHash .\Path.AI-Windows-v1.0.0-beta.2.zip -Algorithm SHA256
   ```

   Expected hash:

   ```text
   86a079e63db832d467d9eb33a820ec08020b9379a39e12e484067d4dab2deb76
   ```

3. Extract the ZIP to a folder of your choice.
4. Run `path_ai.exe` from the extracted folder.
5. Because this is an unsigned beta build, Windows SmartScreen may ask for confirmation. Verify the checksum before choosing to run it.

### Install on Android

1. Download `path_ai.apk` from the release page.
2. Optionally verify the checksum on a computer:

   ```bash
   sha256sum path_ai.apk
   # Expected: 6d246fc844260717eadaf299baf30c49b327ae869437f5e20e8fbf73f508fba6
   ```

3. Allow installation from your browser or file manager when Android asks.
4. Install and open **Path.AI**.

### Verify a checksum on macOS or Linux

```bash
shasum -a 256 Path.AI-Windows-v1.0.0-beta.2.zip   # macOS
sha256sum Path.AI-Windows-v1.0.0-beta.2.zip       # Linux
```

Compare the output with the hash in the table. Hash comparisons are case-insensitive.

## Set up the environment

The app itself needs no API keys or secrets. `.env.example` records the optional local-storage override; copy it to `.env` for local reference. The app reads the process environment, so export any value you actually want to use.

### Windows (PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation, run this once in the current shell and activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### macOS and Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
cp .env.example .env
```

`requirements-dev.txt` includes the runtime dependencies plus Ruff, pytest, pytest-asyncio, pytest-cov, and coverage. For a runtime-only install, use `requirements.txt` instead.

To use the optional storage override outside `flet run`, export it before launching the app. For example:

```bash
export FLET_APP_STORAGE_DATA="$HOME/pathai-data"   # macOS/Linux
```

```powershell
$env:FLET_APP_STORAGE_DATA = "$HOME\pathai-data"   # Windows PowerShell
```

## Run from source

With the virtual environment active and the repository as the working directory:

```bash
flet run main.py
```

To run the same app in a browser during development:

```bash
flet run --web main.py
```

The desktop window starts at a phone-sized default and can be resized to test the responsive layout. Under `flet run`, Flet sets `FLET_APP_STORAGE_DATA` to `.flet/storage/data` inside the repository, so development data is written to `.flet/storage/data/pathai.sqlite3`. Packaged builds use Flet's platform application-data location; see [Data and privacy](#data-and-privacy).

## Run the tests

```bash
python -m ruff check .
python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-report=html --cov-fail-under=80
```

- The terminal shows the branch-coverage summary and missing lines.
- The HTML coverage report is written to `htmlcov/index.html`.
- The coverage configuration lives in `pyproject.toml`; the project floor is 80% for the `app` package.

The same Ruff and pytest checks run in GitHub Actions on every push and pull request (`.github/workflows/ci.yml`), using Python 3.12.

## Build the package

The release workflow builds the published Windows and Android artifacts. The exact Windows command from `.github/workflows/release.yml` is:

```powershell
flet build windows `
  --module-name main `
  --project path_ai `
  --product "Path.AI" `
  --company "Git-Ling" `
  --bundle-id com.gitling.pathai `
  --build-version "$env:RELEASE_BUILD_VERSION" `
  --build-number "$env:GITHUB_RUN_NUMBER" `
  --python-version 3.13 `
  --yes
```

- **Target platform:** Windows x64 (built on the `windows-latest` GitHub Actions runner).
- **Output:** a packaged application folder under `build/windows`; the release workflow zips its contents into `Path.AI-Windows-v<version>.zip`.
- **Local reproduction:** set `RELEASE_BUILD_VERSION` and `GITHUB_RUN_NUMBER` (for example, `1.0.1` and `1`) before running the command. This creates a local build only; it does not publish a release or create a tag.

The corresponding Android command is:

```bash
flet build apk \
  --module-name main \
  --project path_ai \
  --product "Path.AI" \
  --company "Git-Ling" \
  --bundle-id com.gitling.pathai \
  --build-version "$RELEASE_BUILD_VERSION" \
  --build-number "$GITHUB_RUN_NUMBER" \
  --python-version 3.13 \
  --yes
```

- **Target platform:** Android, built on an Ubuntu GitHub Actions runner.
- **Output:** `build/apk/*.apk` (published as `path_ai.apk`).
- **Dependencies:** Flet packages `[project] dependencies` from `pyproject.toml`, not `requirements.txt`. Keep that list mobile-safe (plain `flet==...`, no `flet[all]`): the `all` extra pulls `flet-cli`, whose `watchdog` dependency has no Android wheels. Desktop/CLI extras stay in `requirements.txt` for host tooling.

For a local one-file Windows executable, the alternative PyInstaller-based command is:

```powershell
python -m pip install -r requirements-pack.txt
flet pack main.py --name PathAI --product-name "Path.AI" `
  --product-version 1.0.1 --company-name "Git-Ling" `
  --add-data "app/data:app/data" --distpath dist --yes
```

Verify any packaged build on a machine without Python before distributing it. Packaging and clean-machine status are tracked in [the CS 3110 evidence report](docs/testing/test-evidence.md).

## Architecture

Path.AI uses an in-process MVVM-style separation adapted from the course's Section 5.1 architecture. Flet controls are the **View**; `PathAIController` is the **ViewModel/application boundary**; entities, repositories, and the matching engine are the **Model**.

```mermaid
flowchart LR
    subgraph View["View — app/view/ and main.py"]
        V[Welcome · Intake · Results<br/>Saved plans · Summary · About]
    end

    subgraph ViewModel["ViewModel — app/controller/"]
        C[PathAIController<br/>commands, queries, current intake]
    end

    subgraph Model["Model — app/model/ and app/data/"]
        E[Domain entities]
        D[DatasetRepository]
        M[MatchingEngine<br/>JSON decision tree + fallback]
        S[SQLiteStorageRepository]
        J[(Bundled JSON<br/>reference data)]
        DB[(Local SQLite<br/>user data)]
    end

    V -->|user actions| C
    C -->|state, results, feedback| V
    C --> E
    C --> D
    C --> M
    C --> S
    M --> D
    D --> J
    S --> DB
```

The controller is an in-process boundary, not an HTTP service. Views do not read JSON or SQLite directly.

| Folder / file | Responsibility |
|---|---|
| `main.py` | Composition root and Flet app shell: page setup, responsive navigation, screen routing, logging, and controller lifecycle. |
| `app/view/` | View layer. Flet screens and controls for welcome, intake, results, saved plans, summary, and about; theme and UI helpers. |
| `app/controller/` | ViewModel/application boundary. `PathAIController` validates user actions, exposes query methods, and coordinates the dataset, matching engine, and storage. |
| `app/model/` | Model layer. Typed entities, read-only dataset access, matching strategies, SQLite schema/transactions, workflow states, and undo state. |
| `app/data/` | Read-only bundled JSON: colleges, degrees, HEIs, programs, offerings, skills, and exported decision-tree rules. |
| `app/utils/` | Framework-agnostic input validation and error-formatting helpers. |
| `tests/` | pytest suite for the controller, model, matching, SQLite repository, workflow/undo, and validation. |
| `tools/` | Static layer-boundary and requirements traceability-reference checks. |
| `training/` | Offline scripts/data used to generate and evaluate the exported decision-tree rules; not part of the runtime app. |
| `docs/` | Purpose-based architecture, design, evidence, project, requirements, screenshots, and testing subfolders; plus dependency-license review. |
| `.github/workflows/` | CI quality checks and the tag-driven Windows/Android release workflow. |
| `requirements*.txt`, `pyproject.toml` | Pinned runtime, development, and packaging dependencies; Ruff, coverage, and Flet metadata. |

For more detail, see [the architecture guide](ARCHITECTURE.md), [the architecture decisions](docs/architecture/architecture-decisions.md), and [the UML suite](docs/design/uml.md).

## Data and privacy

- **Database:** local SQLite only. If Flet supplies `FLET_APP_STORAGE_DATA` (it does under `flet run`, pointing to `<repo>/.flet/storage/data`), the file is `$FLET_APP_STORAGE_DATA/pathai.sqlite3`. Without that variable, the fallback is:
  - Windows: `%APPDATA%\Path.AI\pathai.sqlite3`
  - macOS: `~/Library/Application Support/Path.AI/pathai.sqlite3`
  - Linux: `${XDG_DATA_HOME:-$HOME/.local/share}/path.ai/pathai.sqlite3`
- **Log file:** `pathai.log` in the same application-data directory.
- **No Supabase or hosted database:** there is no Supabase project, cloud region, or row-level-security (RLS) policy to summarize because the app does not use a hosted backend.
- **Data kept:** preferences, 18 trait ratings, optional skill ratings, saved-plan aliases/notes, recommendation payloads, workflow status, timestamps, and the local undo stack.
- **Not collected:** name, contact details, account credentials, device identifiers, or remote analytics. Profile fields such as strand, grade band, and gender are not passed to the scoring engine.
- **Retention and clearing:** the current unsaved intake is automatically purged after 30 days of inactivity. Saved plans remain until the user deletes them or uses **Clear My Data**. There is no cloud backup, so clearing local data is permanent.
- **Synthetic-data statement:** only synthetic or bundled reference data is used for development, tests, screenshots, and demonstrations. No real student records are included in the repository or release artifacts.

The bundled program, HEI, campus, tuition, and scholarship data are reference data, not verified authoritative records. Recommendations must not be used for admissions, scholarship, or employment decisions.

## Definition of Done and workflow

### Definition of Done

A change is done when all of the following are true:

- [ ] The linked issue/acceptance criteria are satisfied, and user-visible behavior is described in the pull request.
- [ ] `python -m ruff check .` passes with no violations.
- [ ] `python -m pytest --cov=app --cov-branch --cov-fail-under=80` passes; coverage remains at or above the 80% floor.
- [ ] New behavior has automated tests, and bug fixes include a regression test.
- [ ] UI changes were checked at phone width (~390 px) and desktop width (~1280 px), with screenshots attached to the pull request.
- [ ] No real student data, secrets, credentials, or generated local databases are committed.
- [ ] Documentation and `CHANGELOG.md` are updated when behavior, setup, packaging, or privacy changes.
- [ ] At least one teammate other than the author has reviewed and approved the change.
- [ ] CI is green and all review conversations are resolved.
- [ ] Packaging/release checks are recorded when the change affects a release artifact.

### Branch naming conventions

Use a short, lowercase, kebab-case description after the type prefix:

| Prefix | Use |
|---|---|
| `feature/<slug>` | New user-facing or architectural capability (`feature/saved-plan-filters`). |
| `fix/<slug>` | Bug or regression fix (`fix/sqlite-restore`). |
| `ci/<slug>` | CI, release, or automation work (`ci/windows-build`). |
| `refactor/<slug>` | Internal restructuring without behavior change. |
| `docs/<slug>` | Documentation and evidence updates. |
| `chore/<slug>` | Dependencies, metadata, and maintenance. |

Include an issue number when one exists, for example `fix/12-sqlite-restore`. Some historical branches (such as `Issue#12`, `feat--Enhance-results-view`, and `Fix/Rubric-and-requirements`) predate this convention; new branches should follow the table above.

### Pull request review rules

- Do not push directly to `main`; open a pull request from a topic branch.
- Link the relevant issue and state the change, test evidence, and any known limitations.
- Request at least one approving review from a team member other than the author.
- Keep CI green (Ruff, pytest, coverage) before merging. Do not merge with failing or skipped required checks.
- Attach before/after screenshots or a short recording for UI changes.
- Resolve all review conversations and keep the pull request focused on one change.
- Merge only after approval, then delete the topic branch.
- Create release tags only after the release checklist and team review are complete; tags trigger the release workflow.

## Team

| Member | Role | End-to-end features owned |
|---|---|---|
| **Kurt Rainier B. Aquino** | UI/UX and requirements engineering | Welcome and responsive app shell; three-stage intake; results presentation; saved-plans and summary views; light/dark themes; end-to-end intake → recommendation → results flow. |
| **Jaressen Kyle Salcedo** | Data modeling and persistence | HEI/program/campus/skills reference data; relational data migration; SQLite storage, workflow states, undo, 30-day expiry, and clear-data behavior; validation and training/rule export. |
| **Chris Jericho Francisco** | Quality and release engineering | Automated tests and coverage gates; Ruff and GitHub Actions CI; tag-driven release workflow; Windows/Android packaging; matching-engine and controller support. |

These role descriptions are repository metadata. The team should confirm names, roles, and contribution evidence before academic submission.

## Credits, license, and AI use disclosure

### Third-party libraries and assets

| Component | License |
|---|---|
| Python | PSF-2.0 |
| Flet 0.86.5 | Apache-2.0 |
| HTTPX 0.28.1 | BSD-3-Clause |
| FastAPI 0.115.12 | MIT |
| Starlette 0.46.2 | BSD-3-Clause |
| SQLite (Python standard library) | Public domain |
| pytest 9.2.0 | MIT |
| pytest-asyncio 1.5.0 | Apache-2.0 |
| pytest-cov 7.1.0 | MIT |
| coverage.py 7.18.0 | Apache-2.0 |
| Ruff 0.17.6 | MIT |
| PyInstaller 6.22.3 | GPL-2.0-or-later with the PyInstaller exception |
| setuptools 80.9.0 (build backend) | MIT |
| Material Icons via Flet/Flutter | Apache-2.0 |

Flet and Flutter bundle additional transitive packages and platform notices; the complete resolved dependency graph should be included in a distribution's notices/SBOM. See [the dependency license review](docs/dependency-licenses.md) for versions, caveats, and the current review scope. No external API is used at runtime, and no third-party source snippets are intentionally vendored; if any are added, record them here with their license.

### Project license

This project is licensed under **GNU GPL version 3.0 only** (`GPL-3.0-only`), as declared in `pyproject.toml`. The full text is in [LICENSE](LICENSE). The repository does not currently identify a project-specific copyright holder; the team must confirm ownership and attribution before publishing.

### AI use disclosure

| Tool | Purpose | Verification |
|---|---|---|
| Generative AI coding assistant (OpenCode) | Repository analysis, documentation drafting, code cleanup, and checking test/packaging commands during this development session. | AI-assisted changes were reviewed by team members; verification used Ruff, pytest, GitHub Actions CI, and manual app runs. No AI tool receives student data at runtime, and the app contains no generative-AI inference. |

The app's recommendations come from bundled deterministic rules and weights, not from an LLM. The team should review and adapt this disclosure to the exact tools and format required by Section 11 before submission.

## Known limitations

- The demo video link is not yet recorded in this repository; the required unlisted YouTube URL still needs to be added.
- Recommendation weights, trait prompts, and cluster rules are prototype heuristics. They have not been calibrated or validated by counselors, HEIs, or subject-matter experts.
- Bundled program, HEI, campus, tuition, and scholarship data may be incomplete or stale; provenance and accuracy require local expert review.
- There is no account, cloud sync, or backup. Data is local to one device and is lost if the device is lost or local data is cleared.
- Windows clean-machine execution and Android physical-device testing are still pending. The published artifacts are unsigned beta builds.
- Accessibility, assistive-technology, usability, and user-acceptance testing are not yet documented.
- Self-report bias and incomplete student information can make recommendations misleading; results are exploration prompts, not predictions or high-stakes advice.
- Reference-data updates require a new app build; there is no live data feed.
- The screenshots show only the welcome screen, not a completed intake or saved-plan workflow.
- Repository/package metadata is `1.0.1`, while the only published builds remain the pre-releases `v1.0.0-beta.1` and `v1.0.0-beta.2`; no stable release has been published.

## Project documentation

- [Documentation index](docs/README.md)
- [CS 3110 manuscript draft](docs/project/manuscript.md)
- [Requirements traceability matrix](docs/requirements/traceability-matrix.md)
- [UML suite](docs/design/uml.md)
- [Test and evidence report](docs/testing/test-evidence.md)
- [Generated evidence outputs](docs/evidence/README.md)
- [Architecture decisions](docs/architecture/architecture-decisions.md)
- [Dependency license review](docs/dependency-licenses.md)
- [Architecture guide](ARCHITECTURE.md)
- [Changelog](CHANGELOG.md)
- [License](LICENSE)
