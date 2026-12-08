"""Characterize validation using the bundle and a structural provider-schema extract.

Request payloads are synthetic. The provider extract records documented constraints, not
evidence of accepted requests at a deployed service.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

import attackiq_cli.cli as cli
import attackiq_cli.cli_call as cli_call
from attackiq_cli.config import CliConfig
from attackiq_cli.spec import SpecIndex, load_spec
from attackiq_cli.utils import validate_json_payload

UUID = "00000000-0000-4000-8000-000000000001"
SOURCE_SHA256 = "d072e3f14525df944b810f7ccebfd9a4d3721cb2c2ff5245eeaeb94d6a6c9917"
PROVIDER_SHA256 = "853546633cd4f3a1f4df8efb1c211d027332908233707af22c38d161aca00e5d"
EDR_OPERATIONS = [
    "v1_emm_edr_scan_schedules_create",
    "v1_emm_edr_scan_schedules_update",
    "v1_emm_edr_scan_schedules_partial_update",
]
METADATA_OPERATIONS = [
    "v1_unified_mitigations_create",
    "v1_unified_mitigations_partial_update",
    "v1_unified_mitigation_projects_create",
    "v1_unified_mitigation_projects_partial_update",
]
SSO_OPERATION = "v1_mssp_public_partner_sso_settings_create"
VALUES = [
    pytest.param("synthetic", id="string"),
    pytest.param(["synthetic"], id="array"),
    pytest.param(42, id="number"),
    pytest.param(True, id="boolean"),
    pytest.param(None, id="null"),
    pytest.param({}, id="object"),
]
EDR_BODY = {
    "id": UUID,
    "name": "Synthetic schedule",
    "data_source": UUID,
    "data_source_id": UUID,
    "schedule_type": "DAILY",
    "last_fired_at": None,
    "created": "2026-01-01T00:00:00Z",
    "modified": "2026-01-01T00:00:00Z",
}


@pytest.fixture(scope="module")
def validation_contracts():
    path = Path(__file__).parents[1] / "src" / "attackiq_cli" / "openapi.yaml"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == PROVIDER_SHA256
    legacy = json.loads(
        (Path(__file__).parent / "fixtures/api_spec_legacy_request_contracts.json").read_text(
            encoding="utf-8"
        )
    )
    assert legacy["source_sha256"] == SOURCE_SHA256
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/api_spec_request_contracts.json").read_text(
            encoding="utf-8"
        )
    )
    assert fixture["source_sha256"] == PROVIDER_SHA256
    return {"bundled": SpecIndex(legacy["contract"]), "provider": SpecIndex(load_spec(path))}


@pytest.fixture(params=["bundled", "provider"])
def validation_index(request, validation_contracts, monkeypatch):
    index = validation_contracts[request.param]
    monkeypatch.setattr(cli_call.SpecIndex, "from_file", lambda *_a, **_kw: index)
    monkeypatch.setattr(
        cli_call, "load_config_or_exit", lambda: CliConfig(base_url="https://api.example.com")
    )

    def unexpected_client(*_args, **_kwargs):
        pytest.fail("Validation probes must not construct an HTTP client")

    monkeypatch.setattr(cli_call, "build_client", unexpected_client)
    return request.param, index


def _invoke(index: SpecIndex, operation_id: str, body: dict[str, Any] | None):
    operation = index.get_operation(operation_id)
    args = ["call", operation_id, "--dry-run", "--auth-scheme", "none"]
    for name in index.required_parameters(operation, "path"):
        args.extend(["--param", f"{name}={UUID}"])
    if body is not None:
        args.extend(["--body", json.dumps(body)])
    return CliRunner().invoke(cli.app, args)


@pytest.mark.parametrize("operation_id", EDR_OPERATIONS)
@pytest.mark.parametrize("field", ["days_of_week", "target_asset_ids"])
@pytest.mark.parametrize("value", VALUES)
def test_edr_object_relaxation_preserves_nullable_behavior(
    validation_index, operation_id, field, value
):
    variant, index = validation_index
    result = _invoke(index, operation_id, {**EDR_BODY, field: value})
    accepted = variant == "provider" or value is None or isinstance(value, dict)
    assert result.exit_code == (0 if accepted else 2), result.output
    assert ("Dry Run" in result.output) is accepted
    if not accepted:
        assert field in result.output
        assert "expected object" in result.output


@pytest.mark.parametrize("value", VALUES)
def test_test_scenario_object_relaxation_also_accepts_previously_invalid_null(
    validation_index, value
):
    variant, index = validation_index
    result = _invoke(index, "v1_test_scenarios_partial_update", {"model_json": value})
    accepted = variant == "provider" or isinstance(value, dict)
    assert result.exit_code == (0 if accepted else 2), result.output
    assert ("Dry Run" in result.output) is accepted
    if not accepted:
        assert "model_json" in result.output
        assert "expected object" in result.output


@pytest.mark.parametrize("operation_id", METADATA_OPERATIONS)
@pytest.mark.parametrize("value", VALUES)
def test_detection_engineering_tag_bypasses_metadata_property_validation(
    validation_index, operation_id, value
):
    variant, index = validation_index
    operation = index.get_operation(operation_id)
    assert operation.tags == ["detection engineering"]
    schema = index.request_body_schema(operation)
    assert schema is not None
    prop = schema["properties"]["metadata"]
    property_errors = validate_json_payload(value, prop, index.resolve_schema)
    expected_errors = (
        variant == "bundled"
        and not isinstance(value, dict)
        and not (value is None and prop.get("nullable"))
    )
    assert bool(property_errors) is bool(expected_errors)
    # Passing a body still bypasses property and nested required-field checks for this tag.
    result = _invoke(index, operation_id, {"metadata": value})
    assert result.exit_code == 0, result.output
    assert "Dry Run" in result.output


@pytest.mark.parametrize("body", [None, {}, {"company": UUID}])
def test_sso_body_requirement_is_distinct_from_tag_bypass(validation_index, body):
    variant, index = validation_index
    operation = index.get_operation(SSO_OPERATION)
    assert operation.tags == ["mssp_public"]
    result = _invoke(index, SSO_OPERATION, body)
    accepted = variant == "provider" or body is not None
    assert result.exit_code == (0 if accepted else 2), result.output
    assert ("Dry Run" in result.output) is accepted
    if not accepted:
        assert "Request body is required" in result.output


@pytest.mark.parametrize(
    "operation_id", ["v1_unified_mitigations_create", "v1_unified_mitigation_projects_create"]
)
def test_tag_bypass_does_not_skip_required_whole_body(validation_index, operation_id):
    _, index = validation_index
    result = _invoke(index, operation_id, None)
    assert result.exit_code == 2, result.output
    assert "Request body is required" in result.output
    assert "Dry Run" not in result.output


@pytest.mark.parametrize("operation_id", EDR_OPERATIONS[:2])
def test_current_local_validation_requires_read_only_fields(validation_index, operation_id):
    _, index = validation_index
    schema = index.request_body_schema(index.get_operation(operation_id))
    assert schema is not None
    read_only_required = {
        name for name in schema["required"] if schema["properties"][name].get("readOnly")
    }
    assert read_only_required == {"created", "data_source", "id", "last_fired_at", "modified"}
    body = {name: value for name, value in EDR_BODY.items() if name not in read_only_required}
    result = _invoke(index, operation_id, body)
    assert result.exit_code == 2, result.output
    assert "missing required property" in result.output
    assert "Dry Run" not in result.output
    for name in read_only_required:
        assert name in result.output
