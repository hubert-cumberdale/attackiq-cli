#!/usr/bin/env python3
"""Run the standard local quality gate for this repository."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class GateCommand:
    name: str
    argv: list[str]


def build_commands(*, include_mkdocs: bool = True, site_dir: str = "site") -> list[GateCommand]:
    python = sys.executable
    commands = [
        GateCommand("dependency constraints", [python, "scripts/check_dependency_constraints.py"]),
        GateCommand("release governance", [python, "scripts/check_release_governance.py"]),
        GateCommand("public safety", [python, "scripts/check_public_safety.py"]),
        GateCommand("secret scan", [python, "scripts/check_secret_scan.py"]),
        GateCommand(
            "public mirror dry run",
            [python, "scripts/check_public_mirror.py", "--allow-dirty", "--skip-wheel"],
        ),
        GateCommand(
            "AIQ Assist MCP provider contract",
            [python, "scripts/check_aiq_assist_mcp_contract.py"],
        ),
        GateCommand(
            "AIQ Assist MCP fixtures",
            [python, "scripts/check_aiq_assist_mcp_fixtures.py"],
        ),
        GateCommand(
            "CLI command-tree contract",
            [python, "scripts/render_cli_contract.py", "--check"],
        ),
        GateCommand(
            "GA CLI inventory parity",
            [python, "scripts/check_ga_cli_inventory.py"],
        ),
        GateCommand(
            "architecture boundaries",
            [python, "scripts/deterministic_review.py", "--check-architecture"],
        ),
        GateCommand(
            "ruff",
            [
                python,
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
            ],
        ),
        GateCommand(
            "mypy",
            [
                python,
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
            ],
        ),
        GateCommand("pytest", [python, "-m", "pytest", "-q"]),
        GateCommand("doc links", [python, "scripts/check_doc_links.py"]),
        GateCommand(
            "deep-dive render drift",
            [python, "scripts/render_deep_dives.py", "--check"],
        ),
        GateCommand(
            "deep-dive contracts",
            [python, "scripts/verify_deep_dives.py"],
        ),
    ]
    if include_mkdocs:
        commands.extend(
            [
                GateCommand(
                    "mkdocs",
                    [python, "-m", "mkdocs", "build", "--strict", "--site-dir", site_dir],
                ),
                GateCommand(
                    "rendered doc links",
                    [python, "scripts/check_doc_links.py", "--site-dir", site_dir],
                ),
            ]
        )
    return commands


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print commands without executing them.",
    )
    parser.add_argument(
        "--no-mkdocs",
        action="store_true",
        help="Skip MkDocs build when docs dependencies are intentionally absent.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    with tempfile.TemporaryDirectory(prefix="aiq-cli-quality-site-") as site_dir:
        commands = build_commands(include_mkdocs=not args.no_mkdocs, site_dir=site_dir)
        return run_commands(commands, dry_run=args.dry_run)


def run_commands(commands: list[GateCommand], *, dry_run: bool) -> int:
    for command in commands:
        printable = " ".join(command.argv)
        print(f"==> {command.name}: {printable}", flush=True)
        if dry_run:
            continue
        completed = subprocess.run(command.argv, cwd=ROOT, check=False)
        if completed.returncode:
            print(f"quality gate failed at: {command.name}", file=sys.stderr)
            return completed.returncode
    print("quality gate passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
