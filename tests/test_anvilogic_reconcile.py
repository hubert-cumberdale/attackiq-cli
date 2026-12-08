from __future__ import annotations

import json
import stat
from pathlib import Path

import pytest

from attackiq_cli.anvilogic_reconcile import (
    ReconciliationError,
    build_reconciliation,
    canonical_platform,
    extract_attack_ids_from_tags,
    transition_review_state,
    write_reconciliation,
)

A1 = "00000000-0000-4000-8000-000000000001"
A2 = "00000000-0000-4000-8000-000000000002"
A3 = "00000000-0000-4000-8000-000000000003"
A4 = "00000000-0000-4000-8000-000000000004"
A5 = "00000000-0000-4000-8000-000000000005"
TEMPLATE = "00000000-0000-4000-8000-000000000100"


def _identifier(
    identifier_id: str,
    attack_ids: list[str],
    platforms: list[str],
    *,
    intent: str = "Exercise a bounded behavior",
) -> dict:
    return {
        "id": identifier_id,
        "title": identifier_id,
        "behavioral_intent": intent,
        "attack_ids": attack_ids,
        "platforms": platforms,
        "tactics": ["Execution"],
        "references": ["https://attack.mitre.org/techniques/T1059/001/"],
        "rule_ids": [],
    }


def _anvilogic_fixture() -> list[dict]:
    shared = _identifier("TI-1", ["T1059.001"], ["Windows"])
    return [
        {
            "schema_version": 1,
            "id": "TS-1",
            "title": "Synthetic chain",
            "description": "Synthetic",
            "platforms": [],
            "stages": [
                {
                    "order": 1,
                    "id": "stage-1",
                    "name": "Execute",
                    "identifiers": [
                        shared,
                        _identifier(
                            "TI-2",
                            ["T1003", "T1005"],
                            ["Windows", "Linux"],
                            intent="token=example-secret Perform a bounded read",
                        ),
                    ],
                },
                {
                    "order": 2,
                    "id": "stage-2",
                    "name": "Repeat",
                    "identifiers": [shared, _identifier("TI-3", [], ["Windows"])],
                },
            ],
        },
        {
            "schema_version": 1,
            "id": "TS-2",
            "title": "Deferred chain",
            "description": "Synthetic",
            "platforms": [],
            "stages": [
                {
                    "order": 1,
                    "id": "stage-a",
                    "name": "No metadata",
                    "identifiers": [_identifier("TI-4", [], [])],
                }
            ],
        },
    ]


def _scenario(
    scenario_id: str,
    attack_id: str,
    platform: str | None,
    *,
    nested: bool = True,
) -> dict:
    tag: object = {"tag": {"display_name": f"MITRE ATT&CK {attack_id}"}}
    return {
        "id": scenario_id,
        "name": scenario_id,
        "scenario_tags": [tag] if nested else [attack_id],
        "supported_platforms": {platform: ">=0"} if platform else {},
    }


def _attackiq_fixture() -> list[dict]:
    return [
        _scenario(A1, "T1059.001", "windows"),
        _scenario(A2, "T1059.001", "Windows"),
        _scenario(A3, "T1003", "windows"),
        _scenario(A4, "T1059", "windows"),
        _scenario(A5, "T1005", None),
    ]


def test_exact_attack_platform_reconciliation_and_end_to_end_states() -> None:
    result = build_reconciliation(
        _anvilogic_fixture(),
        _attackiq_fixture(),
        blank_template_id=TEMPLATE,
        allow_partial=True,
    )

    rows = result["crosswalk"]
    subtechnique = next(
        row
        for row in rows
        if row["identifier_id"] == "TI-1" and row["stage_order"] == 1
    )
    assert subtechnique["matching_scenario_ids"] == [A1, A2]
    assert A4 in subtechnique["review_only_scenario_ids"]
    assert subtechnique["status"] == "covered"

    linux = next(
        row
        for row in rows
        if row["identifier_id"] == "TI-2"
        and row["attack_id"] == "T1003"
        and row["platform"] == "linux"
    )
    assert linux["status"] == "gap"
    missing_metadata = [row for row in rows if row["status"] == "needs_metadata"]
    assert {row["identifier_id"] for row in missing_metadata} == {"TI-3", "TI-4"}

    assessment = result["assessment_plan"]["assessments"][0]
    assert assessment["name"] == "[AVL] TS-1 - Synthetic chain"
    assert [test["name"] for test in assessment["tests"]] == [
        "[Stage 01] Execute",
        "[Stage 02] Repeat",
    ]
    assert assessment["tests"][0]["scenario_ids"] == [A1, A2, A3]
    assert assessment["tests"][1]["scenario_ids"] == [A1, A2]
    assert result["apply_plan"]["deferred_scenario_ids"] == ["TS-2"]
    assert len(result["apply_plan"]["assessments"]) == 1

    work_items = result["daybreak_work_items"]
    assert work_items
    assert all(item["automatic_upload"] is False for item in work_items)
    assert all(item["model"] == "gpt-daybreak-blue-latest" for item in work_items)
    assert all(item["prompt_packet_path"].startswith("daybreak_packets/") for item in work_items)
    assert not {"TI-3", "TI-4"} & {item["identifier"]["id"] for item in work_items}
    assert "example-secret" not in json.dumps(work_items)
    assert result["coverage_summary"]["counts"]["deferred_assessments"] == 1


def test_partial_plan_requires_explicit_allow_partial() -> None:
    with pytest.raises(ReconciliationError, match="--allow-partial"):
        build_reconciliation(
            _anvilogic_fixture(),
            _attackiq_fixture(),
            blank_template_id=TEMPLATE,
            allow_partial=False,
        )


def test_unknown_source_platform_is_a_gap_and_work_item_not_coverage() -> None:
    source = _anvilogic_fixture()[:1]
    identifier = source[0]["stages"][0]["identifiers"][0]
    identifier["platforms"] = ["Unclassified Appliance"]

    result = build_reconciliation(
        source,
        _attackiq_fixture(),
        blank_template_id=TEMPLATE,
        allow_partial=True,
    )

    row = next(item for item in result["crosswalk"] if item["identifier_id"] == "TI-1")
    assert row["platform"] == ""
    assert row["platform_raw"] == "Unclassified Appliance"
    assert row["status"] == "gap"
    work_item = next(
        item for item in result["daybreak_work_items"] if item["identifier"]["id"] == "TI-1"
    )
    assert work_item["platform"] == {
        "canonical": None,
        "source": "Unclassified Appliance",
    }


def test_attack_tags_must_be_structured_and_platforms_are_canonical() -> None:
    nested = _scenario(A1, "T1059.001", "windows")
    unstructured = _scenario(A2, "T1059.001", "windows", nested=False)

    assert extract_attack_ids_from_tags(nested) == {"T1059.001"}
    assert extract_attack_ids_from_tags(unstructured) == {"T1059.001"}
    assert canonical_platform("Microsoft Windows") == "windows"
    assert canonical_platform("not-a-platform") is None


@pytest.mark.parametrize(
    ("attackiq_platform", "canonical"),
    [
        ("amazon", "linux"),
        ("centos", "linux"),
        ("debian", "linux"),
        ("fedora", "linux"),
        ("osx", "macos"),
        ("redhat", "linux"),
        ("suse", "linux"),
        ("ubuntu", "linux"),
    ],
)
def test_attackiq_runtime_platforms_use_canonical_families(
    attackiq_platform: str,
    canonical: str,
) -> None:
    assert canonical_platform(attackiq_platform) == canonical


@pytest.mark.parametrize(
    ("source_platform", "attackiq_platform"),
    [("Linux", "ubuntu"), ("macOS", "osx")],
)
def test_runtime_platform_aliases_provide_same_platform_coverage(
    source_platform: str,
    attackiq_platform: str,
) -> None:
    source = _anvilogic_fixture()[:1]
    source[0]["stages"][0]["identifiers"] = [
        _identifier("TI-runtime", ["T1059.001"], [source_platform])
    ]
    source[0]["stages"] = source[0]["stages"][:1]

    result = build_reconciliation(
        source,
        [_scenario(A1, "T1059.001", attackiq_platform)],
        blank_template_id=TEMPLATE,
        allow_partial=True,
    )

    assert result["crosswalk"][0]["status"] == "covered"
    assert result["crosswalk"][0]["matching_scenario_ids"] == [A1]


def test_daybreak_review_transitions_are_explicit() -> None:
    item = {"review_status": "pending"}
    item = transition_review_state(item, "in_review")
    item = transition_review_state(item, "approved")
    item = transition_review_state(item, "promoted")

    assert item["review_status"] == "promoted"
    with pytest.raises(ReconciliationError, match="Invalid"):
        transition_review_state(item, "approved")


def test_reconciliation_outputs_are_private_and_hash_deterministic(tmp_path: Path) -> None:
    source_path = tmp_path / "source.jsonl"
    scenarios_path = tmp_path / "scenarios.json"
    source_path.write_text("fixture", encoding="utf-8")
    scenarios_path.write_text("fixture", encoding="utf-8")
    result = build_reconciliation(
        _anvilogic_fixture(),
        _attackiq_fixture(),
        blank_template_id=TEMPLATE,
        allow_partial=True,
    )

    first = write_reconciliation(
        tmp_path / "plan-a",
        result,
        anvilogic_export=source_path,
        attackiq_export=scenarios_path,
    )
    second = write_reconciliation(
        tmp_path / "plan-b",
        result,
        anvilogic_export=source_path,
        attackiq_export=scenarios_path,
    )

    assert first == second
    assert stat.S_IMODE((tmp_path / "plan-a").stat().st_mode) == 0o700
    for relative in first["outputs"]:
        assert stat.S_IMODE((tmp_path / "plan-a" / relative).stat().st_mode) == 0o600
    assert first["terminal_state_counts"]["deferred"] == 1
    assert any(
        item["kind"] == "mapping" and item["identifier_id"] == "TI-2"
        for item in first["terminal_records"]
    )
    assert any(
        item == {"kind": "scenario", "scenario_id": "TS-2", "status": "deferred"}
        for item in first["terminal_records"]
    )
