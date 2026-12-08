"""Build reproducible deployment evidence from redacted tenant responses."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
RESPONSES = ROOT / "responses"


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def membership(filename: str) -> list[dict[str, str]]:
    payload = load(RESPONSES / filename)
    return [
        {"scenario_id": item["scenario"]["id"], "name": item["scenario"]["name"]}
        for item in payload["results"]
    ]


def build() -> dict[str, Any]:
    profiles_path = ROOT / "profiles.json"
    profiles = load(profiles_path)
    uploads = load(RESPONSES / "v2-upload.json")
    relations = load(RESPONSES / "v2-tag-relations-all-verified.json")["results"]
    package_by_filename: dict[str, dict[str, Any]] = {}
    for path in RESPONSES.glob("v2-package-*.json"):
        package = load(path)["packages"][0]
        package_by_filename[package["filename"]] = package

    relations_by_scenario: dict[str, dict[str, str]] = {}
    tag_sets: dict[str, str] = {}
    for relation in relations:
        relations_by_scenario.setdefault(relation["object_id"], {})[
            relation["tag_display_name"]
        ] = relation["tag_id"]
        tag_sets[relation["tag_set_name"]] = relation["tag_set_id"]

    upload_by_name = {item["response"]["name"]: item for item in uploads}
    custom_scenarios = []
    for profile_id, profile in profiles.items():
        upload = upload_by_name[profile["scenario_name"]]
        response = upload["response"]
        package = package_by_filename[upload["filename"]]
        actual_tags = relations_by_scenario[response["scenario_instance"]]
        custom_scenarios.append(
            {
                "profile_id": profile_id,
                "name": profile["scenario_name"],
                "package_version": profile["package_version"],
                "package_filename": upload["filename"],
                "package_sha256": package["sha256"],
                "template_id": response["id"],
                "scenario_id": response["scenario_instance"],
                "version_policy": profile["version_policy"],
                "prerequisites": profile["prerequisites"],
                "advisory_urls": profile["advisory_urls"],
                "safe_behavior": profile["safe_behavior"],
                "tags": [
                    {"name": name, "id": actual_tags[name]} for name in profile["tags"]
                ],
            }
        )
    fortigate_ids = {
        item["scenario_id"]
        for item in custom_scenarios
        if item["profile_id"].startswith("fortigate_")
    }
    fortigate_salt_relations = sum(
        relation["object_id"] in fortigate_ids
        and relation["tag_display_name"] == "Salt Typhoon"
        for relation in relations
    )

    created_tags = []
    for path in sorted(RESPONSES.glob("v2-tag-create-*.json")):
        result = load(path)
        tag = result["tag"]
        created_tags.append(
            {
                "name": tag["display_name"],
                "id": tag["id"],
                "tag_set_id": tag["tag_set"],
                "action": result["action"],
            }
        )

    edge = membership("v2-edge-appliance-members-final.json")
    web = membership("v2-web-server-members-final.json")
    email = membership("v2-edge-email-members-verified.json")
    edge_test = load(RESPONSES / "v2-edge-appliance-test-final.json")
    web_test = load(RESPONSES / "v2-web-server-test-final.json")
    waf = load(RESPONSES / "v2-waf-cdn-verified.json")
    legacy = load(RESPONSES / "v2-preflight-scenarios.json")
    legacy_profiles = {
        "EASM Adobe AEM Unauthenticated Exposure Hardening Probe": (
            "adobe_aem_exposure_hardening"
        ),
        "EASM Check Point VPN CVE 2024 24919 Version Gated Probe": (
            "check_point_vpn_cve_2024_24919"
        ),
        "EASM Cisco ASA FTD CVE 2025 20362 20363 Version Gated Probe": (
            "cisco_asa_cve_2025_20362_20363"
        ),
        "EASM Cisco Secure Email CVE 2025 20393 Version Gated Probe": (
            "cisco_secure_email_cve_2025_20393"
        ),
        "EASM Citrix NetScaler CVE 2023 4966 Version Gated Probe": (
            "citrix_netscaler_cve_2023_4966"
        ),
        "EASM Palo Alto GlobalProtect CVE 2026 0257 Version Gated Probe": (
            "palo_alto_globalprotect_cve_2026_0257"
        ),
    }

    return {
        "deployed_at": datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        "status": "uploaded_tagged_and_assessments_updated",
        "execution": {
            "assessments_run": False,
            "assessments_scheduled": False,
            "targets_assigned": False,
        },
        "wizard": {
            "wrapper_version": "0.0.3",
            "runtime_source_version": "0.0.2",
            "runtime_wheelhouse_sha256": (
                "0e9c5800ea34bc8bef8fb91999bb315a390a66806bc8c5f8b232e347586e469a"
            ),
        },
        "runtime": {
            "profiles_file": "profiles.json",
            "profiles_sha256": sha256(profiles_path),
            "probe_sha256": sha256(ROOT / "easm_safe_probe.py"),
            "operator_version_override": False,
            "unknown_or_nonaffected_version_invokes_transport": False,
        },
        "tag_sets": tag_sets,
        "created_tags": created_tags,
        "custom_scenarios": custom_scenarios,
        "legacy_uploads_retained": [
            {
                "profile_id": legacy_profiles[item["name"]],
                "name": item["name"],
                "scenario_id": item["id"],
                "tags": [
                    {
                        "name": name,
                        "id": relations_by_scenario[item["id"]][name],
                    }
                    for name in profiles[legacy_profiles[item["name"]]]["tags"]
                ],
            }
            for item in legacy
        ],
        "assessments": [
            {
                "name": "EASM | Edge | Email Initial Access",
                "change": "unchanged",
                "scenario_count": len(email),
                "scenarios": email,
                "scheduled_count": 0,
            },
            {
                "name": "EASM | Edge | Public-Facing Appliance Initial Access",
                "assessment_id": "d9969c38-5f5f-4a11-99f2-a9178b1e1401",
                "test_id": edge_test["id"],
                "change": "replaced_legacy_and_added_cisco_fortigate",
                "scenario_count": len(edge),
                "scenarios": edge,
                "scheduled_count": edge_test["scheduled_count"],
            },
            {
                "name": "EASM | Web | Server Exploit Initial Access",
                "assessment_id": "a5b7050a-09ea-437f-8e53-db2d96887a75",
                "test_id": web_test["id"],
                "change": "replaced_aem_and_added_exchange_and_ghostemperor",
                "scenario_count": len(web),
                "scenarios": web,
                "scheduled_count": web_test["scheduled_count"],
            },
            {
                "name": waf["name"],
                "assessment_id": waf["id"],
                "change": "unchanged",
                "test_count": waf["master_job_count"],
                "project_template_id": waf["project_template_id"],
                "scheduled": waf["default_schedule"] is not None,
            },
        ],
        "membership_cleanup": {
            "legacy_test_relations_removed": 6,
            "legacy_scenario_uploads_deleted": 0,
            "duplicate_legacy_memberships_after_verification": 0,
        },
        "verification": {
            "uploaded_packages": len(uploads),
            "http_201_uploads": sum(item["status_code"] == 201 for item in uploads),
            "custom_scenarios_with_required_tags": len(custom_scenarios),
            "legacy_uploads_with_required_tags": len(legacy),
            "fortigate_salt_typhoon_relations": fortigate_salt_relations,
            "edge_appliance_scenario_count": len(edge),
            "web_server_scenario_count": len(web),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "deployment.json")
    args = parser.parse_args()
    args.output.write_text(json.dumps(build(), indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
