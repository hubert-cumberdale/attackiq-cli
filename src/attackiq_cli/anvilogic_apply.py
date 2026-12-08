from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any, Protocol, cast

from attackiq_cli.client import paginate_results
from attackiq_cli.service_core import ServiceContext, build_client, ensure_auth
from attackiq_cli.services_assessment_tests import (
    fetch_assessment_detail,
    fetch_test_detail,
    list_assessments,
    list_tests,
)
from attackiq_cli.services_mutations import (
    add_scenarios_to_test,
    create_assessment_from_template,
    create_test,
)
from attackiq_cli.services_templates import (
    TemplateTestFilters,
    fetch_template_detail,
    list_template_tests,
)
from attackiq_cli.spec import validate_workflow_request

SCHEMA_VERSION = 1


class ApplyPlanError(ValueError):
    """Raised when apply cannot proceed without risking duplicate or malformed objects."""


class ApplyBackend(Protocol):
    def verify_blank_template(self, template_id: str) -> None: ...

    def find_assessments_exact(self, name: str) -> list[dict[str, Any]]: ...

    def get_assessment(self, assessment_id: str) -> dict[str, Any]: ...

    def create_assessment(self, template_id: str, name: str) -> dict[str, Any]: ...

    def list_assessment_tests(self, assessment_id: str) -> list[dict[str, Any]]: ...

    def find_tests_exact(self, assessment_id: str, name: str) -> list[dict[str, Any]]: ...

    def get_test(self, test_id: str) -> dict[str, Any]: ...

    def create_test(self, assessment_id: str, name: str) -> dict[str, Any]: ...

    def get_test_scenario_ids(self, test_id: str) -> set[str]: ...

    def add_scenarios(self, test_id: str, scenario_ids: list[str]) -> None: ...


class AttackIQApplyBackend:
    def __init__(
        self,
        context: ServiceContext,
        *,
        insecure: bool,
        timeout: float | None,
    ) -> None:
        self.context = context
        self.insecure = insecure
        self.timeout = timeout
        validate_workflow_request(
            context.spec.get_operation("v1_test_scenarios_list"),
            {"scenario_master_job_id": ""},
        )

    def verify_blank_template(self, template_id: str) -> None:
        detail = fetch_template_detail(
            self.context,
            template_id=template_id,
            insecure=self.insecure,
            timeout=self.timeout,
        )
        if str(detail.get("id") or "") != template_id:
            raise ApplyPlanError("Blank template lookup returned a different template ID.")
        tests = list_template_tests(
            self.context,
            page=None,
            page_size=200,
            filters=TemplateTestFilters(project_template_id=template_id),
            insecure=self.insecure,
            timeout=self.timeout,
        )
        if tests:
            raise ApplyPlanError(
                f"Template {template_id} is not blank; it contains {len(tests)} test(s)."
            )

    def find_assessments_exact(self, name: str) -> list[dict[str, Any]]:
        values = list_assessments(
            self.context,
            page=None,
            page_size=200,
            query_params={"name": name},
            insecure=self.insecure,
            timeout=self.timeout,
        )
        return [item for item in values if str(item.get("name") or "") == name]

    def get_assessment(self, assessment_id: str) -> dict[str, Any]:
        return fetch_assessment_detail(
            self.context,
            assessment_id=assessment_id,
            insecure=self.insecure,
            timeout=self.timeout,
        )

    def create_assessment(self, template_id: str, name: str) -> dict[str, Any]:
        return create_assessment_from_template(
            self.context,
            template_id=template_id,
            project_name=name,
            blueprint_id=None,
            insecure=self.insecure,
            timeout=self.timeout,
        )

    def list_assessment_tests(self, assessment_id: str) -> list[dict[str, Any]]:
        values = list_tests(
            self.context,
            page=None,
            page_size=200,
            query_params=None,
            insecure=self.insecure,
            timeout=self.timeout,
        )
        return [
            item for item in values if _related_id(item.get("project")) == assessment_id
        ]

    def find_tests_exact(self, assessment_id: str, name: str) -> list[dict[str, Any]]:
        values = list_tests(
            self.context,
            page=None,
            page_size=200,
            query_params={"name": name},
            insecure=self.insecure,
            timeout=self.timeout,
        )
        return [
            item
            for item in values
            if str(item.get("name") or "") == name
            and _related_id(item.get("project")) == assessment_id
        ]

    def get_test(self, test_id: str) -> dict[str, Any]:
        return fetch_test_detail(
            self.context,
            test_id=test_id,
            insecure=self.insecure,
            timeout=self.timeout,
        )

    def create_test(self, assessment_id: str, name: str) -> dict[str, Any]:
        return create_test(
            self.context,
            assessment_id=assessment_id,
            name=name,
            insecure=self.insecure,
            timeout=self.timeout,
        )

    def get_test_scenario_ids(self, test_id: str) -> set[str]:
        operation = self.context.spec.get_operation("v1_test_scenarios_list")
        ensure_auth(operation, self.context.auth)
        with build_client(
            self.context.base_url,
            self.context.config,
            self.context.auth,
            insecure=self.insecure,
            timeout=self.timeout,
        ) as client:
            records = list(
                paginate_results(
                    client,
                    operation,
                    page_size=200,
                    query_params={"scenario_master_job_id": test_id},
                )
            )
        result: set[str] = set()
        for record in records:
            scenario_id = _related_id(record.get("scenario"))
            if scenario_id:
                result.add(scenario_id)
        return result

    def add_scenarios(self, test_id: str, scenario_ids: list[str]) -> None:
        add_scenarios_to_test(
            self.context,
            test_id=test_id,
            scenario_ids=scenario_ids,
            insecure=self.insecure,
            timeout=self.timeout,
        )


def load_apply_plan(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ApplyPlanError(f"Could not read apply plan: {path}") from exc
    _validate_apply_plan(payload)
    return cast(dict[str, Any], payload)


def apply_reconciliation_plan(
    plan: dict[str, Any],
    *,
    plan_path: Path,
    state_path: Path,
    backend: ApplyBackend,
) -> dict[str, Any]:
    _validate_apply_plan(plan)
    plan_sha256 = _sha256_file(plan_path)
    state = _load_state(state_path, plan_sha256)
    backend.verify_blank_template(plan["blank_template_id"])

    for assessment_plan in plan["assessments"]:
        source_id = assessment_plan["source_scenario_id"]
        recorded = state["assessments"].get(source_id)
        if recorded is None:
            collisions = backend.find_assessments_exact(assessment_plan["name"])
            if collisions:
                raise ApplyPlanError(
                    f"Assessment name collision without recorded provenance: "
                    f"{assessment_plan['name']!r}."
                )
            created = backend.create_assessment(
                plan["blank_template_id"], assessment_plan["name"]
            )
            assessment_id = _required_id(created, "assessment")
            recorded = {
                "id": assessment_id,
                "name": assessment_plan["name"],
                "status": "applying",
                "bootstrap_verified": False,
                "tests": {},
            }
            state["assessments"][source_id] = recorded
            _write_state(state_path, state)
        else:
            assessment_id = recorded["id"]
            _verify_named_object(
                backend.get_assessment(assessment_id),
                expected_id=assessment_id,
                expected_name=assessment_plan["name"],
                label="assessment",
            )

        if not recorded.get("bootstrap_verified"):
            bootstrap_tests = backend.list_assessment_tests(assessment_id)
            if bootstrap_tests:
                raise ApplyPlanError(
                    "The blank template created unexpected bootstrap tests; refusing to "
                    "continue because exact stage naming cannot be guaranteed."
                )
            recorded["bootstrap_verified"] = True
            _write_state(state_path, state)

        for test_plan in assessment_plan["tests"]:
            stage_key = f"{test_plan['source_order']}:{test_plan['source_stage_id']}"
            test_state = recorded["tests"].get(stage_key)
            if test_state is None:
                collisions = backend.find_tests_exact(assessment_id, test_plan["name"])
                if collisions:
                    raise ApplyPlanError(
                        f"Test name collision without recorded provenance: {test_plan['name']!r}."
                    )
                created = backend.create_test(assessment_id, test_plan["name"])
                test_id = _required_id(created, "test")
                test_state = {
                    "id": test_id,
                    "name": test_plan["name"],
                    "scenario_ids": [],
                    "status": "applying",
                }
                recorded["tests"][stage_key] = test_state
                _write_state(state_path, state)
            else:
                test_id = test_state["id"]
                detail = backend.get_test(test_id)
                _verify_named_object(
                    detail,
                    expected_id=test_id,
                    expected_name=test_plan["name"],
                    label="test",
                )
                project_id = _related_id(detail.get("project"))
                if project_id and project_id != assessment_id:
                    raise ApplyPlanError(f"Recorded test {test_id} belongs to another assessment.")

            existing_ids = backend.get_test_scenario_ids(test_id)
            requested_ids = set(test_plan["scenario_ids"])
            missing_ids = sorted(requested_ids - existing_ids)
            if missing_ids:
                backend.add_scenarios(test_id, missing_ids)
                existing_ids = backend.get_test_scenario_ids(test_id)
                still_missing = requested_ids - existing_ids
                if still_missing:
                    raise ApplyPlanError(
                        f"AttackIQ did not confirm {len(still_missing)} scenario assignment(s) "
                        f"for test {test_id}."
                    )
            test_state["scenario_ids"] = sorted(existing_ids & requested_ids)
            test_state["status"] = "applied"
            _write_state(state_path, state)
        recorded["status"] = "applied"
        _write_state(state_path, state)

    state["counts"] = {
        "applied_assessments": len(state["assessments"]),
        "applied_tests": sum(
            len(item["tests"]) for item in state["assessments"].values()
        ),
        "deferred_assessments": len(plan["deferred_scenario_ids"]),
    }
    _write_state(state_path, state)
    return state


def _validate_apply_plan(payload: Any) -> None:
    if not isinstance(payload, dict):
        raise ApplyPlanError("Apply plan must be a JSON object.")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise ApplyPlanError("Apply plan schema version is unsupported.")
    if payload.get("workflow") != "anvilogic_coverage":
        raise ApplyPlanError("Apply plan workflow is not anvilogic_coverage.")
    if payload.get("blank_template_requirement") != {"tests": 0, "verify_at_apply": True}:
        raise ApplyPlanError("Apply plan does not require a verified zero-test template.")
    if payload.get("prohibited_actions") != [
        "set_targets",
        "set_schedules",
        "run_assessment",
    ]:
        raise ApplyPlanError("Apply plan mutation boundary is invalid.")
    if not isinstance(payload.get("blank_template_id"), str) or not payload[
        "blank_template_id"
    ]:
        raise ApplyPlanError("Apply plan needs a blank template ID.")
    assessments = payload.get("assessments")
    if not isinstance(assessments, list):
        raise ApplyPlanError("Apply plan assessments must be a list.")
    source_ids: set[str] = set()
    for assessment in assessments:
        if not isinstance(assessment, dict):
            raise ApplyPlanError("Every planned assessment must be an object.")
        source_id = assessment.get("source_scenario_id")
        if not isinstance(source_id, str) or not source_id or source_id in source_ids:
            raise ApplyPlanError("Planned assessment source IDs must be unique and non-empty.")
        source_ids.add(source_id)
        if assessment.get("name") != (
            f"[AVL] {source_id} - {assessment.get('source_title', '')}"
        ):
            raise ApplyPlanError("Planned assessment name does not match the required format.")
        tests = assessment.get("tests")
        if not isinstance(tests, list):
            raise ApplyPlanError("Planned assessment tests must be a list.")
        if not all(isinstance(test, dict) for test in tests):
            raise ApplyPlanError("Every planned test must be an object.")
        if [test.get("source_order") for test in tests if isinstance(test, dict)] != list(
            range(1, len(tests) + 1)
        ):
            raise ApplyPlanError("Planned tests must preserve contiguous stage order.")
        for test in tests:
            name = test.get("name")
            prefix = f"[Stage {test['source_order']:02d}] "
            if not isinstance(name, str) or not name.startswith(prefix) or not name[len(prefix) :]:
                raise ApplyPlanError("Planned test name does not match the required format.")
            scenario_ids = test.get("scenario_ids")
            if not isinstance(scenario_ids, list) or not all(
                isinstance(item, str) and item for item in scenario_ids
            ):
                raise ApplyPlanError("Planned test scenario IDs must be a list of strings.")
            if scenario_ids != sorted(set(scenario_ids)):
                raise ApplyPlanError("Planned test scenario IDs must be sorted and unique.")
    if not isinstance(payload.get("deferred_scenario_ids"), list):
        raise ApplyPlanError("Apply plan deferred scenario IDs must be a list.")


def _load_state(path: Path, plan_sha256: str) -> dict[str, Any]:
    if not path.exists():
        return {
            "schema_version": SCHEMA_VERSION,
            "workflow": "anvilogic_coverage",
            "plan_sha256": plan_sha256,
            "assessments": {},
            "counts": {},
        }
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ApplyPlanError(f"Could not read applied state: {path}") from exc
    if (
        not isinstance(state, dict)
        or state.get("schema_version") != SCHEMA_VERSION
        or state.get("workflow") != "anvilogic_coverage"
        or not isinstance(state.get("assessments"), dict)
    ):
        raise ApplyPlanError("Applied state has an invalid schema.")
    if state.get("plan_sha256") != plan_sha256:
        raise ApplyPlanError("Applied state belongs to a different apply plan.")
    _validate_state_records(state["assessments"])
    return state


def _validate_state_records(assessments: dict[str, Any]) -> None:
    for source_id, assessment in assessments.items():
        if (
            not isinstance(source_id, str)
            or not isinstance(assessment, dict)
            or not isinstance(assessment.get("id"), str)
            or not isinstance(assessment.get("name"), str)
            or not isinstance(assessment.get("bootstrap_verified"), bool)
            or not isinstance(assessment.get("tests"), dict)
        ):
            raise ApplyPlanError("Applied state contains an invalid assessment record.")
        for test in assessment["tests"].values():
            if (
                not isinstance(test, dict)
                or not isinstance(test.get("id"), str)
                or not isinstance(test.get("name"), str)
                or not isinstance(test.get("scenario_ids"), list)
                or not all(isinstance(item, str) for item in test["scenario_ids"])
            ):
                raise ApplyPlanError("Applied state contains an invalid test record.")


def _write_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.parent.chmod(stat.S_IRWXU)
    body = (json.dumps(state, indent=2, sort_keys=True) + "\n").encode()
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
        temporary.chmod(stat.S_IRUSR | stat.S_IWUSR)
        temporary.replace(path)
    except BaseException:
        with suppress(OSError):
            temporary.unlink(missing_ok=True)
        raise


def _verify_named_object(
    payload: Mapping[str, Any],
    *,
    expected_id: str,
    expected_name: str,
    label: str,
) -> None:
    if _related_id(payload.get("id")) != expected_id:
        raise ApplyPlanError(f"Recorded {label} lookup returned a different ID.")
    if str(payload.get("name") or "") != expected_name:
        raise ApplyPlanError(f"Recorded {label} name no longer matches the plan.")


def _required_id(payload: Mapping[str, Any], label: str) -> str:
    identifier = _related_id(payload.get("id"))
    if not identifier:
        raise ApplyPlanError(f"Create {label} response did not contain an ID.")
    return identifier


def _related_id(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, Mapping):
        return str(value.get("id") or value.get("uuid") or "").strip()
    return ""


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise ApplyPlanError(f"Could not hash apply plan: {path}") from exc
    return digest.hexdigest()
