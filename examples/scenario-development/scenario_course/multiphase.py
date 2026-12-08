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
