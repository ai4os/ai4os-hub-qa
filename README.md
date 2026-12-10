# AI4OS Hub QA pipeline

This Jenkins pipeline is intended to do a sanity check on the modules of the
AI4OS Hub before building container images and pushing them to the
corresponding registry.

## Tests

Module tests run directly in this pipeline (stage `Tests: hub-ci`), inside the
fixed `ai4oshub/ci-images:python3.12` image, by executing `tox -e hub-ci` in
the module checkout. JePL (`jenkins-pipeline-library`) and per-module
`.sqa/` directories are no longer used. Modules follow the convention
described in [docs/module-tests.md](docs/module-tests.md) and are migrated
with the checklist in [docs/migrate-modules.md](docs/migrate-modules.md).

Build status produced by the test stage:

- **SUCCESS** — the module has a `tox.ini` with `[testenv:hub-ci]` and it passes.
- **FAILURE** — the `hub-ci` env failed.
- **UNSTABLE** — no `tox.ini` / no `[testenv:hub-ci]`.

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
