# Module test convention (hub-ci)

The AI4OS hub QA pipeline (`ai4os/ai4os-hub-qa`) runs each module's tests
directly on the agent, inside the self-contained
`ai4oshub/ai4os-hub-qa-ci:latest` image (built from `Dockerfile.ci` in that
repository, Python 3.14). It no longer uses JePL
(`jenkins-pipeline-library`) and does **not** read any
`.sqa/` directory or user-supplied `docker-compose` files.

## Requirements

1. **`tox.ini` at the repository root** with a `[testenv:hub-ci]` environment.
   The hub pipeline runs `tox -e hub-ci` in `ai4oshub/ai4os-hub-qa-ci:latest`.
   Do not pin `basepython` in `hub-ci` (the image's Python, 3.14, is used),
   so the env keeps working when the image is bumped.
2. The `hub-ci` environment must complete in a few minutes and must not
   require GPU, network access to external model stores, or multi-GB
   downloads. Heavy integration tests belong in a separate env (e.g.
   `py310`) that the hub does not run.
3. Optional report files, published automatically when present at the repo
   root after the env runs:
   - `flake8.log` → PEP8 report (recordIssues)
   - `htmlcov/index.html` → coverage report (publishHTML)
   - `bandit/index.html` → bandit report (publishHTML)

## Build status

| Module state | Build result |
|---|---|
| `tox.ini` with `[testenv:hub-ci]` present and passing | **SUCCESS** |
| `tox.ini` with `[testenv:hub-ci]` present but failing | **FAILURE** |
| No `tox.ini`, or no `[testenv:hub-ci]` | **UNSTABLE** (warning) |

Leftover `.sqa/` directories and JePL `Jenkinsfile`s are simply ignored by
the pipeline (it never reads them); modules should still remove them as part
of the migration (see [migrate-modules.md](migrate-modules.md)).

## Minimal `hub-ci` example

```ini
[tox]
minversion = 4
envlist = hub-ci

[testenv:hub-ci]
deps =
    flake8
    bandit
commands =
    flake8 --statistics --tee --output-file={toxinidir}/flake8.log --format=pylint src
    bandit -r src -x tests -s B404 -f html -o {toxinidir}/bandit/index.html
    pytest -q tests
```

Keep the env fast: static checks plus a small functional smoke test that does
not download large models. Mark heavy tests with a pytest marker (e.g.
`@pytest.mark.heavy`) and deselect them in `hub-ci` via
`addopts = "-m 'not heavy'"` in `[pytest]` or the env's `setenv`/`commands`.

## What is no longer supported

- `.sqa/` directories (JePL `config.yml`, `docker-compose.yml`) — ignored by
  the pipeline; their presence marks the build UNSTABLE until removed.
- Module `Jenkinsfile` importing `github.com/indigo-dc/jenkins-pipeline-library`
  (the old per-module test job) — remove it; the hub pipeline owns all testing.
