# Example 1: local canary

Build a complete local action with deterministic evidence and cleanup. The objective is to
write 18 known bytes, read them back exactly, and remove the owned workspace before returning.
Prerequisites: a writable temporary directory and permission to run local Python.

## Configuration

Generation metadata (`configs/canary.wizard.json`):

```json
{
  "scenario_name": "Course Local Canary",
  "scenario_description": "Write, verify, and remove a synthetic temporary marker.",
  "phase_description": "Write, verify, and remove a synthetic temporary marker."
}
```

Execution values (`configs/canary.model.json`):

```json
{
  "example": "canary",
  "label": "lesson"
}
```

The `example` field selects the staged adapter. `label` is a name inside an owned workspace,
not a path. Rejecting slashes and limiting length prevents it from selecting another location.

## Complete source

Save or inspect `examples/scenario-development/scenario_course/canary.py`:

```python
"""Write, verify, and remove one synthetic marker in an owned temporary directory."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

MARKER = b"aiq-course-canary\n"


def validate_label(label: str) -> None:
    if not isinstance(label, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", label):
        raise ValueError("label must be 1-32 lowercase letters, digits, underscores or hyphens")


@dataclass(frozen=True)
class CanaryResult:
    matched: bool
    bytes_written: int


def run_canary(label: str, *, parent: Path | None = None) -> CanaryResult:
    validate_label(label)
    with TemporaryDirectory(prefix="aiq-course-", dir=parent) as directory:
        marker = Path(directory) / f"{label}.txt"
        marker.write_bytes(MARKER)
        matched = marker.read_bytes() == MARKER
        return CanaryResult(matched, len(MARKER))
```

`TemporaryDirectory` creates a unique directory. The `with` statement removes it on normal
return and on exceptions. A cleanup failure propagates, so this function cannot return a
successful result when cleanup raises. Exact content is constant even though the path is unique.

<details markdown="1">
<summary>Python explanation: annotations, dataclasses, bytes, and context managers</summary>

`label: str` and `-> CanaryResult` document expected types; Python does not enforce them at
runtime, so `validate_label` still checks the input. `Path | None` means either a path or no value.
The `*` makes `parent` a named argument. Tests supply their temporary directory as that parent.
A frozen dataclass groups evidence in named fields and prevents assignment to them.
`b"..."` is bytes; `\n` adds one newline byte. A context manager runs its exit logic even if
`return` or an exception leaves the block. A process kill or host crash can still interrupt cleanup.

</details>

## Run and verify

From the repository root after [setup](orientation.md):

```bash
export PYTHONPATH="$PWD/examples/scenario-development"
.venv/bin/python -c 'from scenario_course.canary import run_canary; print(run_canary("lesson"))'
.venv/bin/python -m pytest -q examples/scenario-development/tests/test_canary.py
```

Expected: `CanaryResult(matched=True, bytes_written=18)` and passing tests. The tests check
repeat runs, invalid labels, and cleanup when reading fails. They inspect the owned test parent
for leftovers rather than trusting the function's return value.

<details markdown="1">
<summary>Read the complete focused tests</summary>

```python
from pathlib import Path

import pytest
from scenario_course.canary import MARKER, run_canary


def test_exact_evidence_and_repeatable_cleanup(tmp_path):
    for _ in range(2):
        result = run_canary("lesson", parent=tmp_path)
        assert result.matched
        assert result.bytes_written == len(MARKER)
        assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("label", ["../escape", "", "UPPER", "x" * 33, None, 123])
def test_invalid_label_creates_nothing(tmp_path, label):
    with pytest.raises(ValueError):
        run_canary(label, parent=tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_cleanup_after_read_failure(tmp_path, monkeypatch):
    def fail(_path):
        raise OSError("synthetic read failure")

    monkeypatch.setattr(Path, "read_bytes", fail)
    with pytest.raises(OSError):
        run_canary("lesson", parent=tmp_path)
    assert list(tmp_path.iterdir()) == []
```

</details>

When generated through the [packaging lesson](packaging.md), `main` creates a `CoursePhase`;
its `setup` validates the label, and its `run` calls this function. The adapter reports only
`matched` and byte count. The function owns immediate cleanup; the phase needs no extra files.
This standalone result establishes neither framework execution nor filesystem sensor coverage.

## Exercise

Add a second valid label and a label containing `../`. Predict which can create a directory.
Then inject a read failure and explain why there should be no successful return or leftover file.

<details markdown="1">
<summary>Solution</summary>

`second_lesson` succeeds with the same byte count. `../lesson` raises `ValueError` before the
`with` block. The existing read-failure test replaces `Path.read_bytes` with a function that
raises `OSError`; the context manager still removes the workspace and the exception propagates.
Changing the marker content should require updating evidence expectations, not weakening equality.

</details>

**Stuck?** An import error leads to [setup](orientation.md); a permission or leftover-file issue
leads to [troubleshooting](advanced.md#troubleshooting).

**Next:** [Bounded HTTP](bounded-http.md). [Return to course](index.md).
