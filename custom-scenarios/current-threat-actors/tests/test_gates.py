"""Guard critical deployment and preflight boundaries."""

import ast
import hashlib
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tenant as tenant_module  # noqa: E402
from aws_foundation import template, validate_foundation  # noqa: E402
from content import PROFILES, patch, slug  # noqa: E402
from preflight import FIELDS, check  # noqa: E402
from tag_worker import coverage  # noqa: E402
from tagging import required  # noqa: E402
from tenant import Tenant, relation_id  # noqa: E402


def test_foundation_contains_no_charged_or_public_resources():
    value = template()
    assert validate_foundation(value)
    assert not any(
        r["Type"]
        in [
            "AWS::EC2::Instance",
            "AWS::EC2::NatGateway",
            "AWS::EC2::VPCEndpoint",
            "AWS::EC2::InternetGateway",
            "AWS::EC2::EIP",
        ]
        for r in value["Resources"].values()
    )


@pytest.mark.parametrize("change", ["compute", "egress", "public_ip"])
def test_foundation_rejects_unreviewed_network_changes(change):
    document = template()
    if change == "compute":
        document["Resources"]["Compute"] = {"Type": "AWS::EC2::Instance"}
    elif change == "egress":
        document["Resources"]["RunnerSecurityGroup"]["Properties"]["SecurityGroupEgress"] = [
            {"IpProtocol": "-1", "CidrIp": "0.0.0.0/0"}
        ]
    else:
        document["Resources"]["PrivateSubnet"]["Properties"]["MapPublicIpOnLaunch"] = True
    with pytest.raises(ValueError):
        validate_foundation(document)


def test_assembly_rejects_invalid_template_before_network(tmp_path, monkeypatch):
    tenant = Tenant(Path("unused-cli"), tmp_path, True)

    def never_read(*_args):
        raise AssertionError("Invalid template must be rejected before network access")

    monkeypatch.setattr(tenant, "read", never_read)
    with pytest.raises(RuntimeError, match="template UUID"):
        tenant.assemble(upload_content=False, template_id="not-a-uuid")


@pytest.mark.parametrize("apply", [False, True])
@pytest.mark.parametrize("failure", ["wrong_id", "nonempty", "pagination", "missing_results"])
def test_assembly_rejects_unverified_template_before_mutation(
    tmp_path, monkeypatch, apply, failure
):
    template_id = "11111111-1111-4111-8111-111111111111"
    tenant = Tenant(Path("unused-cli"), tmp_path, apply)
    detail = {"id": template_id, "num_tests": 0}
    tests = {"results": [], "next": None}
    if failure == "wrong_id":
        detail["id"] = "22222222-2222-4222-8222-222222222222"
    elif failure == "nonempty":
        tests["results"] = [{"id": "unexpected-test"}]
    elif failure == "pagination":
        tests["next"] = "https://tenant.invalid/next"
    else:
        tests = {}

    def read(key, _args):
        if key == "assembly-template":
            return detail
        if key == "assembly-template-tests":
            return tests
        raise AssertionError("Unverified template must stop before assembly")

    monkeypatch.setattr(tenant, "read", read)
    with pytest.raises(RuntimeError, match="verified empty"):
        tenant.assemble(upload_content=False, template_id=template_id)


def test_preflight_without_live_evidence_cannot_be_ready():
    result = check({})
    assert result["ready"] is False
    assert result["high_fidelity_enabled"] is False
    assert result["execution_performed"] is False


@pytest.mark.parametrize("timestamp", [None, 1, {}, "invalid", "2026-10-05T00:00:00"])
def test_invalid_preflight_timestamp_fails_without_exception(timestamp):
    result = check({"checked_at": timestamp})
    assert not result["ready"]
    assert "Timestamp missing or invalid" in result["failures"]


def test_stale_evidence_fails_even_with_approval_flags():
    fields = [
        "application_reachability",
        "snapshots_verified",
        "synthetic_data_verified",
        "sinkhole_resolution_verified",
        "public_egress_blocked",
        "log_forwarding_verified",
        "clock_sync_verified",
        "cleanup_verified",
        "agents_active_verified",
        "asset_ownership_verified",
    ]
    evidence = {field: True for field in fields}
    evidence["checked_at"] = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    result = check(evidence)
    assert result["ready"] is False
    assert any("15 minutes" in failure for failure in result["failures"])


def test_boolean_assertions_without_per_control_evidence_fail():
    evidence = {field: True for field in FIELDS}
    evidence["checked_at"] = datetime.now(timezone.utc).isoformat()
    evidence["assessment_asset_ids"] = {
        key: ["11111111-1111-4111-8111-111111111111"] for key in ["shiny", "clop", "spider"]
    }
    evidence["evidence_files"] = ["a-placeholder"]
    result = check(evidence)
    assert not result["ready"]
    assert any("evidence-file" in failure for failure in result["failures"])


def test_nested_and_flat_tenant_relations_are_supported():
    assert relation_id({"id": "example-id", "private_field": "not-used"}) == "example-id"
    assert relation_id("example-id") == "example-id"


def test_generated_phase_names_are_unique_literals(tmp_path):
    names = []
    for profile in PROFILES:
        folder = tmp_path / slug(profile["name"])
        folder.mkdir()
        patch(tmp_path, profile)
        tree = ast.parse((folder / "campaign_phase.py").read_text())
        phase = next(node for node in tree.body if isinstance(node, ast.ClassDef))
        subject = next(
            node.value
            for node in phase.body
            if isinstance(node, ast.Assign) and node.targets[0].id == "Subject"
        )
        name = ast.literal_eval(subject)
        assert name == profile["name"] + " phase"
        names.append(name)
    assert len(set(names)) == len(PROFILES)


@pytest.mark.parametrize("matching_hash", [True, False])
def test_partial_upload_recovery_requires_reviewed_archive(tmp_path, monkeypatch, matching_hash):
    profile = PROFILES[0]
    archive = tmp_path / "reviewed.zip"
    archive.write_bytes(b"private synthetic archive fixture")
    package = {"path": str(archive), "sha256": "reviewed-hash"}
    monkeypatch.setattr(
        tenant_module,
        "inspect_package",
        lambda *_args: {"sha256": "reviewed-hash", "tracker_id": "reviewed-tracker"},
    )
    tenant = Tenant(Path("unused-cli"), tmp_path, True)
    scenario = "11111111-1111-4111-8111-111111111111"
    template = {
        "id": "22222222-2222-4222-8222-222222222222",
        "name": profile["name"],
        "scenario_instance": scenario,
        "descriptor_json": {"trackerId": "reviewed-tracker"},
        "zip_file_sha1": hashlib.sha1(archive.read_bytes()).hexdigest() if matching_hash else "bad",
    }
    monkeypatch.setattr(
        tenant,
        "read",
        lambda *_args: [{"id": scenario, "name": profile["name"], "scenario_template": template}],
    )

    def never_upload(*_args, **_kwargs):
        raise AssertionError("Recovery must not send a second upload")

    monkeypatch.setattr(tenant, "mutate", never_upload)
    if matching_hash:
        assert tenant.upload(profile, package) == scenario
        assert tenant.state["scenarios"][profile["key"]]["provenance"] == "catalog-recovered"
    else:
        with pytest.raises(RuntimeError, match="fingerprint mismatch"):
            tenant.upload(profile, package)
        assert tenant.state["scenarios"] == {}


@pytest.mark.parametrize("owned", [True, False])
def test_bulk_tag_preview_rejects_unowned_scenarios(tmp_path, monkeypatch, owned):
    tenant = Tenant(Path("unused-cli"), tmp_path, False)
    scenario = "11111111-1111-4111-8111-111111111111"
    if owned:
        tenant.state["scenarios"]["synthetic-fixture"] = {"id": scenario}
    body = {"data": [{"content_type": "scenario", "object_id": scenario, "tag": "fixture-tag"}]}
    monkeypatch.setattr(
        tenant,
        "read",
        lambda *_args: {
            "method": "POST",
            "url": "https://tenant.invalid/v1/tagged_items/bulk_create",
            "body": body,
        },
    )
    if owned:
        assert (
            tenant.mutate(
                "bulk-preview",
                [],
                operation="v1_tagged_items_bulk_create_create",
                generic=True,
                expected_body=body,
            )
            is None
        )
        assert (tmp_path / "bulk-preview-review.json").exists()
    else:
        with pytest.raises(RuntimeError, match="owned custom"):
            tenant.mutate(
                "bulk-preview",
                [],
                operation="v1_tagged_items_bulk_create_create",
                generic=True,
                expected_body=body,
            )
        assert not (tmp_path / "bulk-preview-review.json").exists()


def test_tag_worker_does_not_count_unrelated_objects_or_partial_metadata():
    state = {"scenarios": {p["key"]: {"id": p["key"]} for p in PROFILES}}
    tags = {
        category + "/" + label: category + "/" + label
        for p in PROFILES
        for category, label in required(p)
    }
    records = [
        {"content_type": "asset", "object_id": PROFILES[0]["key"], "tag_id": tag}
        for tag in tags.values()
    ]
    assert all(row["present"] == 0 for row in coverage(records, state, tags).values())
    for profile in PROFILES:
        for category, label in required(profile):
            records.append(
                {
                    "content_type": "scenario",
                    "object_id": profile["key"],
                    "tag_id": tags[category + "/" + label],
                }
            )
    assert all(row["complete"] for row in coverage(records, state, tags).values())
    records.pop()
    assert coverage(records, state, tags)["spider"]["complete"] is False
