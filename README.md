# AI4OS Hub QA pipeline

This repository provides the Jenkins pipelines for the sanity check of the
AI4OS Hub modules, in two files:

- **`Jenkinsfile.hub`** — the Hub QA pipeline (metadata validation, module
  tests, module image delivery, post-build integrations). Fetched by the
  module jobs and the QA branch jobs via the Remote File plugin, which is
  configured to use this filename.
- **`Jenkinsfile`** — the standalone CI-image job: builds and publishes the
  QA CI image (see below).

## Tests

Module tests run directly in the hub pipeline (stage `Tests: hub-ci`),
inside the self-contained `ai4oshub/ai4os-hub-qa-ci:latest` image (built
from `Dockerfile.ci` in this repository, Python 3.14), by executing `tox -e
hub-ci` in the module checkout. JePL (`jenkins-pipeline-library`) and
per-module `.sqa/` directories are no longer used. Modules follow the
convention described in [docs/module-tests.md](docs/module-tests.md) and
are migrated with the checklist in [docs/migrate-modules.md](docs/migrate-modules.md).

Build status produced by the test stage:

- **SUCCESS** — the module has a `tox.ini` with `[testenv:hub-ci]` and it passes.
- **FAILURE** — the `hub-ci` env failed.
- **UNSTABLE** — no `tox.ini` / no `[testenv:hub-ci]`.

## CI image

All hub QA stages run in `ai4oshub/ai4os-hub-qa-ci`, built from
[`Dockerfile.ci`](Dockerfile.ci) in this repository (Python 3.14, tox ≥ 4,
flake8/bandit/mypy/black, ai4-metadata, oscar-python, resqui) by the
standalone CI-image job (`Jenkinsfile`). Tags follow the master/staging
split:

- `:latest` — built by the job's `master` branch; **default for all module
  builds and QA stages**.
- `:staging` — built by the job's `staging` branch; consumed by the staging
  QA job, which sets the `CI_IMAGE` environment variable to
  `ai4oshub/ai4os-hub-qa-ci:staging` (see below). Module jobs keep consuming
  `:latest`, so a half-baked staging image never affects them.
- `:<tag>-sha-<short>` — per-commit traceability tag alongside each one.

### Choosing the CI image per job

`Jenkinsfile.hub` uses the `CI_IMAGE` value (full image reference,
including registry and tag) for all QA stages, defaulting to
`ai4oshub/ai4os-hub-qa-ci:latest`. To point a job at a different image
(e.g. the staging QA job), define `CI_IMAGE=ai4oshub/ai4os-hub-qa-ci:staging`
as a **Folder Properties** variable on that job's folder — the pipeline
reads it in the `Resolve CI image` stage via `withFolderProperties`
(Folder Properties variables are not injected as environment variables),
the same mechanism used for `AI4OS_REGISTRY` and friends.

The image is rebuilt only when `Dockerfile.ci` changed since the last
successful build, or on a manual build (force-republish). The old
`ai4os/ci-images` python images are deprecated.

## Jenkins configuration

In order to make it work, you need a working instance of Jenkins with the
following configuration:

- An organization called "AI4OS-Hub", configured:
    - To scan the repositories and branches of your choice from Github
    - With the [Folder Properties plugin](https://plugins.jenkins.io/folder-properties/) and following variables:
        - AI4OS_REGISTRY: Registry URL
        - AI4OS_REGISTRY_CREDENTIALS: Credentials ID in Jenkins
        - AI4OS_REGISTRY_REPOSITORY: Repository for the images
    - To build with the [Remote File](https://plugins.jenkins.io/remote-file/) plugin configured to pull this repo
- The [Warnings/Record Issues](https://plugins.jenkins.io/warnings-ng/) and
  [HTML Publisher](https://plugins.jenkins.io/publisher-module/) plugins, for
  the optional flake8/coverage/bandit reports.

The former "AI4OS-Hub-TEST" organization (per-module user-test jobs running
JePL) is decommissioned as part of this change.
