from __future__ import annotations

import json
import stat
from pathlib import Path
from typing import Any

import pytest

from attackiq_cli.anvilogic_apply import ApplyPlanError, apply_reconciliation_plan

TEMPLATE = "00000000-0000-4000-8000-000000000100"
SCENARIO = "00000000-0000-4000-8000-000000000001"


def _plan() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "workflow": "anvilogic_coverage",
        "blank_template_id": TEMPLATE,
        "blank_template_requirement": {"tests": 0, "verify_at_apply": True},
        "allow_partial": True,
        "assessments": [
            {
                "source_scenario_id": "TS-1",
                "source_title": "Synthetic",
                "name": "[AVL] TS-1 - Synthetic",
                "status": "covered",
                "tests": [
                    {
                        "source_stage_id": "stage-1",
                        "source_order": 1,
                        "name": "[Stage 01] Initial",
                        "scenario_ids": [SCENARIO],
                        "status": "covered",
                    },
                    {
                        "source_stage_id": "stage-2",
                        "source_order": 2,
                        "name": "[Stage 02] Empty",
                        "scenario_ids": [],
                        "status": "gap",
                    },
                ],
            }
        ],
        "deferred_scenario_ids": ["TS-2"],
        "prohibited_actions": ["set_targets", "set_schedules", "run_assessment"],
        "state_file": "applied_state.json",
    }


class Backend:
    def __init__(self) -> None:
        self.template_checks = 0
        self.assessments: dict[str, dict[str, Any]] = {}
        self.tests: dict[str, dict[str, Any]] = {}
        self.memberships: dict[str, set[str]] = {}
        self.add_calls: list[tuple[str, list[str]]] = []

    def verify_blank_template(self, template_id: str) -> None:
        assert template_id == TEMPLATE
        self.template_checks += 1

    def find_assessments_exact(self, name: str) -> list[dict[str, Any]]:
        return [item for item in self.assessments.values() if item["name"] == name]

    def get_assessment(self, assessment_id: str) -> dict[str, Any]:
        return self.assessments[assessment_id]

    def create_assessment(self, template_id: str, name: str) -> dict[str, Any]:
        assert template_id == TEMPLATE
        assessment_id = "assessment-1"
        self.assessments[assessment_id] = {"id": assessment_id, "name": name}
        return self.assessments[assessment_id]

    def list_assessment_tests(self, assessment_id: str) -> list[dict[str, Any]]:
        return [item for item in self.tests.values() if item["project"] == assessment_id]

    def find_tests_exact(self, assessment_id: str, name: str) -> list[dict[str, Any]]:
        return [
            item
            for item in self.tests.values()
            if item["project"] == assessment_id and item["name"] == name
        ]

    def get_test(self, test_id: str) -> dict[str, Any]:
        return self.tests[test_id]

    def create_test(self, assessment_id: str, name: str) -> dict[str, Any]:
        test_id = f"test-{len(self.tests) + 1}"
        self.tests[test_id] = {"id": test_id, "name": name, "project": assessment_id}
        self.memberships[test_id] = set()
        return self.tests[test_id]

    def get_test_scenario_ids(self, test_id: str) -> set[str]:
        return set(self.memberships[test_id])

    def add_scenarios(self, test_id: str, scenario_ids: list[str]) -> None:
        self.add_calls.append((test_id, scenario_ids))
        self.memberships[test_id].update(scenario_ids)


def _write_plan(tmp_path: Path, plan: dict[str, Any]) -> Path:
    path = tmp_path / "apply_plan.json"
    path.write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def test_apply_creates_exact_structure_and_rerun_is_idempotent(tmp_path: Path) -> None:
    plan = _plan()
    plan_path = _write_plan(tmp_path, plan)
    state_path = tmp_path / "applied_state.json"
    backend = Backend()

    first = apply_reconciliation_plan(
        plan,
        plan_path=plan_path,
        state_path=state_path,
        backend=backend,
    )
    second = apply_reconciliation_plan(
        plan,
        plan_path=plan_path,
        state_path=state_path,
        backend=backend,
    )

    assert list(item["name"] for item in backend.assessments.values()) == [
        "[AVL] TS-1 - Synthetic"
    ]
    assert [item["name"] for item in backend.tests.values()] == [
        "[Stage 01] Initial",
        "[Stage 02] Empty",
    ]
    assert backend.add_calls == [("test-1", [SCENARIO])]
    assert first["counts"] == second["counts"] == {
        "applied_assessments": 1,
        "applied_tests": 2,
        "deferred_assessments": 1,
    }
    assert stat.S_IMODE(state_path.stat().st_mode) == 0o600


def test_apply_fails_closed_on_unrecorded_name_collision(tmp_path: Path) -> None:
    plan = _plan()
    plan_path = _write_plan(tmp_path, plan)
    backend = Backend()
    backend.assessments["foreign"] = {
        "id": "foreign",
        "name": "[AVL] TS-1 - Synthetic",
    }

    with pytest.raises(ApplyPlanError, match="collision"):
        apply_reconciliation_plan(
            plan,
            plan_path=plan_path,
            state_path=tmp_path / "applied_state.json",
            backend=backend,
        )


def test_apply_rejects_non_blank_bootstrap_behavior(tmp_path: Path) -> None:
    class BootstrapBackend(Backend):
        def list_assessment_tests(self, assessment_id: str) -> list[dict[str, Any]]:
            return [{"id": "unexpected", "name": "Bootstrap", "project": assessment_id}]

    plan = _plan()
    plan_path = _write_plan(tmp_path, plan)
    state_path = tmp_path / "applied_state.json"
    backend = BootstrapBackend()

    with pytest.raises(ApplyPlanError, match="bootstrap"):
        apply_reconciliation_plan(
            plan,
            plan_path=plan_path,
            state_path=state_path,
            backend=backend,
        )
    with pytest.raises(ApplyPlanError, match="bootstrap"):
        apply_reconciliation_plan(
            plan,
            plan_path=plan_path,
            state_path=state_path,
            backend=backend,
        )
