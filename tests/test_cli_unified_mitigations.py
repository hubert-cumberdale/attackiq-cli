from __future__ import annotations

import csv
import json
from contextlib import nullcontext
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

import attackiq_cli.cli_unified_mitigations as command
import attackiq_cli.services_unified_mitigations as svc
from attackiq_cli.cli import app
from attackiq_cli.config import CliConfig
from attackiq_cli.service_core import ServiceContext, build_auth_context
from attackiq_cli.spec import SpecIndex

FIXTURE = Path(__file__).parent / "fixtures" / "unified_mitigations.json"


@pytest.fixture
def api(monkeypatch):
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    calls = []
    config = CliConfig()
    context = ServiceContext(
        config=config,
        base_url="https://api.example.com",
        auth=build_auth_context(config, preferred_scheme="none"),
        spec=SpecIndex.from_file(Path("src/attackiq_cli/openapi.yaml")),
    )
    monkeypatch.setattr(command, "load_service_context", lambda *_a: context)
    monkeypatch.setattr(svc, "ensure_auth", lambda *_a: [])

    class Client:
        def send(self, operation, **kwargs):
            assert operation.operation_id == svc.LIST_OPERATION
            calls.append(kwargs)
            return httpx.Response(200, json=payload)

    monkeypatch.setattr(svc, "build_client", lambda *_a, **_kw: nullcontext(Client()))
    return payload, calls


def test_json_output_with_filter_forwarding(api, caplog):
    _payload, calls = api
    result = CliRunner().invoke(
        app,
        [
            "unified-mitigations",
            "list",
            "--source-type",
            "custom",
            "--severity",
            "high",
            "--stage",
            "test",
            "--is-active",
            "false",
            "--include-inactive",
            "true",
            "--include-empty-content",
            "true",
            "--page",
            "2",
            "--page-size",
            "5",
        ],
    )
    assert result.exit_code == 0, result.output
    records = json.loads(result.stdout)
    assert set(records[0]) == set(svc.SUMMARY_FIELDS)
    assert calls[0]["query_params"] == {
        "source_type": "custom",
        "severity": "high",
        "stage": "test",
        "is_active": False,
        "include_inactive": True,
        "include_empty_content": True,
        "page": 2,
        "page_size": 5,
    }
    assert "PRIVATE_FIXTURE_MARKER" not in result.output + caplog.text


def test_json_and_csv_have_identical_safe_names_and_fields(api, tmp_path):
    payload, _calls = api
    payload["results"][0]["name"] = "  =Synthetic"
    json_result = CliRunner().invoke(app, ["unified-mitigations", "list"])
    output = tmp_path / "inventory.csv"
    csv_result = CliRunner().invoke(
        app,
        [
            "unified-mitigations",
            "list",
            "--output-format",
            "csv",
            "--output",
            str(output),
        ],
    )
    assert json_result.exit_code == csv_result.exit_code == 0
    records = json.loads(json_result.stdout)
    with output.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        assert reader.fieldnames == list(svc.SUMMARY_FIELDS)
    assert rows[0]["name"] == records[0]["name"] == "'=Synthetic"
    assert "PRIVATE_FIXTURE_MARKER" not in output.read_text() + csv_result.output


@pytest.mark.parametrize("fmt", ["json", "csv"])
def test_empty_output(api, tmp_path, fmt):
    payload, _calls = api
    payload["results"] = []
    output = tmp_path / "inventory"
    result = CliRunner().invoke(
        app,
        [
            "unified-mitigations",
            "list",
            "--output-format",
            fmt,
            "--output",
            str(output),
        ],
    )
    assert result.exit_code == 0, result.output
    if fmt == "json":
        assert json.loads(output.read_text()) == []
    else:
        assert output.read_text().strip() == ",".join(svc.SUMMARY_FIELDS)


@pytest.mark.parametrize(
    "options",
    [
        ["--source-type", "unknown"],
        ["--stage", "unknown"],
        ["--severity", "unknown"],
        ["--is-active", "maybe"],
        ["--is-active", "false"],
        ["--include-inactive", "maybe"],
        ["--include-empty-content", "maybe"],
        ["--page", "0"],
        ["--page-size", "201"],
        ["--page-size", "0"],
        ["--timeout", "0"],
        ["--timeout", "nan"],
        ["--output-format", "raw"],
        ["--output-format", "csv"],
    ],
)
def test_invalid_options_fail_before_loading_config(monkeypatch, options):
    def forbidden(*_a, **_kw):
        pytest.fail("configuration must not be loaded")

    monkeypatch.setattr(command, "load_service_context", forbidden)
    result = CliRunner().invoke(app, ["unified-mitigations", "list", *options])
    assert result.exit_code == 2, result.output


def test_malformed_later_row_preserves_existing_output(api, tmp_path, caplog):
    payload, _calls = api
    payload["results"][1]["name"] = {"private": "PRIVATE_FIXTURE_MARKER"}
    output = tmp_path / "inventory.json"
    output.write_text("existing")
    result = CliRunner().invoke(
        app,
        [
            "unified-mitigations",
            "list",
            "--output",
            str(output),
        ],
    )
    assert result.exit_code == 1
    assert result.stdout == ""
    assert output.read_text() == "existing"
    assert "Invalid unified mitigation field: name." in result.output
    assert "PRIVATE_FIXTURE_MARKER" not in result.output + caplog.text


@pytest.mark.usefixtures("api")
@pytest.mark.parametrize("kind", ["status", "timeout", "connect", "json"])
def test_failures_omit_urls_bodies_and_raw_exception_text(monkeypatch, tmp_path, kind):
    request = httpx.Request("GET", "https://api.example.com/PRIVATE_FIXTURE_MARKER")

    class Client:
        def send(self, *_a, **_kw):
            if kind == "status":
                raise httpx.HTTPStatusError(
                    "PRIVATE_FIXTURE_MARKER",
                    request=request,
                    response=httpx.Response(403, request=request, text="PRIVATE_FIXTURE_MARKER"),
                )
            if kind == "timeout":
                raise httpx.ReadTimeout("PRIVATE_FIXTURE_MARKER", request=request)
            if kind == "connect":
                raise httpx.ConnectError("PRIVATE_FIXTURE_MARKER", request=request)
            return httpx.Response(200, text="PRIVATE_FIXTURE_MARKER")

    monkeypatch.setattr(svc, "build_client", lambda *_a, **_kw: nullcontext(Client()))
    output = tmp_path / "not-created" / "inventory.json"
    result = CliRunner().invoke(app, ["unified-mitigations", "list", "--output", str(output)])
    assert result.exit_code == 1, result.output
    assert "PRIVATE_FIXTURE_MARKER" not in result.output
    assert not output.parent.exists()
    if kind == "status":
        assert "403" in result.output


def test_help_has_only_list_and_no_raw_or_write_modes():
    result = CliRunner().invoke(app, ["unified-mitigations", "list", "--help"])
    assert result.exit_code == 0
    for option in ("--raw", "--apply", "--all-pages"):
        assert option not in result.output
    result = CliRunner().invoke(app, ["unified-mitigations"])
    assert result.exit_code == 2
    assert "list" in result.output
    for subcommand in ("show", "create", "import", "delete"):
        result = CliRunner().invoke(app, ["unified-mitigations", subcommand])
        assert result.exit_code == 2
