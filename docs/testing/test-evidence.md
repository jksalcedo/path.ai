# Test and Release Evidence

**Earlier evidence snapshot:** Local Windows development environment; Python 3.12.7. The historical package and UI checks below are not GitHub Actions results or public-release verification.

The reproducible test and static-check outputs generated from annotated tag `v1.0.1` are stored in [`../evidence/`](../evidence/README.md). Those files identify the source commit and distinguish checks run against the tagged source from checks of this documentation branch.

On 2026-12-13, the `v1.0.1` source archive was tested on Windows with Python 3.12.7. That run passed all 58 tests and reported 83% total branch coverage (rounded by Coverage.py). See the captured outputs below for exact commands and results.

## Automated verification

See [`pytest.txt`](../evidence/pytest.txt), [`coverage.txt`](../evidence/coverage.txt), [`check_layers.txt`](../evidence/check_layers.txt), and [`trace_check.txt`](../evidence/trace_check.txt) for captured tagged-source output.

| Check | Command / environment | Observed result |
|---|---|---|
| Ruff | `python -m ruff check .` using the isolated validation environment | Passed: “All checks passed!” |
| Automated tests | `python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-fail-under=80` | 58 passed; 83.24% total branch coverage; required floor 80%. |
| Flet local web start | Flet 0.86.5, pinned FastAPI 0.115.12 and Starlette 0.46.2; local loopback port 8555 | HTTP 200; welcome screen rendered in the browser. |
| Responsive rendering | Browser viewport 1280×720 and 390×844 | Welcome screen rendered at both widths; see the screenshots. |
| Standalone build | Flet 0.86.5, PyInstaller 6.22.3, Windows 11, Python 3.12.7 | `dist/PathAI.exe` built successfully (62,205,636 bytes); SHA-256 `5A14C72E96243FFE95CF2F896275E2AB3904049C3BB0A85D4FA363A1553C94B7`. All seven runtime JSON files were confirmed in the executable archive. |
| Python-free-path smoke test | Diagnostic executable with `PATH` limited to Windows system directories; `PYTHONHOME` and `PYTHONPATH` unset; temporary app-data directory | App process launched and initialized a SQLite database. This is a same-machine smoke test, not a clean-machine test. |
| Packaged native UI | `dist/PathAI.exe` opened through Windows UI | Flet window rendered. The default profile already contained local state; I did not edit or delete records. Startup may have refreshed the current intake activity timestamp. |
| Python wheel | `pip wheel --no-deps .`; installed with `pip install --no-deps --target <temporary-directory>` | Wheel built (91,883 bytes) and imported from an isolated target; bundled data loaded 26 HEIs, 88 degrees, 13 clusters, and 57 skills. |
| Clean-machine standalone execution | Not run on a separate clean Windows machine | Pending; do not claim clean-machine compatibility. |
| GitHub Actions | Workflow defined in `.github/workflows/ci.yml` | No successful hosted run URL recorded. |

The coverage totals are from the whole `app` package. `app/controller/pathai_controller.py` was at 70% in this run; overall coverage exceeded the configured 80% floor. Coverage is not a measure of correctness or requirement completeness.

## Screenshots

- [Desktop welcome screen, 1280 px](../screenshots/desktop.png)
- [Mobile-width welcome screen, 390 px](../screenshots/mobile.png)

The screenshots show the welcome page only. They are not evidence of completed intake, recommendation quality, persistence across app restarts, assistive-technology accessibility, or user acceptance.

## Package and release checklist

- [ ] Build the Windows standalone package with bundled `app/data/*.json`.
- [x] Build the one-file Windows executable and verify all bundled JSON assets.
- [ ] Run the executable on a separate clean Windows machine without Python installed.
- [ ] Verify first-run database/log creation, intake, recommendation, restart persistence, and Clear My Data on the packaged build.
- [ ] Record artifact name, build environment, SHA-256, and test date.
- [ ] Confirm the branch is reviewed/reconciled before creating any release tag.
- [ ] Obtain team approval for license attribution and dependency notices.
- [ ] Publish only after the user/team explicitly authorizes publication.

No GitHub Release or `v1.0.0` tag is created by this work.

## Human evidence still required

- Completed user acceptance tests with participant consent and recorded outcomes.
- Local HEI/program/campus/tuition/scholarship data validation with provenance.
- Expert review of trait prompts, scoring weights, fairness, and suitability for the target age group.
- Confirmed team member roles/contributions, effort estimates, risk/issue history, and self-review notes.
- Official course manuscript template and instructor/rubric sign-off.

Do not replace these missing items with invented claims. Record actual names, dates, methods, and results when the work is performed.
