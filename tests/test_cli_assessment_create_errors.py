from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

import attackiq_cli.cli as cli
import attackiq_cli.cli_assessments as cli_assessments
import attackiq_cli.services_mutations as services_mutations
from attackiq_cli.client import AttackIQClient, AuthContext
from attackiq_cli.config import CliConfig

SCENARIO_ID = "00000000-0000-0000-0000-000000000000"
TEMPLATE_ID = "d09d29ba-eed8-4212-bff2-4d1ee11ed80c"
PROJECT_ID = "ef900dfe-1bb9-475d-944a-07ffaeb26ad4"


@pytest.fixture
def mutation_transport(monkeypatch):
    monkeypatch.setattr(cli_assessments, "load_config_or_exit", lambda: CliConfig())
    monkeypatch.setattr(
        cli_assessments, "resolve_base_url", lambda *_args: "https://api.example.test"
    )
    monkeypatch.setattr(
        cli_assessments,
        "build_auth_context",
        lambda *_args, **_kwargs: AuthContext(account_token="placeholder-token", jwt=None),
    )

    def install(status_code: int, payload: dict[str, Any]) -> list[httpx.Request]:
        requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(status_code, json=payload)

        def build_client(
            base_url: str,
            config: CliConfig,
            auth: AuthContext,
            *,
            insecure: bool,
            timeout: float | None,
        ) -> AttackIQClient:
            return AttackIQClient(
                base_url,
                auth,
                verify_tls=config.verify_tls and not insecure,
                timeout=timeout or config.timeout,
                client_factory=lambda: httpx.Client(transport=httpx.MockTransport(handler)),
            )

        monkeypatch.setattr(services_mutations, "build_client", build_client)
        return requests

    return install


@pytest.mark.parametrize("status_code", [401, 403, 404, 500])
@pytest.mark.parametrize("from_template", [False, True])
def test_create_http_error_guidance_is_route_specific_and_never_falls_back(
    tmp_path: Path, mutation_transport, status_code: int, from_template: bool
) -> None:
    requests = mutation_transport(status_code, {"detail": "private-response-marker"})
    command = "create-from-template" if from_template else "create"
    selection = ["--template-id", TEMPLATE_ID] if from_template else ["--scenario-id", SCENARIO_ID]
    output = tmp_path / "response.json"

    result = CliRunner().invoke(
        cli.app,
        ["assessments", command, "--name", "Example", *selection, "--apply", "-o", str(output)],
    )

    assert result.exit_code == 1, result.output
    assert f"Request failed ({status_code})" in result.output
    assert "Traceback" not in result.output
    assert "private-response-marker" not in result.output
    assert "placeholder-token" not in result.output
    assert not output.exists()
    assert len(requests) == 1
    assert requests[0].method == "POST"
    expected_path = "/v1/assessments/project_from_template" if from_template else "/v1/assessments"
    assert requests[0].url.path.rstrip("/") == expected_path
    guidance = " ".join(result.output.split())
    if status_code == 403 and not from_template:
        assert "synthetic POST /v1/assessments" in guidance
        assert "assessments create-from-template" in guidance
        assert "approved empty template" in guidance
        assert "tests create with the returned project_id" in guidance
        assert "tests add-scenarios" in guidance
        assert "Preview each step before --apply" in guidance
        assert "stop on partial failure" in guidance
        assert "No fallback was attempted" in guidance
        assert "api.example.test" not in guidance
    else:
        assert "synthetic POST" not in guidance
        assert "No fallback was attempted" not in guidance


@pytest.mark.parametrize("write_to_file", [False, True])
def test_create_from_template_preserves_project_id(
    tmp_path: Path, mutation_transport, write_to_file: bool
) -> None:
    payload = {"project_id": PROJECT_ID}
    requests = mutation_transport(200, payload)
    output = tmp_path / "response.json"
    args = [
        "assessments", "create-from-template", "--template-id", TEMPLATE_ID,
        "--name", "Example", "--apply",
    ]
    if write_to_file:
        args.extend(["--output", str(output)])

    result = CliRunner().invoke(cli.app, args)

    assert result.exit_code == 0, result.output
    response = output.read_text(encoding="utf-8") if write_to_file else result.stdout
    assert json.loads(response) == payload
    assert len(requests) == 1
    assert json.loads(requests[0].content) == {"template": TEMPLATE_ID, "project_name": "Example"}


def test_create_help_explains_synthetic_route_and_dry_run_limit() -> None:
    result = CliRunner().invoke(cli.app, ["assessments", "create", "--help"])

    assert result.exit_code == 0
    help_text = " ".join(result.output.split())
    assert "synthetic POST /v1/assessments" in help_text
    assert "outside the bundled OpenAPI contract" in help_text
    assert "403" in help_text
    assert "create-from-template" in help_text
    assert "A dry-run does not verify tenant access" in help_text
