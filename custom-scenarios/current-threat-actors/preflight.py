"""Validate operator-provided native-range evidence. Never fabricate or run tests."""

from __future__ import annotations

import argparse
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from content import ASSESSMENTS, write_json

FIELDS = [
    "application_reachability",
    "snapshots_verified",
    "synthetic_data_verified",
    "sinkhole_resolution_verified",
    "public_egress_blocked",
    "log_forwarding_verified",
    "clock_sync_verified",
    "cleanup_verified",
    "agents_active_verified",
    "runtime_compatibility_verified",
    "asset_ownership_verified",
]


def check(evidence):
    if not isinstance(evidence, dict):
        return {
            "ready": False,
            "failures": ["Evidence must be an object"],
            "high_fidelity_enabled": False,
            "execution_performed": False,
        }
    failures = []
    now = datetime.now(timezone.utc)
    try:
        timestamp = datetime.fromisoformat(evidence["checked_at"].replace("Z", "+00:00"))
        if not 0 <= (now - timestamp).total_seconds() <= 900:
            failures.append("Preflight evidence must be collected within the last 15 minutes")
    except (KeyError, TypeError, ValueError, AttributeError):
        failures.append("Timestamp missing or invalid")
    references = evidence.get("evidence_files", {})
    if not isinstance(references, dict):
        references = {}
    for field in FIELDS:
        if evidence.get(field) is not True:
            failures.append(field + " requires current supporting evidence")
        files = references.get(field, [])
        if not files or not isinstance(files, list):
            failures.append(field + " needs private evidence-file references")
            continue
        for filename in files:
            try:
                path = Path(filename)
                if not path.is_absolute() or not path.is_file() or path.stat().st_size == 0:
                    failures.append(field + " references missing or empty evidence")
            except (TypeError, ValueError, OSError):
                failures.append(field + " references invalid evidence")
    assets = evidence.get("assessment_asset_ids", {})
    if not isinstance(assets, dict):
        assets = {}
    for actor in ASSESSMENTS:
        identifiers = assets.get(actor["key"], [])
        if not identifiers or not isinstance(identifiers, list):
            failures.append(actor["key"] + " needs explicit dedicated asset IDs")
            continue
        for identifier in identifiers:
            try:
                uuid.UUID(identifier)
            except (ValueError, TypeError, AttributeError):
                failures.append("Invalid asset UUID")
    return {
        "ready": not failures,
        "failures": failures,
        "high_fidelity_enabled": False,
        "execution_performed": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = check(json.loads(args.evidence.read_text(encoding="utf-8")))
    write_json(args.output, result)
    raise SystemExit(0 if result["ready"] else 1)


if __name__ == "__main__":
    main()
