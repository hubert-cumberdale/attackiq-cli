from __future__ import annotations

import importlib.util
import json
from copy import deepcopy
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts/check_api_spec_request_contracts.py"
MODULE_SPEC = importlib.util.spec_from_file_location("check_api_spec_request_contracts", SCRIPT)
assert MODULE_SPEC is not None and MODULE_SPEC.loader is not None
checker = importlib.util.module_from_spec(MODULE_SPEC)
MODULE_SPEC.loader.exec_module(checker)


@pytest.fixture
def source():
    reference = {"$ref": "#/components/schemas/Shared~1Contract~0Type"}
    operation = {
        "tags": ["v1"],
        "description": "private-operation-description",
        "parameters": [{
            "in": "path", "name": "id", "required": True,
            "description": "private-parameter-description",
            "schema": {"type": "string", "format": "uuid", "example": "private-example"},
        }],
        "requestBody": {
            "required": True,
            "description": "private-body-description",
            "content": {"application/json": {
                "schema": reference,
                "example": {"name": "private-example"},
            }},
        },
        "responses": {"200": {"description": "private-response-description"}},
    }
    return {
        "info": {"description": "private-root-description"},
        "paths": {
            f"/synthetic/{number}/{{id}}": {
                "post": {**deepcopy(operation), "operationId": operation_id}
            }
            for number, operation_id in enumerate(checker.OPERATION_IDS)
        },
        "components": {"schemas": {"Shared/Contract~Type": {
            "type": "object",
            "required": ["name"],
            "additionalProperties": False,
            "description": "private-component-description",
            "x-private": "private-extension",
            "example": {"name": "private-example"},
            "properties": {
                "name": {
                    "type": "string", "minLength": 1, "maxLength": 10,
                    "example": "private-example", "default": "private-default",
                },
                "description": {"type": "string", "description": "private-field-description"},
                "child": reference,
            },
        }}},
    }


def test_projection_preserves_validation_and_local_cycles_without_private_metadata(source):
    before = deepcopy(source)
    contract = checker.request_contract(source)
    assert source == before
    assert len(contract["paths"]) == len(checker.OPERATION_IDS)
    assert set(contract["components"]["schemas"]) == {"Shared/Contract~Type"}
    schema = contract["components"]["schemas"]["Shared/Contract~Type"]
    assert schema["required"] == ["name"]
    assert schema["additionalProperties"] is False
    assert schema["properties"]["name"] == {"type": "string", "minLength": 1, "maxLength": 10}
    # A field named description is contract structure, distinct from schema prose.
    assert schema["properties"]["description"] == {"type": "string"}
    assert schema["properties"]["child"]["$ref"] == "#/components/schemas/Shared~1Contract~0Type"
    assert "private-" not in json.dumps(contract)
    operation = contract["paths"]["/synthetic/0/{id}"]["post"]
    assert "responses" not in operation
    assert operation["requestBody"]["required"] is True
    assert operation["parameters"] == [{
        "in": "path", "name": "id", "required": True,
        "schema": {"type": "string", "format": "uuid"},
    }]


@pytest.mark.parametrize("reference", ["https://private.example/schema", "#/not-a-component"])
def test_projection_rejects_references_outside_local_schema_components(source, reference):
    source["components"]["schemas"]["Shared/Contract~Type"]["properties"]["child"] = {
        "$ref": reference
    }
    with pytest.raises(ValueError, match="Only local component-schema references"):
        checker.request_contract(source)


@pytest.mark.parametrize("change", ["source", "fixture"])
def test_checker_detects_source_or_structural_fixture_drift(source, tmp_path, capsys, change):
    provider = tmp_path / "provider.yaml"
    fixture = tmp_path / "fixture.json"
    provider.write_text(json.dumps(source), encoding="utf-8")
    args = ["--provider-spec", str(provider), "--fixture", str(fixture)]
    assert checker.main([*args, "--write"]) == 0
    assert checker.main(args) == 0
    if change == "source":
        provider.write_text(json.dumps(source) + "\n", encoding="utf-8")
    else:
        payload = json.loads(fixture.read_text(encoding="utf-8"))
        payload["contract"]["paths"]["/synthetic/0/{id}"]["post"]["requestBody"][
            "required"
        ] = False
        fixture.write_text(json.dumps(payload), encoding="utf-8")
    assert checker.main(args) == 1
    output = capsys.readouterr().out
    assert "review before refreshing" in output
    assert "private-" not in output


def test_checker_reports_invalid_input_without_source_or_path_disclosure(tmp_path, capsys):
    provider = tmp_path / "private-source.yaml"
    provider.write_text("[private-content]", encoding="utf-8")
    assert checker.main(["--provider-spec", str(provider)]) == 1
    output = capsys.readouterr().out
    assert "unreadable or invalid input" in output
    assert "private-" not in output
    assert str(tmp_path) not in output
