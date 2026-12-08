"""Profile loading and display text derived from immutable advisory matrices."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent


def load_profiles(path: Path | None = None) -> dict[str, dict[str, Any]]:
    payload = json.loads((path or ROOT / "profiles.json").read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("profiles must be a JSON object")
    return payload


def affected_release_text(profile: Mapping[str, Any]) -> str:
    policy = profile["version_policy"]
    if policy["mode"] == "all_supported":
        return str(policy["affected_display"])
    return "; ".join(str(rule["affected"]) for rule in policy["rules"])


def fixed_release_text(profile: Mapping[str, Any]) -> str:
    policy = profile["version_policy"]
    if policy["mode"] == "all_supported":
        return str(policy["fixed_display"])
    seen: list[str] = []
    for rule in policy["rules"]:
        text = f"{rule['family']} -> {rule['fixed']}"
        if text not in seen:
            seen.append(text)
    return "; ".join(seen)


def scenario_description(profile: Mapping[str, Any]) -> str:
    prerequisites = profile.get("prerequisites") or ["explicit target approval"]
    parts = [
        str(profile["summary"]),
        f"Affected: {affected_release_text(profile)}.",
        f"First fixed release or required remediation: {fixed_release_text(profile)}.",
        f"Prerequisites: {'; '.join(str(item) for item in prerequisites)}.",
        f"Advisory source: {', '.join(str(url) for url in profile['advisory_urls'])}.",
        f"Safe behavior: {profile['safe_behavior']}.",
        "A positive response is an exposure signal only; this probe does not prove exploitability.",
    ]
    if profile.get("actor_note"):
        parts.append(str(profile["actor_note"]))
    return " ".join(parts)


def phase_description(profile: Mapping[str, Any]) -> str:
    return (
        f"Fail closed unless approval, exact product, observed version, and prerequisites match. "
        f"Affected: {affected_release_text(profile)}. Fixed/remediated: "
        f"{fixed_release_text(profile)}. {profile['safe_behavior']}."
    )


def build_config(profile: Mapping[str, Any]) -> dict[str, str]:
    return {
        "scenario_name": str(profile["scenario_name"]),
        "scenario_description": scenario_description(profile),
        "phase_description": phase_description(profile),
    }
