from __future__ import annotations

import importlib.util
import shlex
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml  # type: ignore[import-untyped]

_QUALITY_GATE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "quality_gate.py"
_QUALITY_GATE_SPEC = importlib.util.spec_from_file_location("quality_gate", _QUALITY_GATE_PATH)
assert _QUALITY_GATE_SPEC is not None
assert _QUALITY_GATE_SPEC.loader is not None
quality_gate = importlib.util.module_from_spec(_QUALITY_GATE_SPEC)
sys.modules[_QUALITY_GATE_SPEC.name] = quality_gate
_QUALITY_GATE_SPEC.loader.exec_module(quality_gate)


def _normalized_command(argv: list[str]) -> list[str]:
    if argv[0] in {sys.executable, "python", "python3"}:
        argv = argv[1:]
        if argv[:1] == ["-m"]:
            argv = argv[1:]
    if argv[:1] == ["pytest"]:
        argv = [arg for arg in argv if arg != "-q"]
    return argv


def test_local_checks_match_main_ci_in_order():
    workflow = yaml.safe_load((quality_gate.ROOT / ".github/workflows/ci.yml").read_text())
    ci_commands = [
        _normalized_command(shlex.split(step["run"]))
        for step in workflow["jobs"]["test"]["steps"]
        if "run" in step and step["name"] != "Install dependencies"
    ]
    local_commands = [
        _normalized_command(command.argv)
        for command in quality_gate.build_commands(include_mkdocs=False)
    ]
    assert local_commands == ci_commands


def test_local_rendered_checks_match_documentation_ci():
    workflow = yaml.safe_load((quality_gate.ROOT / ".github/workflows/docs.yml").read_text())
    ci_commands = [
        _normalized_command(shlex.split(step["run"]))
        for step in workflow["jobs"]["build"]["steps"]
        if "run" in step and step["name"] != "Install pinned documentation dependencies"
    ]
    commands = quality_gate.build_commands(site_dir="site")
    local_commands = [
        _normalized_command(command.argv)
        for command in commands
        if command.name in {"mkdocs", "rendered doc links"}
    ]
    assert local_commands == ci_commands


def test_quality_gate_build_commands_default():
    commands = quality_gate.build_commands()
    names = [command.name for command in commands]

    assert names == [
        "dependency constraints",
        "release governance",
        "public safety",
        "secret scan",
        "public mirror dry run",
        "AIQ Assist MCP provider contract",
        "AIQ Assist MCP fixtures",
        "CLI command-tree contract",
        "GA CLI inventory parity",
        "architecture boundaries",
        "ruff",
        "mypy",
        "pytest",
        "doc links",
        "deep-dive render drift",
        "deep-dive contracts",
        "mkdocs",
        "rendered doc links",
    ]
    assert commands[0].argv == [sys.executable, "scripts/check_dependency_constraints.py"]
    assert commands[1].argv == [sys.executable, "scripts/check_release_governance.py"]
    assert commands[2].argv == [sys.executable, "scripts/check_public_safety.py"]
    assert commands[3].argv == [sys.executable, "scripts/check_secret_scan.py"]
    assert commands[4].argv == [
        sys.executable,
        "scripts/check_public_mirror.py",
        "--allow-dirty",
        "--skip-wheel",
    ]
    assert commands[5].argv == [sys.executable, "scripts/check_aiq_assist_mcp_contract.py"]
    assert commands[6].argv == [sys.executable, "scripts/check_aiq_assist_mcp_fixtures.py"]
    assert commands[7].argv == [
        sys.executable,
        "scripts/render_cli_contract.py",
        "--check",
    ]
    assert commands[8].argv == [
        sys.executable,
        "scripts/check_ga_cli_inventory.py",
    ]
    assert commands[9].argv == [
        sys.executable,
        "scripts/deterministic_review.py",
        "--check-architecture",
    ]
    assert commands[10].argv == [
        sys.executable,
        "-m",
        "ruff",
        "check",
        "src",
        "tests",
        "custom-scenarios/easm-initial-access",
        "custom-scenarios/current-threat-actors",
        "scripts/quality_gate.py",
        "scripts/build_enterprise_package.py",
        "scripts/build_artifactory_promotion_evidence.py",
        "scripts/build_signing_attestation_evidence.py",
        "scripts/verify_enterprise_evidence.py",
        "scripts/verify_enterprise_package.py",
        "scripts/package_provenance.py",
        "scripts/package_sbom.py",
        "scripts/package_dependency_integrity.py",
        "scripts/check_secret_scan.py",
        "scripts/check_public_mirror.py",
        "scripts/check_public_safety.py",
        "scripts/check_release_governance.py",
        "scripts/check_aiq_assist_mcp_contract.py",
        "scripts/check_aiq_assist_mcp_fixtures.py",
        "scripts/render_cli_contract.py",
        "scripts/check_ga_cli_inventory.py",
        "scripts/deterministic_review.py",
        "scripts/live_smoke.py",
    ]
    assert commands[11].argv == [
        sys.executable,
        "-m",
        "mypy",
        "src",
        "tests",
        "custom-scenarios/easm-initial-access/easm_safe_probe.py",
        "custom-scenarios/easm-initial-access/easm_safe_probe_phase.py",
        "custom-scenarios/easm-initial-access/profile_tools.py",
        "custom-scenarios/easm-initial-access/generate_configs.py",
        "custom-scenarios/easm-initial-access/patch_generated.py",
        "custom-scenarios/easm-initial-access/build_deployment_evidence.py",
        "--cache-dir",
        "/tmp/aiq-cli-mypy",
    ]
    assert commands[-2].argv == [
        sys.executable, "-m", "mkdocs", "build", "--strict", "--site-dir", "site"
    ]
    assert commands[-1].argv == [
        sys.executable, "scripts/check_doc_links.py", "--site-dir", "site"
    ]
    assert commands[-4].argv == [
        sys.executable, "scripts/render_deep_dives.py", "--check"
    ]
    assert commands[-3].argv == [sys.executable, "scripts/verify_deep_dives.py"]


def test_quality_gate_build_commands_can_skip_mkdocs():
    commands = quality_gate.build_commands(include_mkdocs=False)

    assert [command.name for command in commands] == [
        "dependency constraints",
        "release governance",
        "public safety",
        "secret scan",
        "public mirror dry run",
        "AIQ Assist MCP provider contract",
        "AIQ Assist MCP fixtures",
        "CLI command-tree contract",
        "GA CLI inventory parity",
        "architecture boundaries",
        "ruff",
        "mypy",
        "pytest",
        "doc links",
        "deep-dive render drift",
        "deep-dive contracts",
    ]


def test_quality_gate_dry_run(capsys):
    result = quality_gate.main(["--dry-run", "--no-mkdocs"])

    assert result == 0
    output = capsys.readouterr().out
    assert "==> ruff:" in output
    assert "quality gate passed" in output


def test_quality_gate_uses_temporary_site_and_stops_on_rendered_link_failure(monkeypatch):
    calls = []

    def fake_run(argv, *, cwd, check):
        assert cwd == quality_gate.ROOT
        assert check is False
        calls.append(argv)
        if "--site-dir" in argv:
            site_dir = Path(argv[argv.index("--site-dir") + 1])
            assert site_dir.is_dir()
            assert site_dir.parent != quality_gate.ROOT
            if "mkdocs" in argv:
                (site_dir / "index.html").write_text("test", encoding="utf-8")
            else:
                assert (site_dir / "index.html").exists()
                return SimpleNamespace(returncode=1)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(quality_gate.subprocess, "run", fake_run)

    monkeypatch.setattr(sys, "argv", ["quality_gate.py"])
    assert quality_gate.main([]) == 1
    build, validate = calls[-2:]
    assert "--strict" in build
    assert validate[1] == "scripts/check_doc_links.py"
    assert build[-1] == validate[-1]
    assert not Path(build[-1]).exists()


@pytest.mark.parametrize("failed_script", ["render_deep_dives.py", "verify_deep_dives.py"])
def test_quality_gate_stops_on_deep_dive_failure(monkeypatch, capsys, failed_script):
    calls = []

    def fake_run(argv, *, cwd, check):
        assert cwd == quality_gate.ROOT
        assert check is False
        calls.append(argv)
        return SimpleNamespace(returncode=7 if argv[1] == f"scripts/{failed_script}" else 0)

    monkeypatch.setattr(quality_gate.subprocess, "run", fake_run)

    assert quality_gate.main(["--no-mkdocs"]) == 7
    assert calls[-1][1] == f"scripts/{failed_script}"
    assert "quality gate failed at:" in capsys.readouterr().err
