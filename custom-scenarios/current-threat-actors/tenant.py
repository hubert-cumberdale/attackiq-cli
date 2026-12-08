"""Resumeable tenant assembly through existing CLI commands. Never target or execute.

Every mutation first writes and validates its CLI dry-run request. Uploads are
matched by exact name, deterministic tracker UUID, and SHA-1 of the reviewed zip;
the manifest also retains SHA-256. Gated catalog modules are not attached.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import uuid
from pathlib import Path

from content import ASSESSMENTS, CATALOG, PROFILES, SOURCES, defaults, write_json

from build import inspect_package, invoke


def rows(payload):
    return payload.get("results", []) if isinstance(payload, dict) else payload


def relation_id(value):
    return value.get("id") if isinstance(value, dict) else value


class Tenant:
    def __init__(self, cli, directory, apply):
        self.cli = cli.resolve()
        self.directory = directory.resolve()
        self.apply = apply
        self.state_path = self.directory / "tenant-state.json"
        self.state = (
            json.loads(self.state_path.read_text())
            if self.state_path.exists()
            else {
                "assessments": {},
                "tests": {},
                "scenarios": {},
                "instances": {},
                "targets_assigned": False,
                "executions_started": False,
            }
        )

    def save(self):
        # Atomic replacement makes interrupted builds safely resumeable.
        temporary = self.state_path.with_suffix(".tmp")
        write_json(temporary, self.state)
        temporary.replace(self.state_path)

    def read(self, key, argv, *, process_timeout=180):
        output = self.directory / f"{key}.json"
        invoke(
            self.cli,
            [*argv, "--output", output],
            self.directory / f"{key}-log.json",
            timeout=process_timeout,
        )
        if "--dry-run" in argv:
            # Existing generic-call previews render a Rich panel and ignore --output.
            log = json.loads((self.directory / f"{key}-log.json").read_text())
            lines = [
                line[1:-1].rstrip()
                for line in log["stdout"].splitlines()
                if line.startswith("│") and line.endswith("│")
            ]
            preview = json.loads("\n".join(lines))
            write_json(output, preview)
            return preview
        return json.loads(output.read_text())

    def mutate(self, key, argv, *, operation=None, generic=False, expected_body=None):
        preview_args = [*argv, "--dry-run"] if generic else argv
        plan = self.read(key + "-plan", preview_args)
        if generic:
            if operation == "v1_test_scenarios_partial_update":
                method = "PATCH"
                suffix = "/v1/test_scenarios/" + plan["path_params"]["id"]
            elif operation == "v1_tagged_items_bulk_create_create":
                method = "POST"
                suffix = "/v1/tagged_items/bulk_create"
                owned = {scenario["id"] for scenario in self.state["scenarios"].values()}
                if (
                    not expected_body
                    or not expected_body.get("data")
                    or any(
                        row.get("content_type") != "scenario" or row.get("object_id") not in owned
                        for row in expected_body["data"]
                    )
                ):
                    raise RuntimeError("Bulk tags may only reference owned custom scenarios")
            else:
                raise RuntimeError("Unexpected generic mutation")
            if plan.get("method") != method or not plan["url"].endswith(suffix):
                raise RuntimeError("Unexpected generic mutation target")
        elif operation and plan.get("operation_id") != operation:
            raise RuntimeError("Unexpected mutation operation")
        if (
            expected_body is not None
            and plan.get("body" if generic else "json_body") != expected_body
        ):
            raise RuntimeError("Dry-run body differs from the reviewed body")
        write_json(
            self.directory / f"{key}-review.json",
            {
                "reviewed": True,
                "operation": operation,
                "plan_sha256": hashlib.sha256(
                    json.dumps(plan, sort_keys=True).encode()
                ).hexdigest(),
            },
        )
        if not self.apply:
            return None
        result_path = self.directory / (key + "-result.json")
        if key.startswith("create-") and result_path.exists():
            return json.loads(result_path.read_text())
        return self.read(key + "-result", argv if generic else [*argv, "--apply"])

    def upload(self, profile, package):
        key = profile["key"]
        checked = inspect_package(Path(package["path"]), profile)
        if checked["sha256"] != package["sha256"]:
            raise RuntimeError("Package has changed since review")
        if key in self.state["scenarios"]:
            if self.state["scenarios"][key]["package_sha256"] != checked["sha256"]:
                raise RuntimeError("Uploaded package provenance changed")
            return self.state["scenarios"][key]["id"]
        result_path = self.directory / f"upload-{key}-result.json"
        existing = rows(
            self.read("upload-existing-" + key, ["scenarios", "list", "--name", profile["name"]])
        )
        matching = [row for row in existing if row["name"] == profile["name"]]
        if len(matching) > 1:
            raise RuntimeError("Multiple exact-name scenarios prevent safe upload recovery")
        recovered = bool(matching)
        if recovered:
            template = matching[0]["scenario_template"]
            if not isinstance(template, dict):
                raise RuntimeError("Catalog recovery needs full template provenance")
        elif result_path.exists():
            upload = json.loads(result_path.read_text())
        else:
            upload = self.mutate(
                "upload-" + key,
                ["scenarios", "upload", package["path"], "--timeout", "120"],
                operation="scenario_template_upload",
            )
        if not recovered:
            if upload is None:
                return str(uuid.uuid5(uuid.NAMESPACE_URL, "preview/scenario/" + key))
            if not isinstance(upload, list) or len(upload) != 1 or upload[0]["status_code"] != 201:
                raise RuntimeError("Upload response is not a single successful create")
            template = upload[0]["response"]
        expected_sha1 = hashlib.sha1(Path(package["path"]).read_bytes()).hexdigest()
        if (
            template["name"] != profile["name"]
            or template["descriptor_json"]["trackerId"] != checked["tracker_id"]
            or template["zip_file_sha1"] != expected_sha1
        ):
            raise RuntimeError("Uploaded name/tracker/archive fingerprint mismatch")
        listed = (
            existing
            if recovered
            else rows(self.read("resolve-" + key, ["scenarios", "list", "--name", profile["name"]]))
        )
        exact = [
            row
            for row in listed
            if row["name"] == profile["name"]
            and row["id"] == template["scenario_instance"]
            and relation_id(row["scenario_template"]) == template["id"]
        ]
        if len(exact) != 1:
            raise RuntimeError("Uploaded scenario did not resolve uniquely")
        if not self.apply:
            return exact[0]["id"]
        self.state["scenarios"][key] = {
            "id": exact[0]["id"],
            "template_id": template["id"],
            "name": profile["name"],
            "tracker_id": checked["tracker_id"],
            "package_sha256": checked["sha256"],
            "upload_sha1": expected_sha1,
            "provenance": "catalog-recovered" if recovered else "upload-response",
        }
        self.save()
        print(f"{key}: upload fingerprint and catalog identity verified", flush=True)
        return exact[0]["id"]

    def assemble(self, *, upload_content, template_id):
        try:
            uuid.UUID(template_id)
        except (ValueError, TypeError, AttributeError):
            raise RuntimeError("An approved empty template UUID is required") from None
        packages_path = self.directory / "packages.json"
        packages = json.loads(packages_path.read_text()) if packages_path.exists() else {}
        if upload_content and set(packages) != {p["key"] for p in PROFILES}:
            raise RuntimeError("All reviewed packages must exist before content assembly")
        template = self.read("assembly-template", ["templates", "show", template_id])
        template_tests = self.read(
            "assembly-template-tests",
            [
                "templates",
                "tests",
                "--template-id",
                template_id,
                "--page",
                "1",
                "--page-size",
                "200",
            ],
        )
        if (
            not isinstance(template, dict)
            or template.get("id") != template_id
            or template.get("num_tests") != 0
            or (isinstance(template_tests, dict) and "results" not in template_tests)
            or (isinstance(template_tests, dict) and template_tests.get("next"))
            or rows(template_tests) != []
        ):
            raise RuntimeError("Selected template must be verified empty before assembly")
        catalog = self.read("assembly-inventory", ["export", "assessments"])
        # Refuse unowned exact-name collisions; state is required to resume writes.
        for assessment in ASSESSMENTS:
            key = assessment["key"]
            matches = [row for row in rows(catalog) if row["name"] == assessment["name"]]
            known = self.state["assessments"].get(key)
            previous = self.directory / f"create-assessment-{key}-result.json"
            if not known and previous.exists():
                created = json.loads(previous.read_text())
                known = {"id": created["project_id"], "name": assessment["name"]}
                if self.apply:
                    self.state["assessments"][key] = known
                    self.save()
            if len(matches) > 1 or (matches and (not known or matches[0]["id"] != known["id"])):
                raise RuntimeError("Unowned assessment name collision; inspect private inventory")
            if not known:
                body = {"project_name": assessment["name"], "template": template_id}
                response = self.mutate(
                    "create-assessment-" + key,
                    [
                        "assessments",
                        "create-from-template",
                        "--template-id",
                        template_id,
                        "--name",
                        assessment["name"],
                    ],
                    operation="v1_assessments_project_from_template_create",
                    expected_body=body,
                )
                assessment_id = (
                    response["project_id"]
                    if response
                    else str(uuid.uuid5(uuid.NAMESPACE_URL, "preview/assessment/" + key))
                )
                known = {"id": assessment_id, "name": assessment["name"]}
                if self.apply:
                    self.state["assessments"][key] = known
                    self.save()
            assessment_id = known["id"]
            for index, name in enumerate(assessment["tests"]):
                test_key = f"{key}-{index}"
                test = self.state["tests"].get(test_key)
                if not test:
                    response = self.mutate(
                        "create-test-" + test_key,
                        ["tests", "create", "--assessment-id", assessment_id, "--name", name],
                        operation="v1_tests_create",
                        expected_body={"project": assessment_id, "name": name},
                    )
                    test = {
                        "id": response["id"]
                        if response
                        else str(uuid.uuid5(uuid.NAMESPACE_URL, "preview/test/" + test_key)),
                        "name": name,
                        "assessment_id": assessment_id,
                    }
                    if self.apply:
                        self.state["tests"][test_key] = test
                        self.save()
                if not upload_content:
                    continue
                selected = [p for p in PROFILES if p["actor"] == key and p["test_index"] == index]
                selected_ids = {p["key"]: self.upload(p, packages[p["key"]]) for p in selected}
                self.configure_test(test_key, test["id"], selected, selected_ids)
        if self.apply:
            self.verify(upload_content=upload_content)
        self.manifest()

    def instances(self, test_id, key):
        payload = self.read(
            "instances-" + key,
            [
                "call",
                "v1_test_scenarios_list",
                "--param",
                "scenario_master_job_id=" + test_id,
                "--param",
                "page_size=200",
            ],
        )
        if isinstance(payload, dict) and payload.get("next"):
            raise RuntimeError("Unexpected instance pagination")
        return rows(payload)

    def configure_test(self, key, test_id, selected, selected_ids):
        current = self.instances(test_id, key) if self.apply else []
        assigned = [relation_id(row["scenario"]) for row in current]
        wanted = list(selected_ids.values())
        if len(assigned) != len(set(assigned)) or set(assigned) - set(wanted):
            raise RuntimeError("Duplicate or unexpected test content")
        missing = [identifier for identifier in wanted if identifier not in assigned]
        if missing:
            args = ["tests", "add-scenarios", test_id]
            for identifier in missing:
                args += ["--scenario-id", identifier]
            self.mutate("assign-" + key, args, operation="v1_tests_bulk_add_scenarios_create")
        current = self.instances(test_id, key + "-assigned") if self.apply else []
        for order, profile in enumerate(selected, start=1):
            identifier = selected_ids[profile["key"]]
            matched = [row for row in current if relation_id(row["scenario"]) == identifier]
            if self.apply and len(matched) != 1:
                raise RuntimeError("Scenario instance is not unique")
            instance_id = (
                matched[0]["id"]
                if matched
                else str(uuid.uuid5(uuid.NAMESPACE_URL, "preview/instance/" + profile["key"]))
            )
            body = {"model_json": defaults(), "order": order}
            body_path = self.directory / f"model-{profile['key']}.json"
            write_json(body_path, body)
            self.mutate(
                "configure-" + profile["key"],
                [
                    "call",
                    "v1_test_scenarios_partial_update",
                    "--param",
                    "id=" + instance_id,
                    "--body-file",
                    body_path,
                ],
                operation="v1_test_scenarios_partial_update",
                generic=True,
                expected_body=body,
            )
            if self.apply:
                self.state["instances"][profile["key"]] = {
                    "id": instance_id,
                    "test_id": test_id,
                    "scenario_id": identifier,
                    "model_sha256": hashlib.sha256(
                        json.dumps(defaults(), sort_keys=True).encode()
                    ).hexdigest(),
                }
                self.save()

    def verify(self, *, upload_content):
        assessments = rows(self.read("verification-assessments", ["export", "assessments"]))
        tests = rows(self.read("verification-tests", ["export", "tests"]))
        evidence = []
        for actor in ASSESSMENTS:
            owned = self.state["assessments"][actor["key"]]
            matches = [a for a in assessments if a["name"] == actor["name"]]
            if len(matches) != 1 or matches[0]["id"] != owned["id"]:
                raise RuntimeError("Assessment uniqueness verification failed")
            assessment = matches[0]
            if (
                assessment["default_asset_count"] != 0
                or assessment["default_asset_group_count"] != 0
                or assessment.get("default_schedule")
            ):
                raise RuntimeError("Untargeted/unscheduled assessment gate failed")
            selected = [t for t in tests if relation_id(t["project"]) == owned["id"]]
            if len(selected) != 3 or {t["name"] for t in selected} != set(actor["tests"]):
                raise RuntimeError("Exactly-three-tests verification failed")
            scenario_count = 0
            if upload_content:
                for index in range(3):
                    test_key = f"{actor['key']}-{index}"
                    instances = self.instances(
                        self.state["tests"][test_key]["id"], test_key + "-verified"
                    )
                    expected = [
                        p
                        for p in PROFILES
                        if p["actor"] == actor["key"] and p["test_index"] == index
                    ]
                    if len(instances) != len(expected):
                        raise RuntimeError("Scenario count verification failed")
                    expected_ids = {self.state["scenarios"][p["key"]]["id"] for p in expected}
                    if {relation_id(i["scenario"]) for i in instances} != expected_ids:
                        raise RuntimeError("Unexpected scenario identity during final verification")
                    for instance in instances:
                        if instance["model_json"] != defaults():
                            raise RuntimeError("Closed-gate parameter verification failed")
                    scenario_count += len(instances)
            evidence.append(
                {
                    "assessment": actor["key"],
                    "tests": 3,
                    "scenario_instances": scenario_count,
                    "targets": 0,
                    "schedules": 0,
                }
            )
        write_json(
            self.directory / "tenant-verification.json",
            {"verified": True, "assessments": evidence, "executions_started": False},
        )

    def manifest(self):
        tag_evidence = self.directory / "tagging-verification.json"
        tags = (
            json.loads(tag_evidence.read_text())
            if tag_evidence.exists()
            else {"verified": False, "status": "package metadata only; tenant association pending"}
        )
        remaining = [
            "Verified AWS workload costs and approved spending cap",
            "Licensed images and dedicated application targets",
            "New isolated SaaS tenants",
            "Native behavior modules",
            "Preflight and scenario smoke runs on native targets",
            "Baseline/detection tuning/remediation runs and 15-minute alert evidence",
        ]
        if not tags.get("verified"):
            remaining.append("Tenant tag association")
        write_json(
            self.directory / "build-manifest.json",
            {
                "state": self.state,
                "research_cutoff": "2026-10-05",
                "sources": SOURCES,
                "behavior_matrix": PROFILES,
                "disabled_catalog_candidates": CATALOG,
                "tags": tags,
                "baseline": "not run",
                "remediation": "not run",
                "high_fidelity_enabled": False,
                "remaining_gates": remaining,
            },
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument(
        "--template-id", required=True, help="Approved empty assessment template UUID."
    )
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--upload-content", action="store_true")
    args = parser.parse_args()
    Tenant(args.cli, args.directory, args.apply).assemble(
        upload_content=args.upload_content, template_id=args.template_id
    )


if __name__ == "__main__":
    main()
