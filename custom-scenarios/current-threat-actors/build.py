"""Offline dry-run-first build through the existing AttackIQ CLI."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

from content import PROFILES, ROOT, defaults, materialize, patch, slug, tracker, write_json


def invoke(cli, argv, log, *, timeout=300):
    process = subprocess.run(
        [str(cli), *map(str, argv)],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
        env={**os.environ, "COLUMNS": "10000"},
    )
    write_json(
        log,
        {
            "argv": list(map(str, argv)),
            "returncode": process.returncode,
            "stdout": process.stdout,
            "stderr": process.stderr,
        },
    )
    if process.returncode:
        raise RuntimeError(f"CLI operation failed; inspect private log {log}")


def inspect_package(package, profile):
    required = [
        "main.py",
        "campaign_phase.py",
        "campaign_runtime.py",
        "campaign_profile.json",
        "campaign_sources.json",
        "model.json",
        "descriptor-processed.json",
    ]
    with zipfile.ZipFile(package) as archive:
        names = archive.namelist()
        if any(Path(name).is_absolute() or ".." in Path(name).parts for name in names):
            raise RuntimeError("Unsafe archive member")

        def member(suffix):
            hits = [name for name in names if name == suffix or name.endswith("/" + suffix)]
            # Dependencies may also have main.py; prefer the shortest path.
            if not hits:
                raise RuntimeError(f"Missing package member: {suffix}")
            return min(hits, key=len)

        for name in required:
            member(name)
        model = json.loads(archive.read(member("model.json")))
        if model != defaults():
            raise RuntimeError("Unsafe package defaults")
        if json.loads(archive.read(member("campaign_profile.json"))) != profile:
            raise RuntimeError("Profile mismatch")
        if (
            archive.read(member("campaign_runtime.py"))
            != (ROOT / "campaign_runtime.py").read_bytes()
        ):
            raise RuntimeError("Packaged runtime differs from reviewed source")
        processed = json.loads(archive.read(member("descriptor-processed.json")))
        if processed["trackerId"] != tracker(profile["key"]):
            raise RuntimeError("Scenario tracker fingerprint mismatch")
        phase_names = [phase["subject"] for phase in processed["phases"]]
        if phase_names != [profile["name"] + " phase"] and profile["key"] != "sh_mfa":
            raise RuntimeError("Incorrect packaged phase name")
        main = archive.read(member("main.py"))
        if b"agent.execute" in main or b"interpreter" in main:
            raise RuntimeError("Example shell scaffold remains")
        if any(name.endswith(("pip.conf", ".aiq-runtime-site-packages")) for name in names):
            raise RuntimeError("Private runtime configuration leaked into package")
    return {
        "path": str(package),
        "sha256": hashlib.sha256(package.read_bytes()).hexdigest(),
        "reviewed": True,
        "member_count": len(names),
        "default_gates_closed": True,
        "tracker_id": tracker(profile["key"]),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", type=Path, required=True)
    parser.add_argument("--runtime-bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--profile", choices=[p["key"] for p in PROFILES])
    parser.add_argument("--extra-wheelhouse", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    materialize(output)
    packages = (
        json.loads((output / "packages.json").read_text())
        if (output / "packages.json").exists()
        else {}
    )
    for profile in PROFILES:
        key = profile["key"]
        if args.profile and key != args.profile:
            continue
        folder = output / "generated" / slug(profile["name"])
        if key in packages:
            check = inspect_package(Path(packages[key]["path"]), profile)
            if check["sha256"] != packages[key]["sha256"]:
                raise RuntimeError("Previously built package changed")
            print(f"{key}: verified existing package", flush=True)
            continue
        create = [
            "scenario-wizard",
            "create",
            "--config",
            output / "configs" / f"{key}.json",
            "--output",
            output / "generated",
            "--runtime-bundle",
            args.runtime_bundle,
        ]
        if not folder.exists():
            plan = output / f"create-{key}-plan.json"
            invoke(
                args.cli,
                [*create, "--plan-output", plan],
                output / f"create-{key}-preview-log.json",
            )
            if not json.loads(plan.read_text())["ready"]:
                raise RuntimeError("Create plan is not ready")
            if not args.apply:
                print(f"{key}: create preview ready; package depends on apply", flush=True)
                continue
            invoke(
                args.cli,
                [*create, "--apply", "--plan-output", output / f"create-{key}-result.json"],
                output / f"create-{key}-apply-log.json",
            )
        if not args.apply:
            raise RuntimeError("Existing generated content requires source review before packaging")
        patch(output / "generated", profile)
        if profile["action"] == "compress":
            if not args.extra_wheelhouse or not list(
                args.extra_wheelhouse.glob("zstandard-0.25.0-*.whl")
            ):
                raise RuntimeError("Pinned offline zstandard wheel required")
            import shutil

            for wheel in args.extra_wheelhouse.glob("zstandard-0.25.0-*.whl"):
                shutil.copy2(wheel, folder / ".pipdownload" / wheel.name)
        package = ["scenario-wizard", "package", "--scenario", folder]
        plan = output / f"package-{key}-plan.json"
        invoke(args.cli, [*package, "--output", plan], output / f"package-{key}-preview-log.json")
        planned = json.loads(plan.read_text())
        if not planned["ready"]:
            raise RuntimeError("Package plan is not ready")
        # The CLI's image-backed packaging path must stay local-only.
        actions = planned["planned_actions"]
        installs = [
            action["argv"] for action in actions if action["name"] == "install_package_dependencies"
        ]
        if any("--no-index" not in argv for argv in installs):
            raise RuntimeError("Network-capable dependency installation rejected")
        invoke(
            args.cli,
            [*package, "--apply", "--output", output / f"package-{key}-result.json"],
            output / f"package-{key}-apply-log.json",
        )
        archives = list((folder / "target").glob("*.zip"))
        if len(archives) != 1:
            raise RuntimeError("Expected exactly one package")
        packages[key] = inspect_package(archives[0], profile)
        write_json(output / "packages.json", packages)
        invoke(
            args.cli,
            ["scenarios", "upload", archives[0], "--output", output / f"upload-{key}-plan.json"],
            output / f"upload-{key}-preview-log.json",
        )
        print(f"{key}: built, reviewed, upload preview saved", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from None
