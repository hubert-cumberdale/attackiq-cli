from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import click
import httpx
import pytest
from typer.testing import CliRunner

from attackiq_cli import (
    cli,
    cli_assets,
    cli_blueprints,
    cli_platform_api,
    services_assets,
    services_blueprints,
)
from attackiq_cli.client import AttackIQClient, AuthContext
from attackiq_cli.config import CliConfig
from attackiq_cli.service_core import ServiceContext
from attackiq_cli.spec import SpecIndex, require_operation_binding
from attackiq_cli.tui_provider import TuiDataProvider, TuiOptions


@pytest.fixture
def contracts() -> dict[str, Any]:
    path = Path(__file__).parent / "fixtures" / "api_spec_bindings.json"
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return payload


def context(spec: dict[str, Any]) -> ServiceContext:
    return ServiceContext(
        config=CliConfig(base_url="https://api.example.com"),
        base_url="https://api.example.com",
        auth=AuthContext(account_token=None, jwt=None),
        spec=SpecIndex(spec),
    )


def provider(spec: dict[str, Any]) -> TuiDataProvider:
    return TuiDataProvider(
        context(spec),
        TuiOptions(
            page_size=1,
            order_by=None,
            search=None,
            tag=None,
            filter_debounce=0.1,
            insecure=False,
            insecure_source="config",
            timeout=None,
            timeout_source="config",
        ),
    )


@pytest.fixture
def requests(monkeypatch):
    captured: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        assert request.method == "GET"
        if request.url.path == "/v1/assets/asset-1":
            return httpx.Response(200, json={"id": "asset-1", "hostname": "example-host"})
        if request.url.path == "/v1/assets":
            page = int(request.url.params.get("page", "1"))
            return httpx.Response(
                200,
                json={
                    "results": [{"id": f"asset-{page}"}],
                    "next": "https://api.example.com/v1/assets?page=2" if page == 1 else None,
                },
            )
        assert request.url.path == "/v1/blueprints"
        return httpx.Response(200, json={"results": [{"id": "blueprint-1"}], "next": None})

    with httpx.Client(transport=httpx.MockTransport(respond)) as http_client:
        def build_mock_client(base_url, _config, auth, **_kwargs):
            return AttackIQClient(base_url, auth, client=http_client)

        monkeypatch.setattr(services_assets, "build_client", build_mock_client)
        monkeypatch.setattr(services_blueprints, "build_client", build_mock_client)
        yield captured


@pytest.mark.parametrize("case", ["method", "path", "missing-path-input", "optional-path-input"])
def test_binding_rejects_wrong_method_route_and_required_path_inputs(contracts, case):
    spec = deepcopy(contracts["bundled"])
    detail = spec["paths"]["/v1/assets/{id}"]
    if case == "method":
        detail["post"] = detail.pop("get")
    elif case == "path":
        spec["paths"]["/v2/assets/{id}"] = spec["paths"].pop("/v1/assets/{id}")
    elif case == "missing-path-input":
        detail["get"]["parameters"] = []
    else:
        detail["get"]["parameters"][0]["required"] = False
    with pytest.raises(ValueError, match="Unsupported API schema.*v1_assets_retrieve"):
        require_operation_binding(
            SpecIndex(spec), "v1_assets_retrieve", method="GET", path="/v1/assets/{id}"
        )


@pytest.mark.parametrize("name", [["private-path-name"], {"private-path-name": "value"}, 42, True])
@pytest.mark.parametrize("surface", ["binding", "service", "cli"])
def test_malformed_path_names_fail_safely_before_http(
    contracts, requests, monkeypatch, name, surface
):
    spec = deepcopy(contracts["bundled"])
    spec["paths"]["/v1/assets/{id}"]["get"]["parameters"][0]["name"] = name
    index = SpecIndex(spec)
    if surface == "cli":
        monkeypatch.setattr(cli_assets.SpecIndex, "from_file", lambda *_a, **_kw: index)
        monkeypatch.setattr(
            cli_assets, "load_config_or_exit",
            lambda: CliConfig(base_url="https://api.example.com"),
        )
        result = CliRunner().invoke(cli.app, ["assets", "show", "asset-1"])
        assert result.exit_code == 1, result.output
        message = result.output
        assert "Traceback" not in message
    else:
        with pytest.raises(ValueError) as error:
            if surface == "binding":
                require_operation_binding(
                    index, "v1_assets_retrieve", method="GET", path="/v1/assets/{id}"
                )
            else:
                services_assets.fetch_asset_detail(
                    context(spec), asset_id="asset-1", insecure=False, timeout=None
                )
        message = str(error.value)
    assert "Unsupported API schema" in message
    assert "private-path-name" not in message
    assert requests == []


@pytest.mark.parametrize("route", ["/v1/assets", "/other-assets"])
def test_duplicate_ids_cannot_overwrite_an_operation(contracts, route):
    spec = deepcopy(contracts["bundled"])
    spec["paths"].setdefault(route, {})["post"] = {"operationId": "v1_assets_list"}
    with pytest.raises(ValueError, match="Duplicate operation ID"):
        SpecIndex(spec)


@pytest.mark.parametrize("contract_name", ["bundled", "candidate"])
@pytest.mark.parametrize("surface", ["list", "page", "detail", "tui-page", "tui-detail"])
def test_asset_reads_use_distinct_routes_or_fail_before_http(
    contracts, requests, contract_name, surface,
):
    service_context = context(contracts[contract_name])
    tui = provider(contracts[contract_name])

    def read():
        if surface == "list":
            return services_assets.list_assets(
                service_context, page=None, page_size=1, query_params=None,
                insecure=False, timeout=None, check_auth=False,
            )
        if surface == "page":
            return services_assets.fetch_assets_page(
                service_context, page=2, page_size=1, query_params=None,
                insecure=False, timeout=None,
            )
        if surface == "detail":
            return services_assets.fetch_asset_detail(
                service_context, asset_id="asset-1", insecure=False, timeout=None,
            )
        if surface == "tui-page":
            return tui.fetch_assets_page(page=2, page_size=1)
        return tui.fetch_asset_detail(asset_id="asset-1")

    if contract_name == "candidate" and not surface.endswith("detail"):
        with pytest.raises(ValueError, match="Unsupported API schema"):
            read()
        assert requests == []
        return

    result = read()
    if surface.endswith("detail"):
        assert result == {"id": "asset-1", "hostname": "example-host"}
        assert [r.url.path for r in requests] == ["/v1/assets/asset-1"]
    elif surface == "list":
        assert result == [{"id": "asset-1"}, {"id": "asset-2"}]
        assert [r.url.path for r in requests] == ["/v1/assets", "/v1/assets"]
        assert [r.url.params["page"] for r in requests] == ["1", "2"]
    else:
        assert result == ([{"id": "asset-2"}], False)
        assert [r.url.path for r in requests] == ["/v1/assets"]
        assert requests[0].url.params["page"] == "2"


@pytest.mark.parametrize("check_auth", [True, False])
def test_candidate_blocks_platform_backend_before_adapter_creation(
    contracts, monkeypatch, check_auth,
):
    def unexpected_adapter(*_args, **_kwargs):
        pytest.fail("Platform API adapter must not be created for an unsupported binding")

    monkeypatch.setattr(services_assets, "create_platform_api_adapter", unexpected_adapter)
    with pytest.raises(ValueError, match="Unsupported API schema.*v1_assets_list"):
        services_assets.list_assets(
            context(contracts["candidate"]), page=1, page_size=1, query_params=None,
            insecure=False, timeout=None, check_auth=check_auth, api_backend="platform-api",
        )


@pytest.mark.parametrize("contract_name", ["bundled", "candidate", "blueprints_restored"])
@pytest.mark.parametrize("page", [None, 1])
def test_blueprints_require_an_explicit_supported_binding(contracts, requests, contract_name, page):
    def read():
        return services_blueprints.list_blueprints(
            context(contracts[contract_name]), page=page, page_size=1,
            filters=services_blueprints.BlueprintFilters(), insecure=False, timeout=None,
            check_auth=False,
        )

    if contract_name == "candidate":
        with pytest.raises(ValueError, match="Unsupported API schema.*v1_blueprints_list"):
            read()
        assert requests == []
    else:
        assert read() == [{"id": "blueprint-1"}]
        assert [r.url.path for r in requests] == ["/v1/blueprints"]


@pytest.mark.parametrize("contract_name", ["bundled", "candidate"])
@pytest.mark.parametrize("command", ["asset-list", "asset-detail", "blueprint-list"])
def test_cli_uses_guarded_bindings_with_actionable_errors(
    contracts, requests, monkeypatch, tmp_path, contract_name, command,
):
    for module in [cli_assets, cli_blueprints, cli_platform_api]:
        monkeypatch.setattr(
            module, "load_config_or_exit", lambda: CliConfig(base_url="https://api.example.com")
        )
    monkeypatch.setenv("ATTACKIQ_SPEC_CACHE_DISABLE", "1")
    spec_path = tmp_path / "synthetic-spec.json"
    spec_path.write_text(json.dumps(contracts[contract_name]), encoding="utf-8")
    commands = {
        "asset-list": ["assets", "list", "--page", "2", "--page-size", "1"],
        "asset-detail": ["assets", "show", "asset-1"],
        "blueprint-list": ["blueprints", "list", "--page", "1"],
    }
    result = CliRunner().invoke(cli.app, ["--spec-path", str(spec_path), *commands[command]])
    if contract_name == "candidate" and command != "asset-detail":
        assert result.exit_code == 1
        assert "Unsupported API schema" in result.output
        assert "--spec-path" in result.output
        assert "Traceback" not in result.output
        assert requests == []
    else:
        assert result.exit_code == 0, result.output
        expected = {
            "asset-list": "/v1/assets",
            "asset-detail": "/v1/assets/asset-1",
            "blueprint-list": "/v1/blueprints",
        }
        assert [r.url.path for r in requests] == [expected[command]]


@pytest.mark.parametrize("command", [
    ["assets", "list", "--api-backend", "platform-api"],
    ["platform-api", "parity", "assets"],
])
def test_candidate_cli_blocks_platform_paths_before_service_calls(
    contracts, requests, monkeypatch, tmp_path, command,
):
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("FORCE_COLOR", "1")
    for module in [cli_assets, cli_platform_api]:
        monkeypatch.setattr(
            module, "load_config_or_exit", lambda: CliConfig(base_url="https://api.example.com")
        )
        monkeypatch.setattr(
            module, "svc_list_assets", lambda *_a, **_kw: pytest.fail("service must not run")
        )
    monkeypatch.setenv("ATTACKIQ_SPEC_CACHE_DISABLE", "1")
    spec_path = tmp_path / "synthetic-spec.json"
    spec_path.write_text(json.dumps(contracts["candidate"]), encoding="utf-8")
    result = CliRunner().invoke(cli.app, ["--spec-path", str(spec_path), *command])
    assert result.exit_code != 0
    output = click.unstyle(result.output)
    assert "Unsupported API schema" in output
    assert "--spec-path" in output
    assert requests == []
