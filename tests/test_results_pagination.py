from __future__ import annotations

from contextlib import nullcontext

import httpx
import pytest
from typer.testing import CliRunner

import attackiq_cli.cli as cli
import attackiq_cli.cli_results as cli_results
import attackiq_cli.services_results as services_results
from attackiq_cli.client import AttackIQClient, AuthContext
from attackiq_cli.config import CliConfig
from attackiq_cli.service_core import ServiceContext
from attackiq_cli.spec import SpecIndex
from attackiq_cli.tui_provider import ResultsViewMode, TuiDataProvider, TuiOptions


@pytest.mark.parametrize("surface", ["service", "cli", "tui"])
@pytest.mark.parametrize("cursor", [False, True])
def test_numbered_results_consumers_keep_pages_or_report_cursor_limitation(
    monkeypatch,
    tmp_path,
    surface,
    cursor,
):
    index = SpecIndex({"paths": {"/v1/results": {"get": {"operationId": "v1_results_list"}}}})
    config = CliConfig(base_url="https://api.example.com")
    auth = AuthContext(account_token=None, jwt=None)
    context = ServiceContext(config=config, base_url=config.base_url or "", auth=auth, spec=index)
    next_value = "?cursor=private-cursor" if cursor else "?page=2"
    requests: list[httpx.Request] = []

    def respond(request):
        requests.append(request)
        return httpx.Response(200, json={"results": [{"id": "result-1"}], "next": next_value})

    def read():
        if surface == "service":
            return services_results.fetch_results_list(
                context,
                mode=services_results.ResultsMode.SUMMARIES,
                page=1,
                page_size=200,
                search=None,
                insecure=False,
                timeout=None,
            )
        provider = TuiDataProvider(
            context,
            TuiOptions(
                page_size=200,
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
        return provider.fetch_results_list(
            mode=ResultsViewMode.SUMMARIES,
            page=1,
            page_size=200,
            search=None,
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        client = AttackIQClient(context.base_url, auth, client=transport)
        monkeypatch.setattr(
            services_results,
            "build_client",
            lambda *_a, **_kw: nullcontext(client),
        )
        if surface == "cli":
            monkeypatch.setattr(cli_results, "load_config_or_exit", lambda: config)
            monkeypatch.setattr(cli_results.SpecIndex, "from_file", lambda *_a, **_kw: index)
            output = tmp_path / "results.json"
            output.write_text("existing-output", encoding="utf-8")
            result = CliRunner().invoke(cli.app, ["results", "list", "--output", str(output)])
            if cursor:
                assert result.exit_code == 1
                assert "cursor pagination" in result.output
                assert "private-cursor" not in result.output
                assert output.read_text() == "existing-output"
            else:
                assert result.exit_code == 0, result.output
                assert '"result-1"' in output.read_text()
        elif cursor:
            with pytest.raises(ValueError, match="numbered-page CLI/TUI views") as error:
                read()
            assert "private-cursor" not in str(error.value)
        else:
            assert read() == ([{"id": "result-1"}], True)
    assert len(requests) == 1
    assert requests[0].url.params["page"] == "1"
    assert requests[0].url.params["assessment_results"] == "true"
