"""Materialize immutable EASM runtime sources in Scenario Wizard output trees."""

from __future__ import annotations

import argparse
import json
import pprint
import re
from pathlib import Path

from profile_tools import build_config, load_profiles


def slugify(value: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", value.lower())).strip("_")


def class_stem(value: str) -> str:
    return "".join(token.capitalize() for token in re.findall(r"[A-Za-z0-9]+", value))


def tracker_id(path: Path, default: str) -> str:
    match = re.search(r'TrackerId\s*=\s*["\']([^"\']+)', path.read_text(encoding="utf-8"))
    return match.group(1) if match else default


def descriptor(profile: dict, entryscript: str) -> dict:
    tcp_target = profile.get("protocol") == "tcp_connect"
    target_default = "tcp://example.invalid:4786" if tcp_target else "https://example.invalid"
    target_description = (
        "Explicit TCP/4786 endpoint only; no path, query, fragment, or user information."
        if tcp_target
        else "HTTP(S) origin only; query strings, fragments, and user information are rejected."
    )
    properties = {
        "target_url": {
            "title": "Approved target endpoint",
            "description": target_description,
            "type": "string",
            "default": target_default,
        },
        "observed_product": {
            "title": "EASM observed product",
            "description": "Must exactly match a product alias embedded in the scenario.",
            "type": "string",
            "default": "",
        },
        "observed_version": {
            "title": "EASM observed vendor version",
            "description": "Unknown, malformed, fixed, and nonaffected releases fail closed.",
            "type": "string",
            "default": "",
        },
        "approved": {
            "title": "Explicitly approve this target",
            "type": "boolean",
            "default": False,
        },
        "prerequisites_confirmed": {
            "title": "Confirm documented prerequisites",
            "description": "; ".join(profile.get("prerequisites") or ["None beyond approval"]),
            "type": "boolean",
            "default": False,
        },
        "source_zone": {
            "title": "Source zone or path name",
            "description": (
                "Required only when the scenario profile requires an approved source zone."
            ),
            "type": "string",
            "default": "",
        },
        "source_zone_approved": {
            "title": "Confirm source zone approval",
            "type": "boolean",
            "default": False,
        },
        "timeout_seconds": {
            "title": "Timeout seconds",
            "type": "integer",
            "minimum": 1,
            "maximum": 30,
            "default": 10,
        },
        "verify_tls": {
            "title": "Verify TLS certificates",
            "type": "boolean",
            "default": True,
        },
    }
    order = list(properties)
    return {
        "resources": [
            {
                "engine": "ai_python.exe",
                "entryscript": entryscript,
                "scenario_type": 1,
                "version": 2,
                "supported_platforms": {
                    platform: ">=0.0"
                    for platform in (
                        "osx",
                        "fedora",
                        "centos",
                        "windows",
                        "redhat",
                        "ubuntu",
                        "debian",
                    )
                },
                "schema": {
                    "type": "object",
                    "required": order,
                    "properties": properties,
                },
                "uiSchema": {
                    "target_url": {"ui:placeholder": target_default},
                    "observed_product": {"ui:placeholder": "Exact EASM product name"},
                    "observed_version": {"ui:placeholder": "Observed vendor release"},
                    "approved": {"ui:widget": "checkbox"},
                    "prerequisites_confirmed": {"ui:widget": "checkbox"},
                    "source_zone": {"ui:placeholder": "Approved zone/path, when required"},
                    "source_zone_approved": {"ui:widget": "checkbox"},
                    "timeout_seconds": {"ui:widget": "updown"},
                    "verify_tls": {"ui:widget": "checkbox"},
                    "ui:order": order,
                },
            }
        ]
    }


def phase_source(profile: dict, phase_class: str, phase_tracker: str, description: str) -> str:
    embedded = pprint.pformat(profile, width=96, sort_dicts=False)
    return f'''from easm_phase_adapter import EasmSafeProbePhase


class {phase_class}(EasmSafeProbePhase):
    """Immutable advisory gate plus bounded non-exploitative canary."""

    TrackerId = {phase_tracker!r}
    Subject = {f"{profile['scenario_name']} Phase"!r}
    Description = {description!r}
    Profile = {embedded}
'''


def main_source(
    profile: dict,
    scenario_class: str,
    phase_class: str,
    phase_module: str,
    scenario_tracker: str,
    description: str,
) -> str:
    return f'''from fsf_core.ai_logging.decorators import log_execution
from fsf_core.scenarios.abstract_scenario import AbstractScenario
from fsf_core.scenarios.scenario_executor import ScenarioExecutorClass
from fsf_core.scenarios.scenario_utils import ScenarioUtils

from {phase_module} import {phase_class}


class {scenario_class}(AbstractScenario):
    TrackerId = {scenario_tracker!r}
    Subject = {profile["scenario_name"]!r}
    Description = {description!r}

    @log_execution
    def __init__(self, model):
        super().__init__()
        self.target_url = self._required("target_url", model.get("target_url"))
        self.observed_product = model.get("observed_product", "")
        self.observed_version = model.get("observed_version", "")
        self.approved = model.get("approved", False)
        self.prerequisites_confirmed = model.get("prerequisites_confirmed", False)
        self.source_zone = model.get("source_zone", "")
        self.source_zone_approved = model.get("source_zone_approved", False)
        self.timeout_seconds = self._required("timeout_seconds", model.get("timeout_seconds"))
        self.verify_tls = model.get("verify_tls", True)

    @log_execution
    def run(self):
        {phase_class}(
            True,
            self.target_url,
            self.observed_product,
            self.observed_version,
            self.approved,
            self.prerequisites_confirmed,
            self.source_zone,
            self.source_zone_approved,
            self.timeout_seconds,
            self.verify_tls,
        ).execute()

    @staticmethod
    def _required(name, value):
        if value is None or value == "":
            ScenarioUtils.ThrowInvalidParameterError("Argument {{}} is required".format(name))
        return value


def run(*args):
    ScenarioExecutorClass().Run()


if __name__ == "__main__":
    run()
'''


def patch_scenario(root: Path, profile_id: str, profile: dict) -> None:
    scenario_dir = root / slugify(profile["scenario_name"])
    if not scenario_dir.is_dir():
        raise FileNotFoundError(f"generated scenario not found: {scenario_dir}")
    config = build_config(profile)
    phase_files = [
        path
        for path in scenario_dir.glob("*_phase.py")
        if path.name not in {"easm_phase_adapter.py", "easm_safe_probe_phase.py"}
    ]
    if len(phase_files) != 1:
        raise ValueError(f"expected one generated phase in {scenario_dir}, found {phase_files}")
    phase_path = phase_files[0]
    phase_module = phase_path.stem
    main_path = scenario_dir / "main.py"
    stem = class_stem(profile["scenario_name"])
    scenario_class = f"{stem}Scenario"
    phase_class = f"{stem}Phase"
    scenario_tracker = tracker_id(main_path, f"local-{profile_id}-scenario")
    phase_tracker = tracker_id(phase_path, f"local-{profile_id}-phase")

    (scenario_dir / "easm_safe_probe.py").write_text(
        (Path(__file__).resolve().parent / "easm_safe_probe.py").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (scenario_dir / "easm_phase_adapter.py").write_text(
        (Path(__file__).resolve().parent / "easm_safe_probe_phase.py").read_text(
            encoding="utf-8"
        ),
        encoding="utf-8",
    )
    phase_path.write_text(
        phase_source(profile, phase_class, phase_tracker, config["phase_description"]),
        encoding="utf-8",
    )
    main_path.write_text(
        main_source(
            profile,
            scenario_class,
            phase_class,
            phase_module,
            scenario_tracker,
            config["scenario_description"],
        ),
        encoding="utf-8",
    )
    descriptor_path = scenario_dir / "descriptor.json"
    descriptor_path.write_text(
        json.dumps(descriptor(profile, "main.py"), indent=2) + "\n",
        encoding="utf-8",
    )
    model = {
        "target_url": (
            "tcp://example.invalid:4786"
            if profile.get("protocol") == "tcp_connect"
            else "https://example.invalid"
        ),
        "observed_product": "",
        "observed_version": "",
        "approved": False,
        "prerequisites_confirmed": False,
        "source_zone": "",
        "source_zone_approved": False,
        "timeout_seconds": 10,
        "verify_tls": True,
    }
    (scenario_dir / "model.json").write_text(
        json.dumps(model, indent=2) + "\n", encoding="utf-8"
    )
    (scenario_dir / "version.txt").write_text(str(profile["package_version"]), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--generated", type=Path, required=True)
    parser.add_argument("--profile", action="append", dest="profile_ids")
    args = parser.parse_args()
    profiles = load_profiles()
    selected = args.profile_ids or list(profiles)
    for profile_id in selected:
        patch_scenario(args.generated, profile_id, profiles[profile_id])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
