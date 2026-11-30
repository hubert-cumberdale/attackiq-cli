# Orientation and setup

Your first goal is to run a standalone test and explain which parts still need the Wizard.
Use an editor that shows Python indentation, a terminal, Git, and a disposable authoring workspace.
The shell examples use a POSIX shell from the repository root. Windows authors can use WSL for
these commands; validate the eventual agent platform separately.

## Understand the moving parts

| Part | Responsibility |
| --- | --- |
| Wizard configuration | Generation metadata: scenario name, description, initial phase description |
| Descriptor | Entrypoint, supported platforms, model schema and UI fields |
| Model | Values supplied to one execution; distinct from generation metadata |
| Scenario | Receives the model and orchestrates phases |
| Phase | Performs setup, action, reporting, and cleanup through the framework |
| Reusable logic | Python functions that can be tested without framework globals |
| Package | Versioned source and staged dependencies for the platform |

The generated tree contains an entrypoint, a phase module, descriptor, model, requirements,
wheelhouse, version file, and build metadata. Inspect it before customization. The inspected
0.0.3 template starts with interpreter/command examples; the course staging tool replaces that
shell-command scaffold with reviewed Python actions.

<details markdown="1">
<summary>Python primer: modules, functions, classes, and virtual environments</summary>

A module is a Python file; `from scenario_course.canary import run_canary` imports a function.
A function receives arguments and returns a value. A class groups behavior and state; the
framework calls methods on scenario and phase instances. `self` is that instance.
Four spaces form an indentation level. A virtual environment keeps installed tools separate
from system Python. It does not isolate filesystem or network access.

</details>

## Set up and run the first check

The live documentation branch contains the course and build inputs. To obtain the full CLI
source and the new examples together, start in a **fresh checkout**:

```bash
git clone https://github.com/hubert-cumberdale/attackiq-cli.git attackiq-course
cd attackiq-course
git fetch origin docs-site
git restore --source=origin/docs-site -- examples/scenario-development
```

Existing contributors who already have `examples/scenario-development/` can skip this step.
The public release branch is updated separately from the hosted docs.

Follow the [contributor setup](https://github.com/hubert-cumberdale/attackiq-cli/blob/main/CONTRIBUTING.md)
in the repository checkout.
For a fresh development environment, use the project's existing constraints and extras:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -c constraints.txt -e '.[dev,docs]'
.venv/bin/attackiq --help
.venv/bin/python -m pytest -q examples/scenario-development/tests/test_canary.py
```

The canary tests should pass without credentials, network access, or the Wizard. Use the
repository interpreter explicitly in commands. To explore the teaching modules interactively:

```bash
export PYTHONPATH="$PWD/examples/scenario-development"
.venv/bin/python -c 'from scenario_course.canary import run_canary; print(run_canary("lesson"))'
```

Expected: `CanaryResult(matched=True, bytes_written=18)`, with the temporary directory removed.
If imports fail, verify the repository working directory and `PYTHONPATH` before proceeding.

## Prepare a trusted runtime when you reach packaging

You can finish the standalone lessons before obtaining runtime artifacts. Obtain an approved
prebuilt bundle or image tar through your organization's trusted distribution process. Validation
checks layout and metadata; it does not establish the source's trustworthiness. Create/package
execute code from the supplied bundle. Never substitute an arbitrary downloaded archive.

```bash
export COURSE_RUNTIME_SOURCE=/path/to/trusted/runtime-bundle
export COURSE_CACHE=/path/to/private/course-cache
.venv/bin/attackiq scenario-wizard runtime prepare \
  --from-bundle "$COURSE_RUNTIME_SOURCE" --cache-dir "$COURSE_CACHE" --wizard-version 0.0.3
.venv/bin/attackiq scenario-wizard runtime prepare \
  --from-bundle "$COURSE_RUNTIME_SOURCE" --cache-dir "$COURSE_CACHE" --wizard-version 0.0.3 --apply
export COURSE_RUNTIME="$COURSE_CACHE/0.0.3"
.venv/bin/attackiq scenario-wizard runtime validate \
  --bundle "$COURSE_RUNTIME" --wizard-version 0.0.3
python3.12 --version
```

Replace `/path/to/...` with locations **outside the repository**. Preview first, then apply the
local copy after review. Expect `valid: true` and no errors. An existing cache destination is
refused; use a fresh destination. The [runtime reference](../../SCENARIO_WIZARD_LOCAL_CREATE.md)
covers image-tar preparation, validation rules, and offline dependencies.

**Checkpoint:** explain why passing canary tests on Python 3.10 does not validate a Wizard package.

**Next:** [Design a measurable scenario](design.md). [Return to course](index.md).
