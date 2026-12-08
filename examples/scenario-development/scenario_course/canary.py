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
