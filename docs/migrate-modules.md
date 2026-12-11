# Migrating a module off JePL

Checklist for each `ai4os-hub/*` module repository. One PR per module keeps
reviews small and the bisectable.

## 1. Add a `[testenv:hub-ci]` to `tox.ini`

See [module-tests.md](module-tests.md) for the convention. The env must:

- run in minutes on CPU only,
- not download multi-GB model archives (mark heavy tests, e.g.
  `@pytest.mark.heavy`, and deselect them),
- optionally produce `flake8.log`, `htmlcov/index.html`, `bandit/index.html`
  at the repo root for automatic report publishing.

If the module has no `tox.ini` yet, create one (a minimal `hub-ci` with
static checks + a fast smoke test is enough).

## 2. Delete the JePL leftovers

- Remove the `.sqa/` directory (`config.yml`, `docker-compose.yml`, ...).
- Remove the module's `Jenkinsfile` if it imports
  `github.com/indigo-dc/jenkins-pipeline-library` and calls
  `pipelineConfig()`/`buildStages()` (the old `AI4OS-Hub-TEST` job). The hub
  pipeline (`ai4os/ai4os-hub-qa`) now runs all tests itself.

## 3. Verify locally

```bash
tox -e hub-ci
```

Make sure it passes in the `ai4oshub/ai4os-hub-qa-ci:latest` image:

```bash
docker run --rm -v "$PWD":/work -w /work ai4oshub/ai4os-hub-qa-ci:latest \
    bash -c "git config --global --add safe.directory /work && tox -e hub-ci"
```

## 4. Push and check the hub build

After the PR is pushed, check the `AI4OS-Hub/<module>` build:

- **SUCCESS** → done.
- **UNSTABLE** with "no `[testenv:hub-ci]`" or "still contains `.sqa/`"
  → the scanner did not see your changes; double-check step 1/2.
- **FAILURE** in `Tests: hub-ci` → fix the failing env; the pipeline runs
  exactly `tox -e hub-ci`.

## 5. Clean up Jenkins (ops, once per module)

No per-module Jenkins job configuration remains once the module's
`Jenkinsfile` is deleted. The `AI4OS-Hub-TEST` multibranch organization can be
decommissioned after all modules pass a green build with the inline
`Tests: hub-ci` stage.
