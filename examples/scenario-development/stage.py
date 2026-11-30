"""Install reviewed teaching source into a fresh generated scenario, outside Git."""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path
from uuid import UUID, uuid5

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]


def tracker(path: Path) -> str:
    match = re.search(r'TrackerId\s*=\s*["\']([^"\']+)', path.read_text(encoding="utf-8"))
    if match is None:
        raise ValueError("Expected a generated TrackerId; use a fresh Wizard output directory")
    return str(UUID(match[1]))


def stage(scenario: Path, example: str) -> None:
    scenario = scenario.resolve(strict=True)
    if scenario == REPO or REPO in scenario.parents:
        raise ValueError("Generated scenarios must remain outside this repository")
    if example not in {"canary", "http", "multi"}:
        raise ValueError("Unknown course example")
    if any(path.is_symlink() for path in scenario.rglob("*")):
        raise ValueError("Use a fresh generated tree without symlinks")
    phase_files = list(scenario.glob("*_phase.py"))
    if len(phase_files) != 1 or (scenario / "course_identity.py").exists():
        raise ValueError("Stage once into a fresh single-phase generated tree")
    scenario_id = tracker(scenario / "main.py")
    phase_id = tracker(phase_files[0])
    model = json.loads((ROOT / "configs" / f"{example}.model.json").read_text())
    properties = {
        "example": {"type": "string", "enum": [example], "default": example},
    }
    if example in {"canary", "multi"}:
        properties["label"] = {
            "type": "string",
            "pattern": "^[a-z][a-z0-9_-]{0,31}$",
            "default": "lesson",
        }
    if example == "http":
        properties.update(
            {
                "url": {"type": "string", "default": model["url"]},
                "timeout_seconds": {"type": "number", "minimum": 0.1, "maximum": 5, "default": 2},
            }
        )
    if example == "multi":
        properties["expected_bytes"] = {
            "type": "integer",
            "minimum": 1,
            "maximum": 64,
            "default": model["expected_bytes"],
        }
    descriptor = json.loads((scenario / "descriptor.json").read_text())
    resource = descriptor["resources"][0]
    resource["entryscript"] = "main.py"
    resource["schema"] = {
        "type": "object",
        "required": list(properties),
        "properties": properties,
    }
    resource["uiSchema"] = {"ui:order": list(properties)}
    if (scenario / "scenario_course").exists():
        raise ValueError("Refusing to replace existing source")
    shutil.copytree(
        ROOT / "scenario_course",
        scenario / "scenario_course",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    multi = example == "multi"
    shutil.copyfile(
        ROOT / "wizard" / ("main_multi.py" if multi else "main_single.py"), scenario / "main.py"
    )
    shutil.copyfile(
        ROOT / "wizard" / ("multi_phase.py" if multi else "single_phase.py"),
        scenario / "course_phases.py",
    )
    phase_ids = [phase_id] + [
        str(uuid5(UUID(phase_id), name)) for name in ("action", "evidence", "cleanup")
    ]
    (scenario / "course_identity.py").write_text(
        f"SCENARIO_ID = {scenario_id!r}\nPHASE_IDS = {phase_ids!r}\n", encoding="utf-8"
    )
    (scenario / "descriptor.json").write_text(json.dumps(descriptor, indent=2) + "\n")
    (scenario / "model.json").write_text(json.dumps(model, indent=2) + "\n")
    phase_files[0].unlink()  # Remove the unused generated shell-command scaffold.


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("example", choices=("canary", "http", "multi"))
    args = parser.parse_args()
    stage(args.scenario, args.example)
