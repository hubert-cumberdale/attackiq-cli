"""Read-only campaign tag progress monitor. Never starts or resumes mutations."""

import argparse
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from content import PROFILES
from tagging import ACTORS, atomic_json, owned_scenarios, read_relations, required, resolve_tags
from tenant import Tenant


def coverage(records, state, tags):
    actual = {}
    for row in records:
        if row.get("content_type") == "scenario":
            actual.setdefault(row["object_id"], set()).add(row["tag_id"])
    result = {}
    for actor in ACTORS:
        present = total = 0
        for profile in [p for p in PROFILES if p["actor"] == actor]:
            scenario = state["scenarios"][profile["key"]]["id"]
            expected = {tags[category + "/" + label] for category, label in required(profile)}
            total += len(expected)
            present += len(expected & actual.get(scenario, set()))
        result[actor] = {"present": present, "required": total, "complete": present == total}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--taxonomy", type=Path, required=True)
    parser.add_argument("--pending-actor", choices=list(ACTORS))
    args = parser.parse_args()
    directory = args.directory.resolve()
    if directory.is_relative_to(Path(__file__).resolve().parents[2]):
        raise SystemExit("Tenant monitor artifacts must stay outside the repository")
    directory.chmod(0o700)
    tenant = Tenant(args.cli, directory, False)
    scenarios = owned_scenarios(tenant.state)
    tags = resolve_tags(
        json.loads(args.taxonomy.read_text()),
        json.loads((directory / "tagging-state.json").read_text())["tags"],
    )
    deadline = datetime.now(timezone.utc) + timedelta(hours=4)
    last_progress = time.monotonic()
    last_count = None
    while datetime.now(timezone.utc) < deadline:
        status = {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "state": "monitoring",
            "pending_actor": args.pending_actor,
            "deadline": deadline.isoformat(),
            "executions_started": False,
            "writes_started": False,
        }
        try:
            progress = coverage(
                read_relations(tenant, scenarios, "tag-worker-current"), tenant.state, tags
            )
        except RuntimeError:
            status["state"] = "progress read failed; inspect private read log"
            atomic_json(directory / "tag-worker-status.json", status)
            return
        status["campaigns"] = progress
        count = sum(row["present"] for row in progress.values())
        if all(row["complete"] for row in progress.values()):
            status["state"] = "associations present; driver final verification required"
        elif count != last_count:
            last_count = count
            last_progress = time.monotonic()
        elif time.monotonic() - last_progress >= 900:
            status["state"] = "stalled; audit/support evidence required before recovery"
        atomic_json(directory / "tag-worker-status.json", status)
        if status["state"] != "monitoring":
            print(status["state"], flush=True)
            return
        print(f"Campaign associations present: {count}/236 (read-only monitor)", flush=True)
        time.sleep(30)
    status["state"] = "deadline reached; no writes submitted"
    atomic_json(directory / "tag-worker-status.json", status)


if __name__ == "__main__":
    main()
