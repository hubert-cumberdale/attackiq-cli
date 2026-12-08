from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import click
import pytest
import typer
from typer.testing import CliRunner

import attackiq_cli.cli as cli
import attackiq_cli.cli_call as cli_call
from attackiq_cli.cli_call import coerce_params, segregate_params
from attackiq_cli.config import CliConfig
from attackiq_cli.spec import SpecIndex, load_spec

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "api_spec_omitted_queries.json"
FIXTURE: dict[str, Any] = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
CASES = [
    pytest.param(group, name, id=f"{group['path']}:{name}")
    for group in FIXTURE["operations"]
    for name in group["omitted_queries"]
]
UUID = "00000000-0000-4000-8000-000000000001"


def _index(group: dict[str, Any], side: str) -> SpecIndex:
    return SpecIndex({"paths": {group["path"]: {group["method"]: group[side]}}})


def _input(schema: dict[str, Any]) -> tuple[str, Any]:
    kind = schema.get("type")
    if kind == "array":
        raw, value = _input(schema["items"])
        return f"{raw},{raw}", [value, value]
    if kind == "boolean":
        return "false", False
    if kind == "integer":
        value = schema.get("enum", [2])[0]
        return str(value), value
    if kind == "number":
        return "1.25", 1.25
    value = schema.get("enum", [UUID if schema.get("format") == "uuid" else "synthetic"])[0]
    if schema.get("format") == "date-time":
        value = "2026-01-01T00:00:00Z"
    return str(value), value


def _unexpected_client(*_args, **_kwargs):
    pytest.fail("The offline regression must not construct an HTTP client")


def test_inventory_covers_all_91_omissions_and_matches_adopted_source():
    bundled_path = Path(__file__).parents[1] / "src" / "attackiq_cli" / "openapi.yaml"
    digest = hashlib.sha256(bundled_path.read_bytes()).hexdigest()
    assert digest == FIXTURE["source_sha256"]["candidate"]
    bundled = SpecIndex(load_spec(bundled_path))
    assert len(FIXTURE["operations"]) == 11
    assert len(CASES) == 91
    for group in FIXTURE["operations"]:
        old = {p["name"] for p in group["bundled"]["parameters"]}
        new = {p["name"] for p in group["candidate"]["parameters"]}
        assert set(group["omitted_queries"]) == old - new
        assert new  # All actual omissions encounter call's nonempty query-name allowlist.
        real_operation = bundled.get_operation(group["candidate"]["operationId"])
        assert set(bundled.parameter_names(real_operation, "query")) == new
        for parameter in group["candidate"]["parameters"]:
            assert (
                bundled.parameter_schema(real_operation, "query", parameter["name"])
                == (parameter["schema"])
            )


@pytest.mark.parametrize("group,name", CASES)
def test_each_omitted_query_is_typed_in_bundle_and_rejected_by_candidate(group, name):
    before = _index(group, "bundled")
    operation = before.get_operation(group["bundled"]["operationId"])
    schema = before.parameter_schema(operation, "query", name)
    assert schema is not None
    raw, expected = _input(schema)
    path, query = segregate_params(before, operation, {name: raw})
    assert path == {}
    coerced = coerce_params(before, operation, query, "query")
    assert coerced == {name: expected}
    assert type(coerced[name]) is type(expected)

    after = _index(group, "candidate")
    operation = after.get_operation(group["candidate"]["operationId"])
    assert after.parameter_schema(operation, "query", name) is None
    with pytest.raises(typer.BadParameter, match=f"Parameter '{name}' is not defined"):
        segregate_params(after, operation, {name: raw})


@pytest.mark.parametrize("group,name", CASES)
def test_each_omission_has_controlled_cli_error_without_http(group, name, monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("FORCE_COLOR", "1")
    monkeypatch.setattr(cli_call, "load_config_or_exit", lambda: CliConfig())
    monkeypatch.setattr(cli_call, "resolve_base_url", lambda *_a: "https://api.example.com")
    monkeypatch.setattr(cli_call, "build_client", _unexpected_client)
    for side in ["bundled", "candidate"]:
        index = _index(group, side)
        operation = index.get_operation(group[side]["operationId"])
        monkeypatch.setattr(
            cli_call.SpecIndex,
            "from_file",
            lambda *_a, _index_value=index, **_kw: _index_value,
        )
        old = _index(group, "bundled")
        old_operation = old.get_operation(group["bundled"]["operationId"])
        raw, _ = _input(old.parameter_schema(old_operation, "query", name) or {})
        args = ["call", operation.operation_id, "--param", f"{name}={raw}"]
        for required in index.required_parameters(operation, "query"):
            if required != name:
                value, _ = _input(index.parameter_schema(operation, "query", required) or {})
                if required == "assessment_results":
                    value = "true"
                args.extend(["--param", f"{required}={value}"])
        if side == "bundled":
            args.extend(["--auth-scheme", "none", "--dry-run"])
        # The candidate is exercised without --dry-run: rejection itself must stop HTTP.
        result = CliRunner().invoke(cli.app, args)
        if side == "bundled":
            assert result.exit_code == 0, result.output
            assert "Dry Run" in result.output
        else:
            assert result.exit_code == 2
            output = " ".join(click.unstyle(result.output).replace("\u2502", " ").split())
            assert f"Parameter '{name}' is not defined for this operation." in output
            assert "Traceback" not in result.output


@pytest.mark.parametrize(
    "kind,raw",
    [("integer", "invalid"), ("number", "invalid"), ("boolean", "invalid"), ("array", "[invalid")],
)
def test_omitted_query_types_still_reject_malformed_bundled_inputs(kind, raw):
    checked = 0
    for group in FIXTURE["operations"]:
        index = _index(group, "bundled")
        operation = index.get_operation(group["bundled"]["operationId"])
        for name in group["omitted_queries"]:
            schema = index.parameter_schema(operation, "query", name) or {}
            if schema.get("type") != kind:
                continue
            with pytest.raises(ValueError, match="Invalid value for query parameter"):
                coerce_params(index, operation, {name: raw}, "query")
            checked += 1
    assert checked > 0


@pytest.mark.parametrize("has_declared_query", [True, False])
def test_zero_query_name_fallback_is_distinct_from_real_omissions(has_declared_query):
    group = deepcopy(FIXTURE["operations"][0])
    group["candidate"]["parameters"] = (
        [{"name": "page", "in": "query", "schema": {"type": "integer"}}]
        if has_declared_query
        else []
    )
    index = _index(group, "candidate")
    operation = index.get_operation(group["candidate"]["operationId"])
    if has_declared_query:
        with pytest.raises(typer.BadParameter, match="not defined"):
            segregate_params(index, operation, {"unlisted": "false"})
    else:
        path, query = segregate_params(index, operation, {"unlisted": "false"})
        assert path == {}
        assert coerce_params(index, operation, query, "query") == {"unlisted": "false"}
