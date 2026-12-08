"""Exercise missing-only recovery without contacting or mutating a tenant."""

import copy
import hashlib
import json
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tag_worker  # noqa: E402
import tagging  # noqa: E402
from content import PROFILES  # noqa: E402
from tagging import Recovery, atomic_json, read_relations, required  # noqa: E402
from tenant import Tenant  # noqa: E402


def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "https://fixture.invalid/" + label))


class FakeTenant:
    def __init__(self, directory, apply=True):
        self.directory = directory
        self.apply = apply
        self.state = {
            "scenarios": {
                p["key"]: {
                    "id": uid(p["key"]),
                    "template_id": uid("template/" + p["key"]),
                    "tracker_id": uid("tracker/" + p["key"]),
                    "upload_sha1": "fixture-sha1",
                    "name": p["name"],
                }
                for p in PROFILES
            }
        }
        self.tags = {
            category + "/" + label: uid(category + "/" + label)
            for p in PROFILES
            for category, label in required(p)
        }
        self.taxonomy = [
            dict(id=value, tag_set_name=key.split("/")[0], name=key.split("/")[1])
            for key, value in self.tags.items()
        ]
        self.actual = {
            p["key"]: {self.tags[c + "/" + label] for c, label in required(p)} for p in PROFILES
        }
        self.unrelated = uid("unrelated")
        self.actual[PROFILES[0]["key"]].add(self.unrelated)
        self.writes = []
        self.previews = []
        self.pending_read = None
        self.failure = None
        self.preview_failure = None
        self.identity_failure = None
        self.incomplete = False
        self.skip_later = False

    def read(self, key, argv, **_kwargs):
        if argv[:2] == ["scenarios", "show"]:
            owned = next(r for r in self.state["scenarios"].values() if r["id"] == argv[2])
            result = dict(
                id=owned["id"],
                name=owned["name"],
                scenario_template={
                    "id": owned["template_id"],
                    "name": owned["name"],
                    "descriptor_json": {"trackerId": owned["tracker_id"]},
                    "zip_file_sha1": owned["upload_sha1"],
                },
            )
            if self.identity_failure:
                result[self.identity_failure] = "unowned"
            return result
        if argv[:2] == ["scenarios", "tag"]:
            scenario, tag = argv[2], argv[4]
            profile = next(p for p in PROFILES if uid(p["key"]) == scenario)
            if "--apply" not in argv:
                self.previews.append((scenario, tag))
                body = dict(content_type="scenario", object_id=scenario, tag=tag)
                plan = dict(
                    operation_id="v1_tagged_items_create",
                    json_body=body,
                    query_params=body,
                    path_params={},
                )
                if self.preview_failure:
                    plan[self.preview_failure] = "unreviewed"
                return plan
            ledger = json.loads((self.directory / "tagging-recovery-ledger.json").read_text())
            assert ledger["pending"]["scenario_id"] == scenario
            assert ledger["pending"]["tag_id"] == tag
            assert all(
                any(r["scenario_id"] == sid and r["tag_id"] == tid for r in ledger["confirmed"])
                for sid, tid in self.writes
            )
            self.writes.append((scenario, tag))
            if self.failure == "unresolved":
                raise RuntimeError("private fixture failure")
            if self.failure == "delayed":
                self.pending_read = (profile["key"], tag)
                raise subprocess.TimeoutExpired("fixture", 120)
            self.actual[profile["key"]].add(tag)
            if self.failure == "committed_error":
                raise RuntimeError("private fixture timeout")
            return {"action": "created"}
        if argv[:2] == ["call", "v1_tagged_items_list"]:
            params = {
                value.split("=", 1)[0]: value.split("=", 1)[1]
                for value in argv
                if isinstance(value, str) and "=" in value
            }
            ids = params["object_ids"].split(",")
            if key.startswith("tag-recovery-pending") and self.pending_read:
                pkey, tag = self.pending_read
                self.actual[pkey].add(tag)
                self.pending_read = None
            if key.startswith("tag-recovery-write-before") and self.skip_later:
                for scenario, tag in self.previews:
                    pkey = next(p["key"] for p in PROFILES if uid(p["key"]) == scenario)
                    self.actual[pkey].add(tag)
            records = [
                dict(
                    id=uid(pkey + "/" + tag),
                    content_type="scenario",
                    object_id=uid(pkey),
                    tag_id=tag,
                )
                for pkey, tags in self.actual.items()
                if uid(pkey) in ids
                for tag in tags
            ]
            return dict(count=len(records) + int(self.incomplete), next=None, results=records)
        raise AssertionError("Unexpected command")


@pytest.fixture
def setup(tmp_path):
    tenant = FakeTenant(tmp_path)
    expected = [
        (p["key"], tenant.tags[c + "/" + label]) for p in PROFILES for c, label in required(p)
    ]
    for pkey, tag in expected[:2]:
        tenant.actual[pkey].remove(tag)
    atomic_json(tmp_path / "tagging-state.json", {"tags": tenant.tags, "relations": {}})
    return tenant, Recovery(tenant, tenant.taxonomy)


def test_offline_previews_cover_all_missing_pairs_and_never_apply(setup):
    tenant, recovery = setup
    tenant.apply = False
    recovery.run()
    preview = json.loads((tenant.directory / "tagging-recovery-preview.json").read_text())
    assert preview["expected"] == 236
    assert preview["present"] == 234
    assert len(preview["missing"]) == 2
    assert len(tenant.previews) == 2
    assert not tenant.writes
    assert not recovery.ledger_path.exists()


def test_real_cli_preview_needs_no_auth_or_network(tmp_path, monkeypatch):
    tenant = Tenant(Path(sys.executable).with_name("attackiq"), tmp_path, False)
    monkeypatch.setenv("ATTACKIQ_BASE_URL", "https://unused.invalid")
    monkeypatch.delenv("ATTACKIQ_ACCOUNT_TOKEN", raising=False)
    monkeypatch.delenv("ATTACKIQ_JWT", raising=False)
    # This calls the existing CLI's local preview, not a network service.
    recovery = object.__new__(Recovery)
    recovery.tenant = tenant
    pair = {"scenario_id": uid("scenario"), "tag_id": uid("tag")}
    assert len(recovery.preview(pair, 0)) == 64


@pytest.mark.parametrize("failure", ["id", "name", "scenario_template"])
def test_owned_identity_checked_before_any_preview_or_write(setup, failure):
    tenant, recovery = setup
    tenant.identity_failure = failure
    with pytest.raises(RuntimeError, match="identity"):
        recovery.run()
    assert tenant.writes == tenant.previews == []


def test_missing_owned_scenario_fails_closed(setup):
    tenant, _ = setup
    tenant.state["scenarios"].pop(PROFILES[-1]["key"])
    with pytest.raises(RuntimeError, match="All owned"):
        Recovery(tenant, tenant.taxonomy)


@pytest.mark.parametrize("failure", ["missing", "ambiguous", "saved_mismatch", "pagination"])
def test_all_tags_must_resolve_before_reads(setup, failure):
    tenant, _ = setup
    taxonomy = copy.deepcopy(tenant.taxonomy)
    if failure == "missing":
        taxonomy.pop()
    elif failure == "ambiguous":
        taxonomy.append(dict(taxonomy[0], id=uid("ambiguous")))
    elif failure == "saved_mismatch":
        taxonomy[0]["id"] = uid("mismatch")
    else:
        taxonomy = dict(
            count=len(taxonomy) + 1, next="https://fixture.invalid/?page=2", results=taxonomy
        )
    with pytest.raises(RuntimeError):
        Recovery(tenant, taxonomy)
    assert not tenant.previews


@pytest.mark.parametrize("field", ["operation_id", "json_body", "query_params", "path_params"])
def test_preview_validation_blocks_apply(setup, field):
    tenant, recovery = setup
    tenant.preview_failure = field
    with pytest.raises(RuntimeError, match="preview"):
        recovery.run()
    assert not tenant.writes


def test_sequential_writes_and_complete_verification_preserve_unrelated_tags(setup):
    tenant, recovery = setup
    atomic_json(tenant.directory / "review-checkpoint.json", {"baseline": "not run"})
    recovery.run()
    assert len(tenant.writes) == 2
    assert recovery.ledger["pending"] is None
    assert len(recovery.ledger["confirmed"]) == 2
    assert tenant.unrelated in tenant.actual[PROFILES[0]["key"]]
    assert json.loads((tenant.directory / "tagging-verification.json").read_text()) == {
        "verified": True,
        "scenarios": 28,
        "relations": 236,
    }
    checkpoint = json.loads((tenant.directory / "review-checkpoint.json").read_text())
    assert checkpoint["tagging_receipt_complete"]
    assert checkpoint["baseline"] == "not run"
    assert all(row["complete"] for row in checkpoint["tagging"].values())
    assert recovery.ledger_path.stat().st_mode & 0o777 == 0o600
    recovery.run()
    assert len(tenant.writes) == 2  # A complete restart is read-only.


def test_skip_association_that_appears_after_preview(setup):
    tenant, recovery = setup
    tenant.skip_later = True
    recovery.run()
    assert not tenant.writes


@pytest.mark.parametrize("failure", ["delayed", "committed_error"])
def test_timeout_readback_recovers_without_post_retry(setup, failure):
    tenant, recovery = setup
    tenant.failure = failure
    recovery.run()
    assert len(tenant.writes) == 2
    assert len(set(tenant.writes)) == 2


def test_unresolved_operation_blocks_writes_and_restart(setup, monkeypatch):
    tenant, recovery = setup
    tenant.failure = "unresolved"
    elapsed = [0]
    sleeps = []
    monkeypatch.setattr(tagging.time, "monotonic", lambda: elapsed[0])

    def sleep(seconds):
        sleeps.append(seconds)
        elapsed[0] += seconds

    monkeypatch.setattr(tagging.time, "sleep", sleep)
    with pytest.raises(RuntimeError, match="unresolved"):
        recovery.run()
    assert sleeps == [30] * 30
    assert len(tenant.writes) == 1
    assert not json.loads((tenant.directory / "tagging-verification.json").read_text())["verified"]
    restarted = Recovery(tenant, tenant.taxonomy)
    with pytest.raises(RuntimeError, match="unresolved"):
        restarted.run()
    assert len(tenant.writes) == 1
    assert restarted.ledger["pending"]


def test_restart_recovers_crash_after_successful_post(setup):
    tenant, recovery = setup
    pair = recovery.expected()[0]
    tenant.actual[PROFILES[0]["key"]].add(pair["tag_id"])
    recovery.ledger["pending"] = pair
    atomic_json(recovery.ledger_path, recovery.ledger)
    Recovery(tenant, tenant.taxonomy).run()
    assert len(tenant.writes) == 1  # Only the other missing pair is sent.


def test_uncertain_previous_bulk_blocks_apply_but_allows_preview(setup):
    tenant, recovery = setup
    atomic_json(tenant.directory / "tag-bulk-shiny-body.json", {"data": ["fixture"]})
    with pytest.raises(RuntimeError, match="audit or support"):
        recovery.run()
    assert len(tenant.previews) == 2
    assert not tenant.writes
    assert json.loads((tenant.directory / "tagging-recovery-preview.json").read_text())[
        "write_blocker"
    ]


def test_terminal_support_evidence_must_bind_prior_body(setup):
    tenant, recovery = setup
    body = tenant.directory / "tag-bulk-shiny-body.json"
    evidence = tenant.directory / "support.txt"
    atomic_json(body, {"data": ["fixture"]})
    evidence.write_text("Fixture support case: prior request failed terminally.")
    receipt = {
        "requests": [
            {
                "body_sha256": hashlib.sha256(body.read_bytes()).hexdigest(),
                "status": "failed",
                "source": "support",
                "reference": "fixture-case",
                "evidence_file": evidence.name,
                "evidence_sha256": hashlib.sha256(evidence.read_bytes()).hexdigest(),
            }
        ]
    }
    atomic_json(tenant.directory / "tagging-bulk-status.json", receipt)
    recovery.run()
    assert len(tenant.writes) == 2
    evidence.write_text("Changed evidence")
    with pytest.raises(RuntimeError, match="evidence"):
        tagging.bulk_evidence(tenant.directory)


def test_incomplete_readback_blocks_all_writes(setup):
    tenant, recovery = setup
    tenant.incomplete = True
    with pytest.raises(RuntimeError, match="incomplete"):
        recovery.run()
    assert not tenant.previews


@pytest.mark.parametrize("fault", [None, "count", "next", "duplicate", "truncated"])
def test_relation_pagination_is_complete_and_bounded(setup, monkeypatch, fault):
    tenant, recovery = setup
    owned = next(iter(recovery.scenarios.values()))
    pages = [
        dict(
            count=2,
            next="https://fixture.invalid/v1/tagged_items?page=2",
            results=[
                dict(id=uid("r1"), tag_id=uid("t1"), content_type="scenario", object_id=owned["id"])
            ],
        ),
        dict(
            count=2,
            next=None,
            results=[
                dict(id=uid("r2"), tag_id=uid("t2"), content_type="scenario", object_id=owned["id"])
            ],
        ),
    ]
    if fault == "count":
        pages[1]["count"] = 3
    elif fault == "next":
        pages[0]["next"] = "https://fixture.invalid/?page=1"
    elif fault == "duplicate":
        pages[1]["results"][0]["id"] = uid("r1")
    elif fault == "truncated":
        pages[1]["results"] = []
    calls = []

    def read(_key, argv):
        calls.append(argv)
        return pages.pop(0)

    monkeypatch.setattr(tenant, "read", read)
    if fault:
        with pytest.raises(RuntimeError):
            read_relations(tenant, recovery.scenarios, "fixture")
    else:
        assert len(read_relations(tenant, recovery.scenarios, "fixture")) == 2
        assert "page=2" in calls[-1]
        assert all("content_type=scenario" in argv for argv in calls)


def test_final_verification_cannot_write_success_receipt_for_partial_campaign(setup, monkeypatch):
    tenant, recovery = setup
    snapshot = recovery.snapshot

    def read(key):
        result = snapshot(key)
        if key == "tag-recovery-final":
            pair = recovery.expected()[-1]
            result[pair["scenario_id"]].remove(pair["tag_id"])
        return result

    monkeypatch.setattr(recovery, "snapshot", read)
    with pytest.raises(RuntimeError, match="Complete campaign"):
        recovery.run()
    assert not json.loads((tenant.directory / "tagging-verification.json").read_text())["verified"]


def test_kernel_lock_prevents_overlapping_driver(tmp_path):
    with (
        tagging.recovery_lock(tmp_path),
        pytest.raises(RuntimeError, match="holds"),
        tagging.recovery_lock(tmp_path),
    ):
        pytest.fail("Second driver acquired the lock")


@pytest.mark.parametrize("complete", [True, False])
def test_monitor_reports_progress_without_starting_writes(setup, monkeypatch, complete):
    tenant, recovery = setup
    if complete:
        for pair in recovery.expected():
            pkey = next(p["key"] for p in PROFILES if uid(p["key"]) == pair["scenario_id"])
            tenant.actual[pkey].add(pair["tag_id"])
    taxonomy = tenant.directory / "taxonomy.json"
    atomic_json(taxonomy, tenant.taxonomy)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "monitor",
            "--cli",
            "unused-cli",
            "--directory",
            str(tenant.directory),
            "--taxonomy",
            str(taxonomy),
        ],
    )

    def factory(_cli, _directory, apply):
        assert apply is False
        return tenant

    elapsed = [0]
    monkeypatch.setattr(tag_worker, "Tenant", factory)
    monkeypatch.setattr(tag_worker.time, "monotonic", lambda: elapsed[0])
    monkeypatch.setattr(
        tag_worker.time, "sleep", lambda seconds: elapsed.__setitem__(0, elapsed[0] + seconds)
    )
    tag_worker.main()
    status = json.loads((tenant.directory / "tag-worker-status.json").read_text())
    assert status["writes_started"] is False
    assert status["executions_started"] is False
    assert not tenant.writes
    assert not tenant.previews
    assert ("final verification" if complete else "stalled") in status["state"]


def test_delayed_timeout_checks_are_read_only_at_thirty_second_intervals(setup, monkeypatch):
    tenant, recovery = setup
    tenant.failure = "delayed"
    read = tenant.read
    delayed_checks = [0]
    elapsed = [0]
    sleeps = []

    def delayed(key, argv, **kwargs):
        if argv[:2] == ["call", "v1_tagged_items_list"] and tenant.pending_read:
            assert "process_timeout" in kwargs
            if delayed_checks[0] % 4 != 3:
                pending = tenant.pending_read
                tenant.pending_read = None
                result = read(key, argv, **kwargs)
                tenant.pending_read = pending
                delayed_checks[0] += 1
                return result
            delayed_checks[0] += 1
        return read(key, argv, **kwargs)

    def sleep(seconds):
        sleeps.append(seconds)
        elapsed[0] += seconds

    monkeypatch.setattr(tenant, "read", delayed)
    monkeypatch.setattr(tagging.time, "monotonic", lambda: elapsed[0])
    monkeypatch.setattr(tagging.time, "sleep", sleep)
    recovery.run()
    assert sleeps == [30] * 6
    assert len(tenant.writes) == 2
    assert recovery.ledger["pending"] is None


def test_pending_deadline_bounds_subprocess_reads(setup, monkeypatch):
    tenant, recovery = setup
    recovery.ledger["pending"] = recovery.expected()[0]
    elapsed = [0]
    timeouts = []

    def read(_key, _argv, *, process_timeout):
        timeouts.append(process_timeout)
        elapsed[0] += process_timeout
        raise subprocess.TimeoutExpired("read-only-fixture", process_timeout)

    monkeypatch.setattr(tenant, "read", read)
    monkeypatch.setattr(tagging.time, "monotonic", lambda: elapsed[0])
    with pytest.raises(RuntimeError, match="unresolved"):
        recovery.confirm_pending()
    assert timeouts == [900]
    assert recovery.ledger["pending"]
    assert not tenant.writes


def test_saved_unrelated_tags_must_survive_restart(setup):
    tenant, recovery = setup
    recovery.ledger["baseline_tags"] = {
        uid(key): sorted(tags) for key, tags in tenant.actual.items()
    }
    tenant.actual[PROFILES[0]["key"]].remove(tenant.unrelated)
    with pytest.raises(RuntimeError, match="unrelated tags disappeared"):
        recovery.run()
    assert not tenant.writes
