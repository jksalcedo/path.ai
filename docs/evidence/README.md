# Generated evidence

These text files capture checks against the annotated `v1.0.1` source tag (`db01300e044d4a84891d0e11cb56b0783463f6c8`). The Python test and coverage commands were run from a temporary extraction of that tag. The layer and traceability scripts are new repository tools and were run against the same extracted application source; the traceability script used the reorganized matrix in this working tree.

| File | What it records |
|---|---|
| [`pytest.txt`](pytest.txt) | Full pytest run from the tagged source. |
| [`coverage.txt`](coverage.txt) | Branch-coverage report from that pytest run. |
| [`check_layers.txt`](check_layers.txt) | Static import-boundary check against the tagged application source. |
| [`trace_check.txt`](trace_check.txt) | Traceability matrix structure and referenced-path check against the tagged source tree. |

Reproduce the test and coverage files from a clean extraction of the tag:

```powershell
$tagSource = Join-Path $env:TEMP "path-ai-v1.0.1"
New-Item -ItemType Directory -Force -Path $tagSource | Out-Null
$archive = Join-Path $env:TEMP "path-ai-v1.0.1.zip"
git archive --format=zip --output=$archive v1.0.1
Expand-Archive -LiteralPath $archive -DestinationPath $tagSource -Force
$env:COVERAGE_FILE = Join-Path $tagSource ".coverage"
Push-Location $tagSource
python -m coverage run --branch -m pytest -q
python -m coverage report -m
Pop-Location
```

The commands above reproduce the test and coverage results. To refresh the static-check outputs, run the scripts from the current checkout with `--root $tagSource`; pass the current `docs/requirements/traceability-matrix.md` as `--matrix` to `trace_check.py`. The check scripts validate import direction and documentary trace references; they do not prove recommendation validity, accessibility, or user acceptance.
