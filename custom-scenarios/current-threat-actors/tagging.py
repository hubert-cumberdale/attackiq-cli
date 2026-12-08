"""Recover owned campaign tags with reviewed, sequential, dry-run-first CLI writes."""

import argparse
import fcntl
import hashlib
import json
import os
import subprocess
import tempfile
import time
import uuid
from contextlib import contextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from content import PROFILES
from tenant import Tenant, relation_id

from attackiq_cli.config import effective_base_url, load_config

ACTORS = {"shiny": "ShinyHunters", "clop": "CL0P", "spider": "Scattered Spider"}


def required(profile):
    tags = [
        ("Threat Group", ACTORS[profile["actor"]]),
        ("uncategorized", "campaign-2026" if profile["actor"] == "shiny" else "campaign-2025"),
        ("Validation Type", "benign-default"),
        ("Validation Type", "synthetic-only"),
        ("Supported Platform", "Ubuntu"),
        ("Supported Platform", "Debian"),
    ]
    if profile["action"] != "compress":
        tags.append(("Supported Platform", "Windows"))
    for technique in profile["techniques"]:
        tags.append(
            ("ATT&CK Subtechniques" if "." in technique else "ATT&CK Techniques", technique)
        )
    return tags


def atomic_json(path, value):
    """Persist private state before a POST; replacement survives process interruption."""
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


@contextmanager
def recovery_lock(directory):
    # A kernel lock releases on crashes; a second driver cannot overlap a POST.
    fd = os.open(directory / "tagging-recovery.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(fd, "w") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Another tagging recovery driver holds the private lock") from None
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def identifier(value):
    try:
        return str(uuid.UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise RuntimeError("Expected a resolved UUID in private campaign state") from None


def owned_scenarios(state):
    scenarios = state.get("scenarios", {})
    if set(scenarios) != {p["key"] for p in PROFILES}:
        raise RuntimeError("All owned campaign scenarios must be present")
    ids = []
    for profile in PROFILES:
        owned = scenarios[profile["key"]]
        ids.append(identifier(owned.get("id")))
        identifier(owned.get("template_id"))
        identifier(owned.get("tracker_id"))
        if owned.get("name") != profile["name"] or not owned.get("upload_sha1"):
            raise RuntimeError("Owned campaign provenance is incomplete")
    if len(set(ids)) != len(ids):
        raise RuntimeError("Owned scenario IDs must be unique")
    return scenarios


def resolve_tags(payload, saved):
    if isinstance(payload, dict):
        if payload.get("next") or payload.get("count") != len(payload.get("results", [])):
            raise RuntimeError("Taxonomy readback is incomplete")
        catalog = payload.get("results")
    else:
        catalog = payload
    if not isinstance(catalog, list) or any(not isinstance(row, dict) for row in catalog):
        raise RuntimeError("Taxonomy readback is malformed")
    tags = {}
    for category, label in sorted({pair for p in PROFILES for pair in required(p)}):
        key = category + "/" + label
        matches = {
            identifier(row.get("id"))
            for row in catalog
            if row.get("tag_set_name") == category
            and label.casefold()
            in [str(row.get("name", "")).casefold(), str(row.get("display_name", "")).casefold()]
        }
        if len(matches) != 1:
            raise RuntimeError("All expected tags must resolve uniquely before associations")
        tags[key] = matches.pop()
        if key in saved and saved[key] != tags[key]:
            raise RuntimeError("Resolved tag identity differs from the saved campaign state")
    if len(set(tags.values())) != len(tags):
        raise RuntimeError("Expected taxonomy tags must have distinct IDs")
    return tags


def check_identity(detail, owned):
    template = detail.get("scenario_template") if isinstance(detail, dict) else None
    if not isinstance(template, dict) or (
        detail.get("id") != owned["id"]
        or detail.get("name") != owned["name"]
        or template.get("id") != owned["template_id"]
        or template.get("name") != owned["name"]
        or template.get("descriptor_json", {}).get("trackerId") != owned["tracker_id"]
        or template.get("zip_file_sha1") != owned["upload_sha1"]
    ):
        raise RuntimeError("Live scenario identity differs from owned campaign provenance")


def read_relations(tenant, scenarios, key, *, deadline=None):
    """Read every page with fixed filters; never follow a server-supplied URL."""
    identifiers = ",".join(sorted(row["id"] for row in scenarios.values()))
    records, seen = [], set()
    expected_count = None
    for page in range(1, 101):
        read_options = {}
        if deadline is not None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError("Pending readback deadline reached")
            read_options["process_timeout"] = remaining
        payload = tenant.read(
            key + "-page-" + str(page),
            [
                "call",
                "v1_tagged_items_list",
                "--param",
                "content_type=scenario",
                "--param",
                "object_ids=" + identifiers,
                "--param",
                "page_size=200",
                "--param",
                "page=" + str(page),
                "--timeout",
                "120",
            ],
            **read_options,
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
            raise RuntimeError("Tag relation readback is incomplete")
        count = payload.get("count")
        if (
            type(count) is not int
            or count < 0
            or (expected_count is not None and count != expected_count)
        ):
            raise RuntimeError("Tag relation count changed during pagination; refresh readback")
        expected_count = count
        for row in payload["results"]:
            if not isinstance(row, dict) or not row.get("id") or row["id"] in seen:
                raise RuntimeError("Duplicate or malformed relation page")
            if row.get("content_type") != "scenario" or row.get("object_id") not in {
                scenario["id"] for scenario in scenarios.values()
            }:
                raise RuntimeError("Relation readback includes unowned objects")
            identifier(row.get("tag_id") or relation_id(row.get("tag")))
            seen.add(row["id"])
            records.append(row)
        following = payload.get("next")
        if not following:
            if len(records) != count:
                raise RuntimeError("Tag relation readback is incomplete")
            return records
        if not payload["results"] or not isinstance(following, str):
            raise RuntimeError("Malformed tag relation pagination")
        query = parse_qs(urlparse(following).query)
        if query.get("page") != [str(page + 1)]:
            raise RuntimeError("Unexpected next relation page")
    raise RuntimeError("Tag relation pagination limit reached")


def actual_tags(records, scenarios):
    actual = {row["id"]: set() for row in scenarios.values()}
    for row in records:
        actual[row["object_id"]].add(row.get("tag_id") or relation_id(row.get("tag")))
    return actual


def bulk_evidence(directory):
    bodies = sorted(directory.glob("tag-bulk-*-body.json"))
    if not bodies:
        return
    receipt = directory / "tagging-bulk-status.json"
    if not receipt.exists():
        raise RuntimeError("Prior bulk request needs terminal tenant audit or support evidence")
    records = json.loads(receipt.read_text()).get("requests", [])
    for body in bodies:
        digest = hashlib.sha256(body.read_bytes()).hexdigest()
        matching = [row for row in records if row.get("body_sha256") == digest]
        if len(matching) != 1:
            raise RuntimeError("Terminal bulk evidence must cover every prior request body")
        row = matching[0]
        evidence = directory / row.get("evidence_file", "")
        if (
            row.get("status") not in {"finished", "failed"}
            or row.get("source") not in {"tenant-audit", "support"}
            or not row.get("reference")
            or not evidence.is_file()
            or evidence.resolve() == receipt.resolve()
            or row.get("evidence_sha256") != hashlib.sha256(evidence.read_bytes()).hexdigest()
        ):
            raise RuntimeError("Prior bulk status lacks reviewed terminal audit/support evidence")


class Recovery:
    def __init__(self, tenant, taxonomy):
        self.tenant = tenant
        self.directory = tenant.directory
        self.scenarios = owned_scenarios(tenant.state)
        self.state_path = self.directory / "tagging-state.json"
        self.state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {}
        self.tags = resolve_tags(taxonomy, self.state.get("tags", {}))
        self.ledger_path = self.directory / "tagging-recovery-ledger.json"
        self.ledger = (
            json.loads(self.ledger_path.read_text())
            if self.ledger_path.exists()
            else {
                "version": 1,
                "pending": None,
                "confirmed": [],
                "baseline_tags": {},
            }
        )
        if self.ledger.get("version") != 1:
            raise RuntimeError("Unknown recovery ledger version")

    def snapshot(self, key):
        for profile in PROFILES:
            owned = self.scenarios[profile["key"]]
            detail = self.tenant.read(
                key + "-identity-" + profile["key"],
                [
                    "scenarios",
                    "show",
                    owned["id"],
                    "--timeout",
                    "120",
                ],
            )
            check_identity(detail, owned)
        actual = actual_tags(read_relations(self.tenant, self.scenarios, key), self.scenarios)
        baseline = self.ledger["baseline_tags"]
        if baseline and set(baseline) != set(actual):
            raise RuntimeError("Recovery baseline does not match owned scenario IDs")
        for scenario, tags in baseline.items():
            if not set(tags).issubset(actual[scenario]):
                raise RuntimeError("Previously present unrelated tags disappeared")
        return actual

    def expected(self):
        return [
            {
                "key": p["key"] + "/" + label,
                "scenario_id": self.scenarios[p["key"]]["id"],
                "tag_id": self.tags[category + "/" + label],
            }
            for p in PROFILES
            for category, label in required(p)
        ]

    def argv(self, pair):
        return [
            "scenarios",
            "tag",
            pair["scenario_id"],
            "--tag",
            pair["tag_id"],
            "--timeout",
            "120",
        ]

    def preview(self, pair, index):
        plan = self.tenant.read("tag-recovery-preview-" + str(index), self.argv(pair))
        body = {"content_type": "scenario", "object_id": pair["scenario_id"], "tag": pair["tag_id"]}
        if (
            plan.get("operation_id") != "v1_tagged_items_create"
            or plan.get("json_body") != body
            or plan.get("query_params") != body
            or plan.get("path_params") not in ({}, None)
        ):
            raise RuntimeError("Scenario tag preview differs from the reviewed owned pair")
        return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()

    def confirm_pending(self):
        pair = self.ledger["pending"]
        if not pair:
            return
        if {k: pair.get(k) for k in ("key", "scenario_id", "tag_id")} not in self.expected():
            raise RuntimeError("Pending operation differs from owned campaign state")
        deadline = time.monotonic() + 900
        owned = next(row for row in self.scenarios.values() if row["id"] == pair["scenario_id"])
        while True:
            try:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise RuntimeError("Pending readback deadline reached")
                # Read-only recovery after any uncertain CLI outcome, including a crash.
                check_identity(
                    self.tenant.read(
                        "tag-recovery-pending-identity",
                        [
                            "scenarios",
                            "show",
                            owned["id"],
                            "--timeout",
                            "120",
                        ],
                        process_timeout=remaining,
                    ),
                    owned,
                )
                selected = {"pending": owned}
                actual = actual_tags(
                    read_relations(
                        self.tenant, selected, "tag-recovery-pending", deadline=deadline
                    ),
                    selected,
                )
                baseline = self.ledger["baseline_tags"].get(owned["id"], [])
                if not set(baseline).issubset(actual[owned["id"]]):
                    raise RuntimeError("Previously present unrelated tags disappeared")
                if pair["tag_id"] in actual[pair["scenario_id"]]:
                    self.ledger["confirmed"].append(pair)
                    self.ledger["pending"] = None
                    atomic_json(self.ledger_path, self.ledger)
                    return
            except (RuntimeError, subprocess.TimeoutExpired):
                pass
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError("Pending association unresolved; no further writes permitted")
            time.sleep(min(30, remaining))

    def run(self):
        expected = self.expected()
        actual = self.snapshot("tag-recovery-before")
        missing = [p for p in expected if p["tag_id"] not in actual[p["scenario_id"]]]
        previews = [
            dict(pair, preview_sha256=self.preview(pair, i)) for i, pair in enumerate(missing)
        ]
        blocked = None
        try:
            bulk_evidence(self.directory)
        except RuntimeError as exc:
            blocked = str(exc)
        atomic_json(
            self.directory / "tagging-recovery-preview.json",
            {
                "expected": len(expected),
                "present": len(expected) - len(missing),
                "missing": previews,
                "write_blocker": blocked,
                "pending": self.ledger["pending"],
                "executions_started": False,
            },
        )
        checkpoint_path = self.directory / "review-checkpoint.json"
        if checkpoint_path.exists():
            checkpoint = json.loads(checkpoint_path.read_text())
            checkpoint["tagging"] = {}
            for actor in ACTORS:
                pairs = [p for p in PROFILES if p["actor"] == actor]
                total = sum(len(required(p)) for p in pairs)
                present = sum(
                    self.tags[c + "/" + label] in actual[self.scenarios[p["key"]]["id"]]
                    for p in pairs
                    for c, label in required(p)
                )
                checkpoint["tagging"][actor] = {
                    "present": present,
                    "required": total,
                    "complete": present == total,
                }
            checkpoint.update(tagging_receipt_complete=False, tagging_write_blocker=blocked)
            atomic_json(checkpoint_path, checkpoint)
        atomic_json(
            self.directory / "tagging-verification.json",
            {
                "verified": False,
                "scenarios": len(PROFILES),
                "relations": len(expected) - len(missing),
            },
        )
        if not self.tenant.apply:
            print(f"Reviewed {len(previews)} missing association previews; no writes performed")
            return
        if blocked:
            raise RuntimeError(blocked)
        self.confirm_pending()
        if not self.ledger["baseline_tags"]:
            self.ledger["baseline_tags"] = {k: sorted(v) for k, v in actual.items()}
            atomic_json(self.ledger_path, self.ledger)
        # All previews and campaign identities were checked before the first write.
        for index, pair in enumerate(previews):
            owned = next(row for row in self.scenarios.values() if row["id"] == pair["scenario_id"])
            check_identity(
                self.tenant.read(
                    "tag-recovery-write-identity",
                    [
                        "scenarios",
                        "show",
                        pair["scenario_id"],
                        "--timeout",
                        "120",
                    ],
                ),
                owned,
            )
            latest = actual_tags(
                read_relations(self.tenant, self.scenarios, "tag-recovery-write-before"),
                self.scenarios,
            )
            if any(
                not set(tags).issubset(latest[scenario])
                for scenario, tags in self.ledger["baseline_tags"].items()
            ):
                raise RuntimeError("Previously present unrelated tags disappeared")
            if pair["tag_id"] in latest[pair["scenario_id"]]:
                continue
            if self.preview(pair, index) != pair["preview_sha256"]:
                raise RuntimeError("Reviewed association preview changed before apply")
            self.ledger["pending"] = dict(pair, submitted_at=datetime.now(timezone.utc).isoformat())
            atomic_json(self.ledger_path, self.ledger)
            # Never resubmit a POST, regardless of the CLI error or process timeout.
            with suppress(RuntimeError, subprocess.TimeoutExpired):
                self.tenant.read("tag-recovery-write-result", [*self.argv(pair), "--apply"])
            self.confirm_pending()
        final = self.snapshot("tag-recovery-final")
        if any(p["tag_id"] not in final[p["scenario_id"]] for p in expected):
            raise RuntimeError("Complete campaign tag verification failed")
        self.state.update(
            tags=self.tags,
            relations={
                p["key"]: {"scenario_id": p["scenario_id"], "tag_id": p["tag_id"]} for p in expected
            },
        )
        atomic_json(self.state_path, self.state)
        atomic_json(
            self.directory / "tagging-verification.json",
            {
                "verified": True,
                "scenarios": len(PROFILES),
                "relations": len(expected),
            },
        )
        if checkpoint_path.exists():
            checkpoint = json.loads(checkpoint_path.read_text())
            checkpoint.update(
                tagging_receipt_complete=True,
                tagging_write_blocker=None,
                tagging={
                    actor: {
                        "present": sum(len(required(p)) for p in PROFILES if p["actor"] == actor),
                        "required": sum(len(required(p)) for p in PROFILES if p["actor"] == actor),
                        "complete": True,
                    }
                    for actor in ACTORS
                },
            )
            atomic_json(checkpoint_path, checkpoint)
        print(f"Verified {len(expected)} tag associations on {len(PROFILES)} owned scenarios")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--taxonomy", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    cfg = load_config()
    if not cfg.verify_tls or urlparse(effective_base_url(cfg) or "").scheme != "https":
        raise SystemExit("Tag recovery requires HTTPS and configured TLS verification")
    directory = args.directory.resolve()
    if directory.is_relative_to(Path(__file__).resolve().parents[2]):
        raise SystemExit("Tenant recovery artifacts must stay outside the repository")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory.chmod(0o700)
    with recovery_lock(directory):
        Recovery(
            Tenant(args.cli, directory, args.apply), json.loads(args.taxonomy.read_text())
        ).run()


if __name__ == "__main__":
    main()
