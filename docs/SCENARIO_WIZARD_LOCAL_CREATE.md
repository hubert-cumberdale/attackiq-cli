# Scenario Wizard Local Create Design

Reference for local `attackiq scenario-wizard` inspection, runtime preparation, creation, and
packaging. The [scenario development course](playbooks/scenario-development/index.md) provides
worked examples; the [upload playbook](playbooks/scenario-upload.md) covers the separate tenant step.
Use installed CLI help to confirm availability in your version.

## Current Reality

The inspected 0.0.3 Wizard zip is a thin wrapper containing `Makefile`, run_script.py, `README.md`,
`version.txt`, and `pip.conf`. Its original create path delegates to the Docker image. The CLI's
local create/package path instead uses a validated runtime bundle extracted or reproduced from
that image. The wrapper zip alone is insufficient.

Create and package run local Python from the supplied bundle without Docker or implicit online
dependency installation. Runtime validation checks metadata and layout; it does not establish
trust in that code. Obtain bundles or image tars through an approved distribution process.

## Prerequisites

- CLI installed in a private authoring workspace; Python 3.12 available for the Wizard runtime.
  The CLI itself continues to support Python 3.10+.
- An approved bundle or exported image tar, with matching offline wheels and requirements.
- A generation config with `scenario_name`, `scenario_description`, and `phase_description`.
- Output and cache directories outside Git. Replace `/path/to/...` examples before use.

No tenant credentials are needed for these local steps. Create/package execute trusted runtime
code and write local files when applied; upload and agent execution require separate review.

## Implemented Workflow

Inspect, prepare, and validate the runtime. Preparation defaults to a dry run; review the plan
before adding `--apply`. Choose exactly one preparation source:

```bash
attackiq scenario-wizard runtime inspect --zip /path/to/scenario-wizard-0.0.3.zip
attackiq scenario-wizard runtime prepare --from-bundle /path/to/runtime-bundle --wizard-version 0.0.3
attackiq scenario-wizard runtime prepare --from-bundle /path/to/runtime-bundle --wizard-version 0.0.3 --apply
# Alternative source: a trusted filesystem export or Docker-save tar.
attackiq scenario-wizard runtime prepare --from-image-tar /path/to/scenario-wizard-image.tar --wizard-version 0.0.3
attackiq scenario-wizard runtime validate --bundle ~/.cache/attackiq-cli/scenario-wizard/0.0.3 --wizard-version 0.0.3
```

Preview creation and packaging before applying each local step:

```bash
attackiq scenario-wizard create --dry-run --config scenario_configuration.json --output /path/to/private/generated-scenarios/ --runtime-bundle ~/.cache/attackiq-cli/scenario-wizard/0.0.3
attackiq scenario-wizard create --apply --config scenario_configuration.json --output /path/to/private/generated-scenarios/ --runtime-bundle ~/.cache/attackiq-cli/scenario-wizard/0.0.3
attackiq scenario-wizard package --dry-run --scenario /path/to/private/generated-scenarios/example
attackiq scenario-wizard package --apply --scenario /path/to/private/generated-scenarios/example
```

Use the actual generated scenario directory from the create result in place of `example`.
These commands do not require a running container once the bundle exists. Inspect the resulting
archive and processed descriptor before any upload. Packaging success does not establish agent
compatibility, phase outcomes, cleanup, or detection coverage.

## Implemented Architecture

The versioned local bundle has this layout:

```text
~/.cache/attackiq-cli/scenario-wizard/
  0.0.3/
    manifest.json
    wheelhouse/
    runtime/
      scenario_wizard/
        impl/make_scenario.py
        templates/
      scenario_wizard.sh   # optional legacy helper; not used by create apply
    python/
      bin/
        fullrelease
        package
      requirements.lock
      site-packages/
```

Treat the bundle as private generated cache. Create uses a Python 3.12 venv under the output
root (`.aiq-scenario-wizard-venv`). It reuses extracted runtime site-packages when available;
otherwise it installs from the wheelhouse with `--no-index --find-links`. It then imports the
runtime's `make_scenario` module. Image-backed creates also stage `.pipdownload` and a private
`.aiq-runtime-site-packages` marker for packaging. Subprocess output is bounded and redacted.

## Command Responsibilities

### `runtime inspect`

Reports wrapper/image versions, whether the zip is wrapper-only, and compatible bundle presence.
It suppresses sensitive package-configuration contents and checksums, including `pip.conf`.

### `runtime prepare`

Accepts `--from-bundle` or `--from-image-tar` and writes only with `--apply`. There is no
`--from-image` command. The manifest records versions, source type, checksums, Python requirement,
wheelhouse summary, and creation time without credentials or package configuration.

Bundle copying refuses invalid bundles, sensitive configuration, symlinks, overlapping paths, and
existing destinations unless `--force` is explicit. Image-tar preparation supports filesystem
exports and Docker-save layers, selects runtime/templates/wheels/requirements, excludes sensitive
configuration, and validates the staged result. Use `--runtime-root`, `--wheelhouse-path`,
`--requirements-path`, and `--python-version` only when the trusted archive needs explicit paths.

### `runtime validate`

Checks manifest shape, wrapper version compatibility, Python 3.12 target, create module/templates,
wheelhouse and requirements presence, declared wheelhouse checksums, and secret-like keys or
sensitive package configuration. The legacy shell entrypoint is optional. It emits JSON and exits
nonzero for an unusable bundle.

### `create`

Validates the bundle and generation config, rejects secret-like config keys, derives the output
path, and plans the local steps. Apply creates the local venv, passes config through a
restrictive temporary file, imports the runtime directly, and fails if expected output is absent.
The temporary config file is removed after execution; the venv and local home remain under the
output root. Missing bundles fail closed with preparation guidance. Image-backed execution patches the
runtime's `/usr/src/folder` output path in memory rather than invoking the image shell entrypoint.

### `package`

Validates requirements, wheelhouse, descriptor, setup config, and entrypoint. Apply creates or
reuses the scenario's `venv`, installs with `--no-index`, links extracted runtime site-packages and
console scripts when present, generates `descriptor-processed.json`, stages dependencies into
`bin/`, compresses locally, and emits zip paths, sizes, and checksums. Existing package zips require
explicit `--force` or a fresh scenario directory.

The CLI follows the generated Makefile's local packaging path without invoking that Makefile or
the network-capable `p` stage of `package pdc`. Missing offline dependencies must be supplied from
an approved source before retrying.

## Failure Modes

| Failure | Behavior or next check |
| --- | --- |
| Python 3.12 missing | Install/select the required interpreter before apply. |
| Runtime bundle absent | Fail closed; use `runtime prepare`. |
| Bundle version mismatch | Fail when the manifest differs from `--wizard-version`; obtain a matching approved bundle. |
| Missing wheel | Supply the approved matching wheel; keep offline installation. |
| Sensitive package config | Inspection suppresses it; image extraction excludes it; bundle validation rejects it. |
| Secret-like manifest/config keys | Validation rejects them; remove credentials from the inputs. |
| Generated scenario already exists | Require `--force` or a new output path. |
| Existing package zip | Review the revision and use `--force` or a fresh directory. |

For worked troubleshooting decisions, see the [course reference](playbooks/scenario-development/advanced.md#troubleshooting).

## Security Notes

- Never copy registry credentials or captured sessions into inputs, docs, or evidence.
- Never commit credentialed `pip.conf`, runtime caches, generated packages, or local venvs.
- Keep outputs private and outside the repository; redact credentialed URLs before sharing logs.
- Validate each scenario shape in an authorized lab; local tests and packaging cannot replace it.

## Historical Implementation Notes

The sections below retain the design rationale and implementation sequence. Their completed
checks describe the inspected runtime and reviewed scenario shapes at the time, not universal
support for every Wizard image, authoring platform, or agent.

### Why Not Copy The Container Venv Directly?

Container venvs can retain `/usr/src/folder` paths, interpreter symlinks, console-script paths, and
incompatible platform tags. Creating a local venv from a versioned wheelhouse and manifest avoids
relying on those paths and makes provenance review possible.

### Maturity Requirements

Implementation evidence included fixture tests for inspection/redaction, bundle validation,
dry-run/apply preparation, offline command planning, and create/package execution. A trusted image
tar and wheelhouse also exercised real create/package paths and reviewed custom template shapes.
Repeat validation for each new runtime, scenario shape, and target platform. Keep all generated
packages, runtime caches, and authorized lab evidence outside Git; use synthetic screenshot data.

### Implementation Order

1. Added zip inspection and bundle detection.
2. Added the runtime manifest and validation.
3. Added create dry-run plans.
4. Added apply-gated preparation from a prebuilt bundle.
5. Exercised create apply with synthetic fixtures.
6. Added package planning and fixture-backed execution.
7. Added preparation from trusted filesystem and Docker-save tars.
8. Exercised create/package with an image-derived runtime and real wheelhouse.
9. Repeated package validation for reviewed custom templates and connected the upload workflow.
10. Replaced create-time shell-wrapper execution with direct runtime Python imports.
