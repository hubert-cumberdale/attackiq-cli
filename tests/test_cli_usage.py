from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import click
import httpx
import pytest
import typer
from click.testing import CliRunner, Result
from typer.main import get_command

import attackiq_cli.cli_call as cli_call
from attackiq_cli.cli import app
from attackiq_cli.cli_usage import configure_usage
from attackiq_cli.config import CliConfig
from attackiq_cli.spec import Operation, SpecIndex

ROOT = get_command(app)
RUNNER = CliRunner()
UUID = "11111111-1111-4111-8111-111111111111"


def _commands(command: click.Command, path: tuple[str, ...] = ()):
    yield path, command
    if isinstance(command, click.Group):
        for name, child in command.commands.items():
            yield from _commands(child, (*path, name))


COMMANDS = list(_commands(ROOT))
GROUPS = [path for path, command in COMMANDS if isinstance(command, click.Group)]
REQUIRED = [
    (path, command, parameter)
    for path, command in COMMANDS
    for parameter in command.params
    if parameter.required
]
VALUE_OPTIONS = [
    (path, command, option)
    for path, command in COMMANDS
    for parameter in command.params
    if isinstance(parameter, click.Option) and not parameter.is_flag and not parameter.is_eager
    for option in parameter.opts
]


def _invoke(args: list[str], **kwargs: Any) -> Result:
    return RUNNER.invoke(ROOT, args, prog_name="attackiq", **kwargs)


def _assert_help(result: Result, path: tuple[str, ...]) -> None:
    help_result = _invoke([*path, "--help"])
    assert help_result.exit_code == 0, help_result.output
    assert result.exit_code == 2, result.output
    assert help_result.output.strip() in result.output
    assert result.output.count("Usage:") == 1
    assert result.output.count("Error:") == 1
    assert "Try '" not in result.output
    assert result.output.index("Usage:") < result.output.index("Error:")


@pytest.fixture(autouse=True)
def no_requests_or_writes(monkeypatch):
    # Incomplete invocations must never reach requests, mutations, or file writes.
    monkeypatch.setenv("ATTACKIQ_SPEC_CACHE_DISABLE", "1")
    request = Mock(side_effect=AssertionError("Unexpected network request"))
    write = Mock(side_effect=AssertionError("Unexpected file write"))
    original_open = Path.open

    def read_only_open(path, mode="r", *args, **kwargs):
        if any(flag in mode for flag in "wax+"):
            write()
        return original_open(path, mode, *args, **kwargs)

    monkeypatch.setattr(httpx.Client, "send", request)
    monkeypatch.setattr(Path, "write_text", write)
    monkeypatch.setattr(Path, "write_bytes", write)
    monkeypatch.setattr(Path, "open", read_only_open)
    yield
    request.assert_not_called()
    write.assert_not_called()


@pytest.mark.parametrize("path", GROUPS, ids=lambda path: " ".join(path) or "root")
def test_every_empty_group_shows_full_help(path):
    _assert_help(_invoke(list(path)), path)


@pytest.mark.parametrize("path,_command", COMMANDS, ids=lambda value: str(value))
def test_explicit_help_always_succeeds(path, _command):
    result = _invoke([*path, "--help"])
    assert result.exit_code == 0
    assert result.output.count("Usage:") == 1
    assert "Error:" not in result.output


def _required_args(command: click.Command, omit: click.Parameter | None = None) -> list[str]:
    args: list[str] = []
    for parameter in command.params:
        if not parameter.required or parameter is omit:
            continue
        if isinstance(parameter.type, click.Path):
            value = "tests/fixtures/joiner/scenarios.csv"
        elif isinstance(parameter.type, click.Choice):
            value = str(parameter.type.choices[0])
        elif isinstance(parameter.type, click.types.IntParamType):
            value = "1"
        else:
            value = UUID
        if isinstance(parameter, click.Option):
            args.append(parameter.opts[0])
        args.extend([value] * max(1, parameter.nargs))
    return args


@pytest.mark.parametrize("path,command,parameter", REQUIRED)
def test_every_parser_required_input(path, command, parameter):
    result = _invoke([*path, *_required_args(command, omit=parameter)])
    _assert_help(result, path)
    assert "Missing " in result.output
    if isinstance(parameter, click.Option):
        assert parameter.opts[0] in result.output.split("Error:")[1]


@pytest.mark.parametrize("path,command,option", VALUE_OPTIONS)
def test_missing_option_values(path, command, option):
    result = _invoke([*path, *_required_args(command), option])
    _assert_help(result, path)
    assert option in result.output.split("Error:")[1]


@pytest.mark.parametrize(
    "path,args,error",
    [
        (("assessments", "create"), ["--name", "Example", "--apply"], "--scenario-id"),
        (("assessments", "update-defaults"), [UUID, "--apply"], "--asset-id"),
        (("tests", "add-scenarios"), [UUID, "--apply"], "--scenario-id"),
        (("build", "test", "add-scenarios"), [UUID], "--scenario-id"),
        (("auth", "set"), [], "--account-token"),
        (("scenario-wizard", "runtime", "prepare"), [], "--from-bundle"),
        (("results", "phases"), [], "--result-summary-id"),
        (("results", "logs"), [], "--scenario-job-id"),
    ],
)
def test_conditional_inputs_prevent_mutations_and_output(monkeypatch, tmp_path, path, args, error):
    save = Mock(side_effect=AssertionError("Unexpected configuration write"))
    monkeypatch.setattr("attackiq_cli.cli_config.save_config", save)
    if path != ("auth", "set"):
        args = [*args, "--output", str(tmp_path / "missing" / "output.json")]
    result = _invoke([*path, *args])
    _assert_help(result, path)
    assert error in result.output.split("Error:")[1]
    save.assert_not_called()
    assert not (tmp_path / "missing").exists()


@pytest.mark.parametrize(
    "mode,missing",
    [
        (mode, missing)
        for mode in ["datasets", "det-pipeline"]
        for missing in ["scenarios", "issues", "outdir"]
        + ["assessments" if mode == "datasets" else "project-id"]
    ],
)
def test_each_join_input_prevents_execution(monkeypatch, tmp_path, mode, missing):
    required = ["scenarios", "issues", "outdir"]
    required.append("assessments" if mode == "datasets" else "project-id")
    run = Mock(side_effect=AssertionError("Unexpected join execution"))
    monkeypatch.setattr("attackiq_cli.cli_join.joiner_cli.run_join", run)
    monkeypatch.setattr("attackiq_cli.cli_join.joiner_cli.run_det_pipeline", run)
    args = ["join", mode]
    for name in required:
        if name == missing:
            continue
        value = "tests/fixtures/joiner/scenarios.csv"
        if name == "outdir":
            value = str(tmp_path / "output")
        elif name == "project-id":
            value = "1"
        args.extend([f"--{name}", value])
    result = _invoke(args)
    _assert_help(result, ("join",))
    assert f"--{missing}" in result.output.split("Error:")[1]
    run.assert_not_called()
    assert not (tmp_path / "output").exists()


CSV_COMMANDS = [
    (path, command)
    for path, command in COMMANDS
    if path != ("call",)
    and any(parameter.name == "output_format" for parameter in command.params)
    and any(parameter.name == "output" for parameter in command.params)
]


@pytest.mark.parametrize("path,command", CSV_COMMANDS)
def test_csv_destination_is_checked_before_requests(path, command):
    result = _invoke([*path, *_required_args(command), "--output-format", "csv"])
    _assert_help(result, path)
    assert "CSV output requires --output." in result.output


def _call_spec(monkeypatch, location: str | None = None, body: bool = False):
    operation = Operation(
        operation_id="example",
        method="post" if body else "get",
        path="/example/{id}" if location == "path" else "/example",
        summary="",
        parameters=[
            {"name": "id", "in": location, "required": True, "schema": {"type": "string"}}
        ] if location else [],
        request_body={"required": True, "content": {"application/json": {"schema": {}}}}
        if body else None,
        tags=[],
        security=[],
    )
    spec = SpecIndex({})
    monkeypatch.setattr(spec, "get_operation", lambda _operation_id: operation)
    monkeypatch.setattr(cli_call.SpecIndex, "from_file", lambda _path: spec)
    monkeypatch.setattr(cli_call, "load_config_or_exit", lambda: CliConfig())
    return spec


@pytest.mark.parametrize("location", ["path", "query", "header", "cookie", "body"])
def test_schema_required_call_inputs(monkeypatch, tmp_path, location):
    _call_spec(monkeypatch, None if location == "body" else location, location == "body")
    build = Mock(side_effect=AssertionError("Unexpected client construction"))
    monkeypatch.setattr(cli_call, "build_client", build)
    result = _invoke(["call", "example", "--output", str(tmp_path / "output.json")])
    _assert_help(result, ("call",))
    assert "required" in result.output.split("Error:")[1]
    build.assert_not_called()


@pytest.mark.parametrize("location", ["path", "query", "header", "cookie", "body"])
def test_call_keeps_interactive_prompts(monkeypatch, location):
    _call_spec(monkeypatch, None if location == "body" else location, location == "body")
    monkeypatch.setattr(cli_call, "resolve_base_url", lambda *_args: "https://api.example.com")
    result = _invoke(
        ["call", "example", "--interactive", "--dry-run"],
        input="json\n{}\n" if location == "body" else "example\n",
    )
    assert result.exit_code == 0, result.output
    assert "Enter " in result.output
    assert "Dry Run" in result.output
    assert "Usage:" not in result.output


@pytest.mark.parametrize(
    "args",
    [
        ["unknown"],
        ["assets", "list", "--unknown"],
        ["assets", "list", "--page-size", "zero"],
        ["assets", "list", "--page-size", "0"],
        ["assets", "list", "--insecure=true"],
        ["join", "invalid"],
        ["join", "--issues", "nonexistent-input.csv"],
        ["assessments", "create", "--name", ""],
        ["tests", "add-scenarios", UUID, "--scenario-id", "invalid"],
        ["results", "phases", "--result-summary-id", UUID, "--scenario-job-id", UUID],
    ],
)
def test_unrelated_usage_errors_keep_existing_output(args):
    result = _invoke(args)
    assert result.exit_code == 2
    assert "╭─ Options" not in result.output
    assert "Show this message and exit." not in result.output


def test_valid_default_command_runs():
    result = _invoke(["spec", "list"])
    assert result.exit_code == 0, result.output
    assert "Usage:" not in result.output


@pytest.mark.parametrize(
    "path,args,option",
    [
        (("assessments", "create"), ["--name", "Example"], "--scenario-ids-file"),
        (("tests", "add-scenarios"), [UUID], "--scenario-ids-file"),
        (("build", "test", "add-scenarios"), [UUID], "--scenario-ids-file"),
        (("assessments", "update-defaults"), [UUID], "--asset-ids-file"),
        (("assessments", "update-defaults"), [UUID], "--asset-group-ids-file"),
    ],
)
def test_empty_selection_file_shows_help(tmp_path, path, args, option):
    empty_file = tmp_path / "empty.txt"
    empty_file.touch()
    result = _invoke([*path, *args, option, str(empty_file)])
    _assert_help(result, path)


def test_module_entrypoint_missing_input(monkeypatch):
    monkeypatch.setenv("FORCE_COLOR", "1")
    result = subprocess.run(
        [sys.executable, "-m", "attackiq_cli", "scenarios", "show"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    output = click.unstyle(result.stdout + result.stderr)
    assert output.count("Usage:") == 1
    assert "SCENARIO_ID" in output
    assert "--help" in output


def test_plain_help_and_group_with_options():
    plain_app = typer.Typer(rich_markup_mode=None)

    @plain_app.callback()
    def callback(value: str = "default"):
        pass

    @plain_app.command()
    def show(name: str):
        pass

    configure_usage(plain_app)
    command = get_command(plain_app)
    for args in [[], ["--value", "example"], ["show"], ["--value"]]:
        result = RUNNER.invoke(command, args)
        assert result.exit_code == 2, result.output
        assert result.output.count("Usage:") == 1
        assert result.output.count("Error:") == 1
        assert "--help" in result.output


def test_usage_configuration_does_not_patch_other_apps():
    other_app = typer.Typer()

    @other_app.command()
    def show(name: str):
        pass

    result = RUNNER.invoke(get_command(other_app), [])
    assert result.exit_code == 2
    assert "Show this message and exit." not in result.output
