from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from attackiq_cli.cli import app


def test_reconcile_plan_and_apply_preview_are_offline(tmp_path: Path) -> None:
    source = tmp_path / "source.jsonl"
    scenarios = tmp_path / "scenarios.json"
    outdir = tmp_path / "plan"
    source.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "id": "TS-1",
                "title": "Synthetic",
                "description": "",
                "platforms": ["Windows"],
                "stages": [
                    {
                        "order": 1,
                        "id": "stage-1",
                        "name": "Initial",
                        "identifiers": [],
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    scenarios.write_text("[]\n", encoding="utf-8")
    template = "00000000-0000-4000-8000-000000000100"

    result = CliRunner().invoke(
        app,
        [
            "reconcile",
            "anvilogic",
            "plan",
            "--anvilogic-export",
            str(source),
            "--scenarios-export",
            str(scenarios),
            "--blank-template-id",
            template,
            "--allow-partial",
            "--outdir",
            str(outdir),
        ],
    )

    assert result.exit_code == 0, result.stdout
    assert (outdir / "apply_plan.json").exists()
    preview = CliRunner().invoke(
        app,
        [
            "reconcile",
            "anvilogic",
            "apply",
            "--plan",
            str(outdir / "apply_plan.json"),
        ],
    )
    assert preview.exit_code == 0, preview.stdout
    payload = json.loads(preview.stdout)
    assert payload["sent"] is False
    assert payload["assessment_count"] == 0
    assert not (outdir / "applied_state.json").exists()
