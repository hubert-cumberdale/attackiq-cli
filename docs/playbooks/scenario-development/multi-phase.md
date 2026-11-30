# Example 3: configurable multi-phase scenario

Separate preflight, action, evidence, and cleanup. A scenario succeeds locally only when all
four report `ok`. This example writes the same harmless marker as lesson 1, but intentionally
keeps its owned workspace until evidence collection finishes.

## Configuration

Generation metadata:

```json
{
  "scenario_name": "Course Multi Phase",
  "scenario_description": "Require validated inputs, a local action, exact evidence, and cleanup.",
  "phase_description": "Require validated inputs, a local action, exact evidence, and cleanup."
}
```

Execution model:

```json
{
  "example": "multi",
  "label": "lesson",
  "expected_bytes": 18
}
```

The label follows the first lesson's allowlist. `expected_bytes` must be an integer from 1 to 64;
booleans are rejected even though Python treats `bool` as an integer subtype. A valid length
of 17 passes preflight but fails evidence, illustrating the difference between a valid input
and a successful action hypothesis.

## Complete source

`examples/scenario-development/scenario_course/multiphase.py`:

```python
"""Explicit prerequisite gating, partial results, and cleanup after every action."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from scenario_course.canary import MARKER, validate_label

Operation = Callable[[], bool]
PhaseRunner = Callable[[str, Operation], bool]


def run_step(name: str, operation: Operation) -> bool:
    """Known local failures become False; unexpected exceptions still propagate."""
    del name
    try:
        return operation()
    except (OSError, ValueError):
        return False


@dataclass(frozen=True)
class MultiResult:
    preflight: str
    action: str
    evidence: str
    cleanup: str

    @property
    def successful(self) -> bool:
        return all(value == "ok" for value in vars(self).values())


def run_multiphase(
    label: str,
    expected_bytes: int,
    *,
    parent: Path | None = None,
    runner: PhaseRunner = run_step,
) -> MultiResult:
    workspace = None
    marker = None
    states = dict.fromkeys(("preflight", "action", "evidence", "cleanup"), "skipped")

    def preflight() -> bool:
        validate_label(label)
        if type(expected_bytes) is not int or not 1 <= expected_bytes <= 64:
            raise ValueError("expected_bytes must be an integer from 1 through 64")
        return True

    def action() -> bool:
        nonlocal workspace, marker
        workspace = TemporaryDirectory(prefix="aiq-course-", dir=parent)
        marker = Path(workspace.name) / f"{label}.txt"
        return marker.write_bytes(MARKER) == len(MARKER)

    def evidence() -> bool:
        return (
            marker is not None and marker.read_bytes() == MARKER and len(MARKER) == expected_bytes
        )

    def cleanup() -> bool:
        if workspace is not None:
            workspace.cleanup()
            return not Path(workspace.name).exists()
        return True

    def execute(name: str, operation: Operation) -> bool:
        successful = runner(name, operation)
        states[name] = "ok" if successful else "failed"
        return successful

    try:
        if execute("preflight", preflight) and execute("action", action):
            execute("evidence", evidence)
    finally:
        execute("cleanup", cleanup)
    return MultiResult(**states)
```

## Reason about results

| Situation | Preflight | Action | Evidence | Cleanup | Local success |
| --- | --- | --- | --- | --- | --- |
| Default model | ok | ok | ok | ok | True |
| Invalid label or length | failed | skipped | skipped | ok (nothing owned) | False |
| Write failure | ok | failed | skipped | attempted | False |
| Wrong expected length | ok | ok | failed | ok | False |
| Cleanup runner reports failure | ok | ok | ok | failed | False |
| Unexpected exception | completed steps retained internally | depends on failure | depends on failure | attempted in finally | Exception propagates |

A failed action never masquerades as a successful evidence check. `skipped` means dependent work
was not attempted; it is not success. Known local I/O and validation failures become `False`;
unexpected programming errors propagate after cleanup. Cleanup is attempted even if the action
failed after creating its workspace. An interrupted process can still leave artifacts; inspect
only directories owned by the run before attempting manual cleanup.

<details markdown="1">
<summary>Python explanation: callbacks, closures, nonlocal, and short-circuiting</summary>

A callback is a function passed to another function. `runner(name, operation)` lets tests or a
framework adapter execute the same operation through a different reporting layer. The nested
functions share the enclosing workspace. `nonlocal` permits the action to assign that shared
variable. `and` short-circuits: if preflight returns false, action is not called. `finally` runs
cleanup regardless of the earlier result. `successful` is a computed property, not stored state
that can disagree with the four result fields.

</details>

## Run and test

```bash
export PYTHONPATH="$PWD/examples/scenario-development"
.venv/bin/python -c 'from scenario_course.multiphase import run_multiphase; print(run_multiphase("lesson", 18))'
.venv/bin/python -c 'from scenario_course.multiphase import run_multiphase; print(run_multiphase("lesson", 17))'
.venv/bin/python -m pytest -q examples/scenario-development/tests/test_multiphase.py
```

Expect all four fields `ok` for 18. For 17, expect `evidence='failed'` and `cleanup='ok'`.
The focused tests also inject write failure, an unexpected exception, and a false cleanup result.

<details markdown="1">
<summary>Complete focused tests</summary>

```python
from pathlib import Path

import pytest
from scenario_course.canary import MARKER
from scenario_course.multiphase import run_multiphase, run_step


def test_all_steps_and_cleanup(tmp_path):
    result = run_multiphase("lesson", len(MARKER), parent=tmp_path)
    assert result.successful
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("label,size", [("../bad", 18), ("lesson", True), ("lesson", 0)])
def test_invalid_preflight_skips_dependent_work(tmp_path, label, size):
    result = run_multiphase(label, size, parent=tmp_path)
    assert vars(result) == {
        "preflight": "failed",
        "action": "skipped",
        "evidence": "skipped",
        "cleanup": "ok",
    }
    assert not result.successful
    assert list(tmp_path.iterdir()) == []


def test_partial_success_is_failure_and_still_cleans(tmp_path):
    result = run_multiphase("lesson", len(MARKER) - 1, parent=tmp_path)
    assert result.action == "ok"
    assert result.evidence == "failed"
    assert result.cleanup == "ok"
    assert not result.successful
    assert list(tmp_path.iterdir()) == []


def test_action_failure_still_cleans(tmp_path, monkeypatch):
    def fail(_path, _data):
        raise OSError("synthetic write failure")

    monkeypatch.setattr(Path, "write_bytes", fail)
    result = run_multiphase("lesson", len(MARKER), parent=tmp_path)
    assert result.action == "failed"
    assert result.evidence == "skipped"
    assert result.cleanup == "ok"
    assert list(tmp_path.iterdir()) == []


def test_unexpected_exception_propagates_after_cleanup(tmp_path):
    calls = []

    def runner(name, operation):
        calls.append(name)
        if name == "evidence":
            raise RuntimeError("synthetic unexpected failure")
        return run_step(name, operation)

    with pytest.raises(RuntimeError):
        run_multiphase("lesson", len(MARKER), parent=tmp_path, runner=runner)
    assert calls == ["preflight", "action", "evidence", "cleanup"]
    assert list(tmp_path.iterdir()) == []


def test_cleanup_failure_prevents_success(tmp_path):
    def runner(name, operation):
        successful = run_step(name, operation)
        return successful and name != "cleanup"

    result = run_multiphase("lesson", len(MARKER), parent=tmp_path, runner=runner)
    assert result.cleanup == "failed"
    assert not result.successful
    assert list(tmp_path.iterdir()) == []
```

</details>

## Framework meaning

The [multi-phase adapter](packaging.md#framework-adapters) maps each callback to a distinct
`AbstractPhase` subclass and calls `.execute()`. All four are critical and the scenario selects
`ALL_EXECUTED_CRITICAL_PHASES`. The inspected runtime default is `ANY_CRITICAL_PHASE`; retaining
that default could let a successful preflight or cleanup count as success despite failed evidence.
Critical means "counts toward outcome," not "automatically stop execution." Our Python
orchestration explicitly skips dependent work.

The runtime tracks phases on construction. Skipped action/evidence phases are never constructed;
a failed critical preflight still prevents the all-executed criterion from succeeding. Cleanup
is a separate critical phase whose **run result** verifies absence. The framework ignores the
boolean returned by a phase's `cleanup()` hook, so returning `False` there alone would not enforce
this contract. The adapter's normal cleanup hooks own no artifacts. Immediate cleanup is part
of the shared runner's `finally`; it does not rely on agent cleanup policy.

These semantics were checked against the locally cached 0.0.3 templates, `AbstractPhase.execute`,
`AbstractScenario`, and `OutcomeTracker`. Recheck them against any new runtime before adapting
the course. Standalone tests validate the orchestration and do not emulate platform reporting.

## Exercise

Make cleanup report failure after actually removing the directory. Then decide whether making
cleanup noncritical would satisfy this course's contract.

<details markdown="1">
<summary>Solution</summary>

Use the test runner in `test_cleanup_failure_prevents_success`: call the operation, then return
false for the cleanup stage. The directory is gone, but the result is unsuccessful. Making the
cleanup phase noncritical would permit framework success when cleanup reports failure, violating
this lesson's explicit contract. Another scenario can choose advisory cleanup only if its
contract explains the different interpretation and records remaining artifacts.

</details>

**Next:** [Packaging and handoff](packaging.md). [Return to course](index.md).
