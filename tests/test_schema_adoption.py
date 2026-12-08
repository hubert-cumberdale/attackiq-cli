from __future__ import annotations

import hashlib
import io
import json
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

from attackiq_cli import cli, cli_assets, cli_blueprints, cli_call, cli_export, services_assets
from attackiq_cli.anvilogic_apply import AttackIQApplyBackend
from attackiq_cli.client import AttackIQClient, AuthContext
from attackiq_cli.config import CliConfig
from attackiq_cli.mutation_plans import build_create_assessment_from_template_plan
from attackiq_cli.service_core import ServiceContext
from attackiq_cli.spec import SpecIndex, load_spec

PROVIDER_SHA256 = "853546633cd4f3a1f4df8efb1c211d027332908233707af22c38d161aca00e5d"


@pytest.fixture(scope="module")
def adopted_index():
    path = Path(__file__).parents[1] / "src/attackiq_cli/openapi.yaml"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == PROVIDER_SHA256
    index = SpecIndex(load_spec(path))
    assert len(index.operations) == 222
    return index


@pytest.fixture
def context(adopted_index):
    return ServiceContext(
        config=CliConfig(base_url="https://api.example.com"),
        base_url="https://api.example.com",
        auth=AuthContext(account_token=None, jwt=None, preferred_scheme="none"),
        spec=adopted_index,
    )


def test_adopted_asset_detail_uses_only_the_documented_detail_route(context, monkeypatch):
    requests: list[httpx.Request] = []

    def respond(request):
        requests.append(request)
        return httpx.Response(200, json={"id": "asset-1", "hostname": "synthetic-host"})

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        client = AttackIQClient(context.base_url, context.auth, client=transport)
        monkeypatch.setattr(services_assets, "build_client", lambda *_a, **_k: nullcontext(client))
        assert services_assets.fetch_asset_detail(
            context, asset_id="asset-1", insecure=False, timeout=None
        )["id"] == "asset-1"
    assert len(requests) == 1
    assert requests[0].url.path == "/v1/assets/asset-1"


@pytest.mark.parametrize("command", [["assets", "list"], ["blueprints", "list"]])
def test_unavailable_inventory_commands_fail_locally_without_output(
    adopted_index, monkeypatch, tmp_path, command
):
    for module in (cli_assets, cli_blueprints):
        monkeypatch.setattr(module.SpecIndex, "from_file", lambda *_a, **_k: adopted_index)
        monkeypatch.setattr(
            module, "load_config_or_exit", lambda: CliConfig(base_url="https://api.example.com")
        )
    output = tmp_path / "existing.json"
    output.write_text("existing", encoding="utf-8")
    result = CliRunner().invoke(cli.app, [*command, "--output", str(output)])
    assert result.exit_code == 1, result.output
    assert "Unsupported API schema" in result.output
    assert output.read_text() == "existing"


def test_every_omitted_filter_is_rejected_by_transport_before_client_creation(context):
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/api_spec_omitted_queries.json").read_text()
    )
    client = AttackIQClient(
        context.base_url, context.auth,
        client_factory=lambda: pytest.fail("An unsupported query must not construct a client"),
    )
    count = 0
    for group in fixture["operations"]:
        operation = context.spec.get_operation(group["candidate"]["operationId"])
        for name in group["omitted_queries"]:
            with pytest.raises(ValueError, match="Unsupported query filters") as error:
                client.send(
                    operation, path_params={}, query_params={name: "private-value"}, headers={}
                )
            assert "private-value" not in str(error.value)
            count += 1
    assert count == 91


def test_adopted_detail_does_not_treat_zero_query_declarations_as_unrestricted(context):
    operation = context.spec.get_operation("v1_assets_retrieve_2")
    assert operation.query_names == frozenset()
    client = AttackIQClient(
        context.base_url, context.auth, client_factory=lambda: pytest.fail("No client allowed")
    )
    with pytest.raises(ValueError, match="Unsupported query filters"):
        client.send(
            operation, path_params={"id": "asset-1"},
            query_params={"undeclared": "private-value"}, headers={},
        )


@pytest.mark.parametrize("resource", ["scenarios", "templates"])
@pytest.mark.parametrize("response_shape", ["provider", "no-body", "no-schema", "opaque-schema"])
def test_metadata_csv_exports_fail_before_client_and_preserve_destination(
    adopted_index, monkeypatch, tmp_path, resource, response_shape
):
    index = adopted_index
    if response_shape != "provider":
        source = deepcopy(adopted_index._spec)
        path = "/v1/scenarios" if resource == "scenarios" else "/v1/scenarios/{id}"
        response: dict[str, Any] = {"description": "Synthetic unavailable response contract"}
        if response_shape != "no-body":
            response["content"] = {"application/json": {}}
            if response_shape == "opaque-schema":
                response["content"]["application/json"]["schema"] = {}
        source["paths"][path]["get"]["responses"] = {"200": response}
        index = SpecIndex(source)
    monkeypatch.setattr(cli_export.SpecIndex, "from_file", lambda *_a, **_k: index)
    monkeypatch.setattr(
        cli_export, "load_config_or_exit", lambda: CliConfig(base_url="https://api.example.com")
    )
    monkeypatch.setattr(cli_export, "ensure_auth", lambda *_a, **_k: [])
    monkeypatch.setattr(
        cli_export, "build_client", lambda *_a, **_k: pytest.fail("No client allowed")
    )
    output = tmp_path / "existing.csv"
    output.write_text("existing", encoding="utf-8")
    result = CliRunner().invoke(cli.app, ["export", resource, "--output", str(output)])
    assert result.exit_code == 2, result.output
    assert "Scenario metadata export is unsupported" in result.output
    assert output.read_text() == "existing"


@pytest.mark.parametrize("body_shape", ["no-body", "no-schema", "opaque-schema"])
def test_full_schema_without_declared_body_fields_cannot_enable_blueprint_plans(
    adopted_index, body_shape
):
    source = deepcopy(adopted_index._spec)
    operation = source["paths"]["/v1/assessments/project_from_template"]["post"]
    if body_shape == "no-body":
        operation.pop("requestBody")
    else:
        operation["requestBody"] = {"content": {"application/json": {}}}
        if body_shape == "opaque-schema":
            operation["requestBody"]["content"]["application/json"]["schema"] = {}
    with pytest.raises(
        ValueError, match="Blueprint-based template creation is unsupported"
    ) as error:
        build_create_assessment_from_template_plan(
            SpecIndex(source), template_id="synthetic-template", project_name="Synthetic plan",
            blueprint_id="private-blueprint",
        )
    assert "private-blueprint" not in str(error.value)


@pytest.mark.parametrize("mode", ["json", "form", "file"])
@pytest.mark.parametrize("dry_run", [False, True])
def test_generic_template_calls_cannot_bypass_blueprint_policy_with_form_fields(
    adopted_index, monkeypatch, tmp_path, mode, dry_run
):
    monkeypatch.setattr(cli_call.SpecIndex, "from_file", lambda *_a, **_k: adopted_index)
    monkeypatch.setattr(
        cli_call, "load_config_or_exit", lambda: CliConfig(base_url="https://api.example.com")
    )
    monkeypatch.setattr(
        cli_call, "build_client", lambda *_a, **_k: pytest.fail("No client allowed")
    )
    args = ["call", "v1_assessments_project_from_template_create", "--auth-scheme", "none"]
    template = "00000000-0000-4000-8000-000000000001"
    handles = []
    if mode == "json":
        args.extend(["--body", json.dumps({"template": template, "blueprint": "private-value"})])
    else:
        args.extend(["--form", f"template={template}"])
        if mode == "form":
            args.extend(["--form", "blueprint=private-value"])
        else:
            source = tmp_path / "synthetic-field.txt"
            source.write_text("private-value", encoding="utf-8")
            original = cli_call.parse_form_files

            def track_handles(items):
                files, opened = original(items)
                handles.extend(opened)
                return files, opened

            monkeypatch.setattr(cli_call, "parse_form_files", track_handles)
            args.extend(["--form-file", f"blueprint={source}"])
    if dry_run:
        args.append("--dry-run")
    result = CliRunner().invoke(cli.app, args)
    assert result.exit_code == 2, result.output
    assert "Blueprint-based template creation is unsupported" in result.output
    assert "private-value" not in result.output
    assert all(handle.closed for handle in handles)


@pytest.mark.parametrize("mode", ["form", "mapping", "file"])
def test_transport_rejects_blueprint_form_fields_before_client_creation(context, mode):
    client = AttackIQClient(
        context.base_url, context.auth, client_factory=lambda: pytest.fail("No client allowed")
    )
    operation = context.spec.get_operation("v1_assessments_project_from_template_create")
    data_body: Any = None
    if mode == "form":
        data_body = {"blueprint": "private-value"}
    elif mode == "mapping":
        data_body = httpx.QueryParams({"blueprint": "private-value"})
    with (
        io.BytesIO(b"private-value") as handle,
        pytest.raises(ValueError, match="Blueprint-based template creation is unsupported"),
    ):
        client.send(
            operation, path_params={}, query_params={}, headers={},
            data_body=data_body,
            files=[("blueprint", ("synthetic.txt", handle, None))] if mode == "file" else None,
        )


def test_reconciliation_apply_rejects_unavailable_membership_filter_before_work(context):
    with pytest.raises(ValueError, match="Unsupported query filters"):
        AttackIQApplyBackend(context, insecure=False, timeout=None)
