# CI/CD Pipeline — tinystats

A personal CI/CD setup for a small Python package (`tinystats`), with the same
pipeline defined **twice, identically**: once as a local runner you can execute
anywhere, and once as GitHub Actions. Green locally means green in CI.

## The pipeline

```
compile ──► test ──► package ──► (CI only) build sdist/wheel ──► (tags) release
```

| Stage | Local (`ci.py`) | GitHub Actions |
| --- | --- | --- |
| Compile | `py_compile` every `.py` under the root | via `ci.py` in the test job |
| Lint | — (ruff in CI) | `ruff check .` in its own job |
| Test | `unittest discover` in a subprocess | matrix: Python 3.10 / 3.11 / 3.12 |
| Package | versioned zip + `.sha256` checksum in `dist/` | `python -m build` (sdist + wheel) |
| Report | `ci_report.json` with per-step status/timing | uploaded as a build artifact |
| Release | — | on `v*` tags: verify tag == package version, build, `gh release` |

## Run it

```sh
cd 13-cicd-pipeline
python ci.py                  # compile, test, package
python ci.py --skip-package   # faster feedback loop
cat ci_report.json            # structured evidence of the run
```

Exit code is `0` only when every step passes. A step that *crashes* is
reported as a failed step with the exception in the detail field — the
pipeline never dies silently halfway.

## Workflows

- **`.github/workflows/ci.yml`** — on every push/PR to `main`: a lint job
  (ruff), a test matrix across three Python versions running the *same*
  `ci.py`, then a build job producing sdist+wheel artifacts.
- **`.github/workflows/release.yml`** — on `v*` tags: refuses to release when
  the tag disagrees with `tinystats.__version__`, reruns the full pipeline,
  builds, and publishes a GitHub release with generated notes.

To cut a release: bump `__version__` and `pyproject.toml`, commit, tag
`v1.3.0`, push the tag.

## Tests

The pipeline tests itself (`tests/test_ci.py`): it builds throwaway projects
in temp directories and drives the real `ci.run_pipeline` — healthy projects
pass all three steps and produce a checksummed zip containing the package;
a failing unit test flips the pipeline to exit 1 with the test step marked
failed; a syntax error fails the compile step with the filename in the
detail; `--skip-package` produces no `dist/`. Plus the unit tests for
`tinystats` itself (mean/median/variance/percentile edge cases).

```
$ python ci.py
[passed] compile   5 file(s) compiled (0.076s)
[passed] test      OK (8.671s)
[passed] package   tinystats-1.2.0.zip sha256=c5f7931d35c7… (0.059s)
pipeline PASSED — report: ci_report.json
```

## Design notes

**One definition of done.** The most common CI failure mode is "works on my
machine" — different commands, different Python, different flags. Here CI's
test job literally executes `python ci.py`, the same entry point a developer
runs locally, so the matrix only varies the interpreter, never the procedure.

**The report is the artifact.** `ci_report.json` records per-step status,
detail and timing. Uploaded from every matrix leg, it turns "CI was red
sometime Tuesday" into an inspectable diff between runs.

**Failures are data.** Steps return `(ok, detail)` instead of raising through
the runner, so a broken compile, a red test and a packaging error all land in
the same report shape — and the exit code is computed from the report, making
the contract machine-checkable in tests.

## Screenshot

CLI tool — run `python ci.py` and read the three green lines (or the red one
when you break something on purpose).
