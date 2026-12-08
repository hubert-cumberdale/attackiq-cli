from __future__ import annotations

import json
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

import attackiq_cli.cli as cli
import attackiq_cli.cli_build as cli_build
import attackiq_cli.services_mutations as services_mutations
from attackiq_cli.anvilogic_reconcile import ReconciliationError, build_reconciliation
from attackiq_cli.client import AttackIQClient, AuthContext
from attackiq_cli.config import CliConfig
from attackiq_cli.exporter import build_scenario_export_records
from attackiq_cli.mutation_plans import build_create_assessment_from_template_plan
from attackiq_cli.service_core import ServiceContext
from attackiq_cli.services_scenarios import ScenarioSummary
from attackiq_cli.spec import SpecIndex
from attackiq_cli.tui_preview import build_assessment_from_template_preview

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "api_spec_payloads.json"
FIXTURE: dict[str, Any] = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
TEMPLATE = "00000000-0000-4000-8000-000000000100"
BLUEPRINT = "00000000-0000-4000-8000-000000000200"


@pytest.mark.parametrize(
    "missing",
    [
        [],
        ["scenario_type"],
        ["scenario_tags"],
        ["supported_platforms"],
        ["scenario_tags", "supported_platforms", "scenario_type"],
    ],
)
def test_projection_gaps_cannot_claim_exact_reconciliation_coverage(missing):
    scenario = deepcopy(FIXTURE["scenario"])
    for field in missing:
        del scenario[field]
    result = build_reconciliation(
        FIXTURE["source_scenarios"],
        [scenario],
        blank_template_id=TEMPLATE,
        allow_partial=True,
    )
    row = result["crosswalk"][0]
    summary = result["coverage_summary"]["counts"]
    if any(field in missing for field in ["scenario_tags", "supported_platforms"]):
        assert row["status"] == "gap"
        assert row["matching_scenario_ids"] == []
        assert summary["covered_rows"] == 0
        with pytest.raises(ReconciliationError, match="unresolved mappings"):
            build_reconciliation(
                FIXTURE["source_scenarios"],
                [scenario],
                blank_template_id=TEMPLATE,
                allow_partial=False,
            )
    else:
        assert row["status"] == "covered"
        assert row["matching_scenario_ids"] == [scenario["id"]]
        assert summary["covered_rows"] == 1


@pytest.mark.parametrize("missing", [False, True])
def test_exports_preserve_present_fields_and_leave_missing_fields_unasserted(missing):
    scenario = deepcopy(FIXTURE["scenario"])
    if missing:
        for field in ["scenario_type", "scenario_tags", "supported_platforms"]:
            del scenario[field]
    record = build_scenario_export_records([scenario])[0]
    summary = ScenarioSummary.from_payload(scenario)
    assert record["id"] == scenario["id"]
    assert record["description"] == scenario["description"]
    assert record["failure_criteria"] == "Synthetic failure"
    if missing:
        assert record["scenario_type"] is None
        assert record["scenario_tags"] == ""
        assert record["supported_platform"] == ""
        assert summary.scenario_type is None
    else:
        assert record["scenario_type"] == "Synthetic"
        assert record["scenario_tags"] == "T1059.001"
        assert record["supported_platform"] == "Windows>=0"
        assert summary.scenario_type == "Synthetic"


@pytest.mark.parametrize("description", [None, [], 42, "[]", "not-json"])
def test_null_and_non_object_descriptions_do_not_invent_export_values(description):
    scenario = {**FIXTURE["scenario"], "description_json": description}
    record = build_scenario_export_records([scenario])[0]
    for key in ["failure_criteria", "prerequisites", "prevention_criteria"]:
        assert record[key] == ""
    assert record["scenario_tags"] == "T1059.001"


@pytest.mark.parametrize("encoded", [False, True])
def test_object_and_encoded_object_description_fields_are_preserved(encoded):
    description = {
        "failure_criteria": "Failure",
        "prerequisites": "Setup",
        "prevention_criteria": "Prevention",
    }
    scenario = {
        **FIXTURE["scenario"],
        "description_json": json.dumps(description) if encoded else description,
    }
    record = build_scenario_export_records([scenario])[0]
    assert {key: record[key] for key in description} == description


@pytest.mark.parametrize("contract", ["bundled", "candidate"])
@pytest.mark.parametrize("blueprint", [None, BLUEPRINT])
def test_template_cli_plan_service_and_tui_preserve_blueprint_policy(
    monkeypatch,
    contract,
    blueprint,
):
    index = SpecIndex(FIXTURE["template_contracts"][contract])
    expected = {"template": TEMPLATE, "project_name": "Synthetic assessment"}
    if blueprint is not None:
        expected["blueprint"] = blueprint
    monkeypatch.setattr(cli_build.SpecIndex, "from_file", lambda *_a, **_kw: index)
    args = [
        "build",
        "assessment",
        "from-template",
        "--template-id",
        TEMPLATE,
        "--name",
        "Synthetic assessment",
        "--strict-spec",
    ]
    if blueprint is not None:
        args.extend(["--blueprint-id", blueprint])
    result = CliRunner().invoke(cli.app, args)
    if contract == "candidate" and blueprint is not None:
        assert result.exit_code == 2, result.output
        assert "Blueprint-based template creation is unsupported" in result.output
        with pytest.raises(ValueError, match="Blueprint-based template creation is unsupported"):
            build_create_assessment_from_template_plan(
                index, template_id=TEMPLATE, project_name="Synthetic assessment",
                blueprint_id=blueprint,
            )
        with pytest.raises(ValueError, match="Blueprint-based template creation is unsupported"):
            build_assessment_from_template_preview(
                index, template_id=TEMPLATE, name="Synthetic assessment", blueprint_id=blueprint
            )
        context = ServiceContext(
            config=CliConfig(), base_url="https://api.example.com",
            auth=AuthContext(account_token=None, jwt=None), spec=index,
        )
        monkeypatch.setattr(
            services_mutations, "build_client", lambda *_a, **_kw: pytest.fail("No client allowed")
        )
        with pytest.raises(ValueError, match="Blueprint-based template creation is unsupported"):
            services_mutations.create_assessment_from_template(
                context, template_id=TEMPLATE, project_name="Synthetic assessment",
                blueprint_id=blueprint, insecure=False, timeout=None,
            )
        return
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == expected

    plan = build_create_assessment_from_template_plan(
        index,
        template_id=TEMPLATE,
        project_name="Synthetic assessment",
        blueprint_id=blueprint,
    )
    assert plan.json_body == expected
    preview = build_assessment_from_template_preview(
        index,
        template_id=TEMPLATE,
        name="Synthetic assessment",
        blueprint_id=blueprint or "",
    )
    assert preview.json_body_summary == expected
    assert preview.request_status == "No request sent"
    # The candidate omits the property but does not prohibit additional properties.
    # Strict local validation passing is not evidence that a server accepts blueprint.
    operation = index.get_operation("v1_assessments_project_from_template_create")
    schema = index.request_body_schema(operation) or {}
    assert ("blueprint" in schema["properties"]) is (contract == "bundled")
    assert schema.get("additionalProperties", True) is True

    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.method == "POST"
        assert request.url.path == "/v1/assessments/project_from_template"
        assert json.loads(request.content) == expected
        return httpx.Response(200, json={"id": "synthetic-assessment"})

    auth = AuthContext(account_token=None, jwt=None)
    context = ServiceContext(
        config=CliConfig(),
        base_url="https://api.example.com",
        auth=auth,
        spec=index,
    )
    with httpx.Client(transport=httpx.MockTransport(respond)) as http_client:
        mock_client = AttackIQClient(context.base_url, auth, client=http_client)
        monkeypatch.setattr(
            services_mutations,
            "build_client",
            lambda *_a, **_kw: nullcontext(mock_client),
        )
        payload = services_mutations.create_assessment_from_template(
            context,
            template_id=TEMPLATE,
            project_name="Synthetic assessment",
            blueprint_id=blueprint,
            insecure=False,
            timeout=None,
        )
    assert payload == {"id": "synthetic-assessment"}
    assert len(requests) == 1
