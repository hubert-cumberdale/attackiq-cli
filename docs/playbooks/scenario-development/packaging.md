# Packaging and handoff

Turn the tested source into a package using the existing local Wizard workflow. Complete
[trusted runtime preparation](orientation.md#prepare-a-trusted-runtime-when-you-reach-packaging)
first. No command in this chapter uploads or executes a tenant scenario.

## Create a fresh scenario

From the repository root, choose a private workspace outside Git. Keep the same shell for
these commands. `mktemp` below creates a new directory; record its location for later inspection.

```bash
export COURSE_WORK=$(mktemp -d /tmp/aiq-scenario-course.XXXXXX)
export COURSE_EXAMPLE=canary
export COURSE_SLUG=course_local_canary
.venv/bin/attackiq scenario-wizard create --dry-run \
  --config "examples/scenario-development/configs/$COURSE_EXAMPLE.wizard.json" \
  --output "$COURSE_WORK/generated" --runtime-bundle "$COURSE_RUNTIME" \
  --wizard-version 0.0.3 --plan-output "$COURSE_WORK/create-plan.json"
```

Read `create-plan.json`: expect `ready: true`, an output path under your workspace, and the
local Python/venv/runtime actions. A preview does not prove dependencies can be installed or
that scenario code is correct. Once reviewed, apply the same local creation plan:

```bash
.venv/bin/attackiq scenario-wizard create --apply \
  --config "examples/scenario-development/configs/$COURSE_EXAMPLE.wizard.json" \
  --output "$COURSE_WORK/generated" --runtime-bundle "$COURSE_RUNTIME" \
  --wizard-version 0.0.3 --plan-output "$COURSE_WORK/create-result.json"
export COURSE_SCENARIO="$COURSE_WORK/generated/$COURSE_SLUG"
.venv/bin/python examples/scenario-development/stage.py "$COURSE_SCENARIO" "$COURSE_EXAMPLE"
```

Inspect the fresh generated tree before staging if you want to compare it with the template.
Staging replaces the initial interpreter/command model and shell phase with the course adapter,
copies the standalone package, updates descriptor schema/UI fields, preserves the generated
scenario and first phase IDs, and derives stable IDs for additional phases. It refuses a
repository-local destination, symlinked content, and an already staged tree. The staging tool is
under `examples/scenario-development/`; it is a teaching utility, not a new AttackIQ CLI command.
Do not run generated Makefile test/setup targets as a shortcut: the template can use Docker or
network-capable helpers. Inspect the [local runtime reference](../../SCENARIO_WIZARD_LOCAL_CREATE.md).

To repeat the lesson, create a **new workspace** and use one row below. The default model for the
HTTP example requires a fixture on the eventual agent's own loopback address. An authoring-host
fixture is insufficient when the agent runs elsewhere.

| Example variable | Slug variable | Action |
| --- | --- | --- |
| `canary` | `course_local_canary` | Temporary marker, immediate cleanup |
| `http` | `course_bounded_http` | One bounded loopback request |
| `multi` | `course_multi_phase` | Four critical phases with explicit dependency gating |

## Framework adapters

The adapter shapes follow the inspected 0.0.3 template and the repository's existing custom
scenario adapters: `AbstractScenario`, `AbstractPhase`, `.execute()`, and
`ScenarioExecutorClass().Run()`. The reusable Python modules do not import framework code.
The descriptor supplies field types and defaults; the reusable functions enforce the stronger
semantic rules too. Additional model fields are validated when they become relevant to a step.

The single-phase scenario and phase sources are complete below. `course_identity` is generated
by staging from the original IDs; `course_phases` is the staged phase module name.

<details markdown="1">
<summary>Complete canary/HTTP scenario adapter</summary>

```python
from course_identity import SCENARIO_ID
from course_phases import CoursePhase
from fsf_core.scenarios.abstract_scenario import AbstractScenario
from fsf_core.scenarios.scenario_executor import ScenarioExecutorClass


class CourseScenario(AbstractScenario):
    TrackerId = SCENARIO_ID
    Subject = "Scenario development course"
    Description = "A harmless synthetic course example."

    def __init__(self, model):
        super().__init__()
        self.model = model

    def run(self):
        CoursePhase(self.model).execute()


def run(*_args):
    ScenarioExecutorClass().Run()


if __name__ == "__main__":
    run()
```

</details>

<details markdown="1">
<summary>Complete canary/HTTP phase adapter</summary>

```python
"""Thin adapter for the canary and HTTP examples. Requires trusted fsf_core."""

from course_identity import PHASE_IDS
from fsf_core.exceptions.invalid_parameter_error import InvalidParameterError
from fsf_core.phase.abstract_phase import AbstractPhase
from scenario_course.bounded_http import check_http, validate_http
from scenario_course.canary import run_canary, validate_label


class CoursePhase(AbstractPhase):
    TrackerId = PHASE_IDS[0]
    Subject = "Synthetic course action"
    Description = "Validate inputs and report bounded synthetic evidence."

    def __init__(self, model):
        super().__init__(True)
        self.model = model

    def setup(self):
        try:
            if self.model["example"] == "canary":
                validate_label(self.model.get("label"))
            else:
                validate_http(self.model.get("url"), self.model.get("timeout_seconds"))
        except ValueError as exc:
            raise InvalidParameterError("Invalid course parameters; review the model") from exc
        return True

    def run(self):
        try:
            if self.model["example"] == "canary":
                result = run_canary(self.model["label"])
                self.phase_reporter.info(f"matched={result.matched} bytes={result.bytes_written}")
                return result.matched
            result = check_http(self.model["url"], self.model["timeout_seconds"])
            self.phase_reporter.info(
                f"outcome={result.outcome} status={result.status} bytes={result.bytes_read}"
            )
            return result.outcome == "ok"
        except OSError:
            self.phase_reporter.error("Local canary action or cleanup failed")
            return False
```

</details>

The configurable example uses four actual framework phases. Cleanup runs as a critical action
so its boolean affects the result. A `finally` in the shared runner requests cleanup even when
an earlier phase raises. All-executed success prevents a successful preliminary step from
masking a failed evidence check. The entrypoint's `run` delegates to the framework executor;
it is different from the scenario instance's `run`, whose return value does not set the verdict.

<details markdown="1">
<summary>Complete multi-phase scenario adapter</summary>

```python
from course_identity import SCENARIO_ID
from course_phases import ActionPhase, CleanupPhase, EvidencePhase, PreflightPhase
from fsf_core.scenarios.abstract_scenario import AbstractScenario
from fsf_core.scenarios.outcome import SuccessCriteria
from fsf_core.scenarios.scenario_executor import ScenarioExecutorClass
from scenario_course.multiphase import run_multiphase


class CourseScenario(AbstractScenario):
    TrackerId = SCENARIO_ID
    Subject = "Scenario development multi-phase course"
    Description = "Require preflight, action, exact evidence, and verified cleanup."
    success_criteria = SuccessCriteria.ALL_EXECUTED_CRITICAL_PHASES

    def __init__(self, model):
        super().__init__()
        self.model = model

    def run(self):
        phases = {
            "preflight": PreflightPhase,
            "action": ActionPhase,
            "evidence": EvidencePhase,
            "cleanup": CleanupPhase,
        }

        def runner(name, operation):
            return phases[name](operation).execute()

        result = run_multiphase(
            self.model.get("label"), self.model.get("expected_bytes"), runner=runner
        )
        self.scenario_reporter.info(
            f"preflight={result.preflight} action={result.action} "
            f"evidence={result.evidence} cleanup={result.cleanup}"
        )


def run(*_args):
    ScenarioExecutorClass().Run()


if __name__ == "__main__":
    run()
```

</details>

<details markdown="1">
<summary>Complete multi-phase phase adapters</summary>

```python
"""Map the shared runner to four framework phases with distinct identities."""

from course_identity import PHASE_IDS
from fsf_core.phase.abstract_phase import AbstractPhase
from scenario_course.multiphase import run_step


class PreflightPhase(AbstractPhase):
    TrackerId = PHASE_IDS[0]
    Subject = "Preflight"
    Description = "Validate synthetic inputs before creating a workspace."

    def __init__(self, operation):
        super().__init__(True)
        self.operation = operation

    def run(self):
        successful = run_step(self.Subject, self.operation)
        self.phase_reporter.info(f"step={self.Subject} successful={successful}")
        return successful


class ActionPhase(PreflightPhase):
    TrackerId = PHASE_IDS[1]
    Subject = "Action"
    Description = "Write one synthetic marker in a new owned workspace."


class EvidencePhase(PreflightPhase):
    TrackerId = PHASE_IDS[2]
    Subject = "Evidence"
    Description = "Compare exact bytes and the configured expected length."


class CleanupPhase(PreflightPhase):
    TrackerId = PHASE_IDS[3]
    Subject = "Cleanup"
    Description = "Remove only the workspace owned by this execution and confirm absence."
```

</details>

## Preview and apply packaging

Review `main`, the staged phase module, model, descriptor, `version.txt`, requirements, and
`.pipdownload` before packaging. No course dependency is added to the generated requirements.
The code uses the standard library and the Wizard's existing framework. The CLI installs
requirements with `--no-index`; a missing dependency must be staged through a trusted offline
wheelhouse, never silently fetched during packaging.

```bash
.venv/bin/attackiq scenario-wizard package --dry-run \
  --scenario "$COURSE_SCENARIO" --output "$COURSE_WORK/package-plan.json"
.venv/bin/attackiq scenario-wizard package --apply \
  --scenario "$COURSE_SCENARIO" --output "$COURSE_WORK/package-result.json"
```

Expect a ready plan, followed by a result containing the package path, byte size, and SHA-256.
Output paths and generated package names are runtime-dependent; use the returned path rather
than guessing it. An existing target zip requires deliberate review or a fresh tree. Avoid
`--force` as a routine retry.

Inspect the archive without extracting or executing it:

```bash
export COURSE_ZIP=/path/from/package-result.json
.venv/bin/python -m zipfile -l "$COURSE_ZIP"
.venv/bin/python -m zipfile -t "$COURSE_ZIP"
```

Check the processed descriptor has the expected scenario ID and phase identities, correct
entryscript, and exact model defaults. Ensure the reviewed Python source is present, the old
shell scaffold is absent, no runtime cache marker or package-index configuration leaked, and no
credentials or private evidence are included. A valid zip is only an archive-integrity check.
Update `version.txt` for a reviewed revision, preserve identities when revising the same scenario,
and retain a private source diff, runtime version, package digest, and test record. Starting an
unrelated scenario should use fresh identities instead.

## Handoff and authorized lab validation

Follow the existing [upload playbook](../scenario-upload.md) for the returned package path.
Upload preview/apply is a separate operator decision; do not upload merely because local
packaging passed. In an approved disposable lab, hand off:

- Objective, prerequisites, model values, platform assumptions, and narrow success interpretation.
- Reviewed source revision, runtime identity, package version/digest, and standalone test results.
- Execution scope and approval, expected phase reports, and independent telemetry to collect.
- Cleanup inspection instructions and what to do if the agent is interrupted.

Run only through the organization's approved agent/assessment procedure. For the HTTP example,
start the synthetic fixture **on that agent**; never widen the allowlist to reach a convenient
remote server. Compare observed phases with the [result table](multi-phase.md#reason-about-results),
correlate timestamps with independent telemetry, confirm owned artifacts are gone, and record
mismatches. Keep tenant IDs, screenshots, responses, and package output outside Git.

## Validation record and limits

During course implementation, all three examples were created and packaged locally using an
available validated image-derived Wizard 0.0.3 runtime and Python 3.12. Their source and processed
descriptors were inspected. Standalone tests cover logic with local fixtures. No upload,
authorized agent execution, or tenant telemetry validation was performed. Repeating packaging
on another operating system or runtime is still required before that environment's handoff.

## Exercise

Prepare a multi-phase package whose valid `expected_bytes` value is 17. Predict its phase
results, then describe the evidence required before making any claim about lab detection.

<details markdown="1">
<summary>Solution</summary>

Create and stage a new `multi` tree, change only its execution model to 17, review the diff,
then preview/package locally. Predict preflight/action/cleanup `ok` and evidence `failed`.
This is an intentional negative case, so label its version and handoff clearly. The package
check alone cannot establish those runtime results; obtain an approved lab run, phase reports,
independent sensor records for the run window, and cleanup inspection. An action result and a
detection result are different evidence.

</details>

**Next:** [Advanced reference and troubleshooting](advanced.md). [Return to course](index.md).
