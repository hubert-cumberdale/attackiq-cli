"""Check reviewed request-schema extracts against an explicitly supplied provider file."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

from attackiq_cli.spec import SpecIndex

DEFAULT_FIXTURE = (
    Path(__file__).resolve().parents[1] / "tests/fixtures/api_spec_request_contracts.json"
)
OPERATION_IDS = (
    "v1_emm_edr_scan_schedules_create",
    "v1_emm_edr_scan_schedules_update",
    "v1_emm_edr_scan_schedules_partial_update",
    "v1_test_scenarios_partial_update",
    "v1_unified_mitigations_create",
    "v1_unified_mitigations_partial_update",
    "v1_unified_mitigation_projects_create",
    "v1_unified_mitigation_projects_partial_update",
    "v1_mssp_public_partner_sso_settings_create",
)
SCHEMA_KEYS = {
    "$ref", "type", "format", "enum", "nullable", "readOnly", "writeOnly", "required",
    "additionalProperties", "properties", "items", "oneOf", "allOf", "anyOf", "not",
    "minLength", "maxLength", "pattern", "minimum", "maximum", "exclusiveMinimum",
    "exclusiveMaximum", "minItems", "maxItems", "uniqueItems", "minProperties",
    "maxProperties", "multipleOf",
}


def schema_shape(schema: dict[str, Any]) -> dict[str, Any]:
    """Keep validation structure, excluding prose, defaults, examples, and extensions."""
    result: dict[str, Any] = {}
    for key, value in schema.items():
        if key not in SCHEMA_KEYS:
            continue
        if key == "properties":
            result[key] = {name: schema_shape(prop) for name, prop in value.items()}
        elif isinstance(value, dict):
            result[key] = schema_shape(value)
        elif key in {"oneOf", "allOf", "anyOf"}:
            result[key] = [schema_shape(entry) for entry in value]
        else:
            result[key] = value
    return result


def schema_refs(value: Any) -> set[str]:
    if isinstance(value, list):
        return set().union(*(schema_refs(entry) for entry in value))
    if not isinstance(value, dict):
        return set()
    refs = {value["$ref"]} if "$ref" in value else set()
    return refs.union(*(schema_refs(entry) for entry in value.values()))


def request_contract(source: dict[str, Any]) -> dict[str, Any]:
    index = SpecIndex(source)
    paths: dict[str, Any] = {}
    for operation_id in OPERATION_IDS:
        operation = index.get_operation(operation_id)
        body = operation.request_body
        if not isinstance(body, dict):
            raise ValueError("Expected a request-body contract.")
        request_body: dict[str, Any] = {
            "content": {
                media: {"schema": schema_shape(entry["schema"])}
                for media, entry in body["content"].items()
            },
        }
        if "required" in body:
            request_body["required"] = body["required"]
        parameters = []
        for parameter in operation.parameters:
            projected = {
                key: parameter[key]
                for key in ("in", "name", "required", "style", "explode")
                if key in parameter
            }
            if "schema" in parameter:
                projected["schema"] = schema_shape(parameter["schema"])
            parameters.append(projected)
        paths.setdefault(operation.path, {})[operation.method] = {
            "operationId": operation_id,
            "tags": operation.tags,
            "security": operation.security,
            "parameters": parameters,
            "requestBody": request_body,
        }
    components: dict[str, Any] = {}
    pending = schema_refs(paths)
    visited: set[str] = set()
    while pending:
        ref = pending.pop()
        if ref in visited:
            continue
        visited.add(ref)
        prefix = "#/components/schemas/"
        if not isinstance(ref, str) or not ref.startswith(prefix):
            raise ValueError("Only local component-schema references are supported.")
        name = ref[len(prefix):].replace("~1", "/").replace("~0", "~")
        schema = source["components"]["schemas"][name]
        components[name] = schema_shape(schema)
        pending.update(schema_refs(components[name]) - visited)
    return {"paths": paths, "components": {"schemas": components}}


def snapshot(content: bytes) -> dict[str, Any]:
    source = yaml.safe_load(content)
    if not isinstance(source, dict):
        raise ValueError("Expected a schema mapping.")
    return {
        "source_sha256": hashlib.sha256(content).hexdigest(),
        "contract": request_contract(source),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider-spec", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--write", action="store_true", help="Write a reviewed structural extract.")
    args = parser.parse_args(argv)
    try:
        projected = snapshot(args.provider_spec.expanduser().read_bytes())
        if args.write:
            args.fixture.write_text(
                json.dumps(projected, indent=2, sort_keys=True, allow_nan=False) + "\n",
                encoding="utf-8",
            )
            print("Provider request-contract extract written; review before committing.")
            return 0
        expected = json.loads(args.fixture.read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError):
        print("Provider request-contract check failed: unreadable or invalid input.")
        return 1
    if projected != expected:
        print("Provider source or request contracts differ; review before refreshing the fixture.")
        return 1
    print(
        f"Provider request contracts match the reviewed extract ({len(OPERATION_IDS)} operations)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
