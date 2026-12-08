from __future__ import annotations

import csv
import hashlib
import io
import ipaddress
import json
import os
import re
import stat
import tempfile
from collections import Counter
from collections.abc import Iterable
from contextlib import suppress
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

SCHEMA_VERSION = 1
ATTACK_ID_RE = re.compile(r"(?<![A-Z0-9.])T\d{4}(?:\.\d{3})?(?![A-Z0-9.])", re.I)
SENSITIVE_TEXT_RE = re.compile(
    r"(?i)(bearer\s+\S+|(?:api[_ -]?key|authorization|cookie|jwt|password|secret|token)"
    r"\s*[:=]\s*\S+)"
)
PLATFORM_ALIASES = {
    "android": "android",
    "amazon": "linux",
    "azure ad": "azure_ad",
    "azure active directory": "azure_ad",
    "centos": "linux",
    "containers": "containers",
    "container": "containers",
    "debian": "linux",
    "docker": "containers",
    "entra id": "azure_ad",
    "fedora": "linux",
    "google workspace": "google_workspace",
    "iaas": "iaas",
    "infrastructure as a service": "iaas",
    "ios": "ios",
    "linux": "linux",
    "mac": "macos",
    "macos": "macos",
    "mac os": "macos",
    "mac os x": "macos",
    "network device": "network_devices",
    "network devices": "network_devices",
    "office 365": "office_365",
    "osx": "macos",
    "redhat": "linux",
    "microsoft 365": "office_365",
    "microsoft windows": "windows",
    "saas": "saas",
    "software as a service": "saas",
    "suse": "linux",
    "ubuntu": "linux",
    "windows": "windows",
    "windows server": "windows",
}
CROSSWALK_FIELDS = [
    "scenario_id",
    "scenario_title",
    "stage_order",
    "stage_name",
    "identifier_id",
    "identifier_title",
    "platform",
    "platform_raw",
    "attack_id",
    "status",
    "reason",
    "matching_scenario_ids",
    "review_only_scenario_ids",
]


class ReconciliationError(ValueError):
    """Raised when normalized inputs or a plan violate the reconciliation contract."""


def load_anvilogic_export(path: Path) -> list[dict[str, Any]]:
    scenarios: list[dict[str, Any]] = []
    try:
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ReconciliationError(
                        f"Anvilogic JSONL line {line_number} is malformed."
                    ) from exc
                _validate_anvilogic_scenario(item, line_number)
                scenarios.append(item)
    except OSError as exc:
        raise ReconciliationError(f"Could not read Anvilogic export: {path}") from exc
    identifiers = [item["id"] for item in scenarios]
    if len(identifiers) != len(set(identifiers)):
        raise ReconciliationError("Anvilogic export contains duplicate threat-scenario IDs.")
    return sorted(scenarios, key=lambda item: item["id"])


def load_attackiq_export(path: Path) -> list[dict[str, Any]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReconciliationError(f"Could not read AttackIQ scenario export: {path}") from exc
    if isinstance(payload, dict):
        payload = payload.get("results")
    if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
        raise ReconciliationError("AttackIQ scenario export must be a JSON list of objects.")
    scenario_ids = [_text(item.get("id")) for item in payload]
    if any(not item for item in scenario_ids):
        raise ReconciliationError("Every AttackIQ scenario must have an ID.")
    if len(scenario_ids) != len(set(scenario_ids)):
        raise ReconciliationError("AttackIQ scenario export contains duplicate IDs.")
    return sorted(payload, key=lambda item: _text(item.get("id")))


def build_reconciliation(
    anvilogic_scenarios: list[dict[str, Any]],
    attackiq_scenarios: list[dict[str, Any]],
    *,
    blank_template_id: str,
    allow_partial: bool,
) -> dict[str, Any]:
    catalog = [_catalog_entry(item) for item in attackiq_scenarios]
    crosswalk: list[dict[str, Any]] = []
    assessments: list[dict[str, Any]] = []
    work_item_parts: dict[tuple[str, str], dict[str, Any]] = {}
    for source in anvilogic_scenarios:
        assessment, rows = _reconcile_scenario(source, catalog, work_item_parts)
        assessments.append(assessment)
        crosswalk.extend(rows)
    crosswalk.sort(key=_crosswalk_key)
    unresolved = [row for row in crosswalk if row["status"] != "covered"]
    if unresolved and not allow_partial:
        raise ReconciliationError(
            f"Reconciliation has {len(unresolved)} unresolved mappings; pass --allow-partial."
        )

    work_items = [_finalize_work_item(item) for _, item in sorted(work_item_parts.items())]
    executable = [item for item in assessments if item["status"] != "deferred"]
    deferred = [item["source_scenario_id"] for item in assessments if item["status"] == "deferred"]
    terminal_states = Counter(row["status"] for row in crosswalk)
    terminal_states["deferred"] += len(deferred)
    coverage_summary = {
        "schema_version": SCHEMA_VERSION,
        "counts": {
            "anvilogic_scenarios": len(anvilogic_scenarios),
            "anvilogic_stages": sum(len(item["stages"]) for item in anvilogic_scenarios),
            "attackiq_scenarios": len(attackiq_scenarios),
            "crosswalk_rows": len(crosswalk),
            "covered_rows": terminal_states["covered"],
            "gap_rows": terminal_states["gap"],
            "needs_metadata_rows": terminal_states["needs_metadata"],
            "executable_assessments": len(executable),
            "deferred_assessments": len(deferred),
            "daybreak_work_items": len(work_items),
        },
        "terminal_state_counts": dict(sorted(terminal_states.items())),
        "scenario_states": [
            {
                "scenario_id": item["source_scenario_id"],
                "status": item["status"],
                "covered_tests": sum(bool(test["scenario_ids"]) for test in item["tests"]),
                "total_tests": len(item["tests"]),
            }
            for item in assessments
        ],
    }
    assessment_plan = {
        "schema_version": SCHEMA_VERSION,
        "allow_partial": allow_partial,
        "assessments": assessments,
    }
    apply_plan = {
        "schema_version": SCHEMA_VERSION,
        "workflow": "anvilogic_coverage",
        "blank_template_id": blank_template_id,
        "blank_template_requirement": {"tests": 0, "verify_at_apply": True},
        "allow_partial": allow_partial,
        "assessments": executable,
        "deferred_scenario_ids": deferred,
        "prohibited_actions": ["set_targets", "set_schedules", "run_assessment"],
        "state_file": "applied_state.json",
    }
    return {
        "crosswalk": crosswalk,
        "coverage_summary": coverage_summary,
        "assessment_plan": assessment_plan,
        "daybreak_work_items": work_items,
        "apply_plan": apply_plan,
    }


def write_reconciliation(
    outdir: Path,
    result: dict[str, Any],
    *,
    anvilogic_export: Path,
    attackiq_export: Path,
) -> dict[str, Any]:
    artifacts: dict[str, bytes] = {
        "crosswalk.json": _json_bytes(
            {"schema_version": SCHEMA_VERSION, "rows": result["crosswalk"]}
        ),
        "crosswalk.csv": _crosswalk_csv(result["crosswalk"]),
        "coverage_summary.json": _json_bytes(result["coverage_summary"]),
        "assessment_plan.json": _json_bytes(result["assessment_plan"]),
        "daybreak_work_items.jsonl": _jsonl_bytes(result["daybreak_work_items"]),
        "apply_plan.json": _json_bytes(result["apply_plan"]),
    }
    packets: dict[str, bytes] = {}
    for item in result["daybreak_work_items"]:
        relative = item["prompt_packet_path"]
        packets[relative] = _json_bytes(_daybreak_prompt_packet(item))
    _prepare_output(outdir, [*artifacts, *packets, "manifest.json"])
    for name, body in {**artifacts, **packets}.items():
        _write_private(outdir / name, body)
    output_hashes = {
        name: hashlib.sha256(body).hexdigest()
        for name, body in sorted({**artifacts, **packets}.items())
    }
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "inputs": {
            "anvilogic_export": {"sha256": _file_sha256(anvilogic_export)},
            "attackiq_scenarios_export": {"sha256": _file_sha256(attackiq_export)},
        },
        "outputs": {
            name: {"sha256": digest, "mode": "0600"}
            for name, digest in output_hashes.items()
        },
        "counts": result["coverage_summary"]["counts"],
        "terminal_state_counts": result["coverage_summary"]["terminal_state_counts"],
        "terminal_records": _terminal_records(result),
    }
    _write_private(outdir / "manifest.json", _json_bytes(manifest))
    return manifest


def canonical_platform(value: Any) -> str | None:
    text = _text(value).casefold().replace("_", " ").replace("-", " ")
    text = re.sub(r"\s+", " ", text).strip()
    if text in PLATFORM_ALIASES:
        return PLATFORM_ALIASES[text]
    return None


def extract_attack_ids_from_tags(scenario: dict[str, Any]) -> set[str]:
    result: set[str] = set()
    tags = scenario.get("scenario_tags")
    if tags is None:
        tags = scenario.get("tags")
    if not isinstance(tags, list):
        return result
    for tag in tags:
        for label in _structured_tag_labels(tag):
            result.update(match.group(0).upper() for match in ATTACK_ID_RE.finditer(label))
    return result


def transition_review_state(item: dict[str, Any], target: str) -> dict[str, Any]:
    current = item.get("review_status")
    allowed = {
        "pending": {"in_review"},
        "in_review": {"approved", "rejected"},
        "approved": {"promoted"},
        "rejected": set(),
        "promoted": set(),
    }
    if current not in allowed or target not in allowed[current]:
        raise ReconciliationError(f"Invalid Daybreak review transition: {current!r} -> {target!r}.")
    changed = dict(item)
    changed["review_status"] = target
    return changed


def _reconcile_scenario(
    source: dict[str, Any],
    catalog: list[dict[str, Any]],
    work_items: dict[tuple[str, str], dict[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    tests: list[dict[str, Any]] = []
    all_scenario_ids: set[str] = set()
    scenario_platforms = source.get("platforms") or []
    for stage in source["stages"]:
        stage_matches: set[str] = set()
        stage_rows: list[dict[str, Any]] = []
        identifiers = stage.get("identifiers") or []
        if not identifiers:
            stage_rows.append(
                _row(source, stage, {}, "", "", "gap", "stage_has_no_identifiers")
            )
        for identifier in identifiers:
            attacks = _canonical_attack_values(identifier.get("attack_ids"))
            platforms = identifier.get("platforms") or scenario_platforms
            if not attacks:
                stage_rows.append(
                    _row(source, stage, identifier, "", "", "needs_metadata", "missing_attack_id")
                )
                continue
            if not platforms:
                for attack_id in attacks:
                    row = _match_row(
                        source,
                        stage,
                        identifier,
                        attack_id,
                        "",
                        None,
                        catalog,
                    )
                    stage_rows.append(row)
                    _merge_work_item(work_items, source, stage, identifier, row)
                continue
            for raw_platform in _stable_strings(platforms):
                platform = canonical_platform(raw_platform)
                for attack_id in attacks:
                    row = _match_row(
                        source,
                        stage,
                        identifier,
                        attack_id,
                        raw_platform,
                        platform,
                        catalog,
                    )
                    stage_rows.append(row)
                    stage_matches.update(row["matching_scenario_ids"])
                    _merge_work_item(work_items, source, stage, identifier, row)
        rows.extend(stage_rows)
        ordered_ids = sorted(stage_matches)
        all_scenario_ids.update(ordered_ids)
        tests.append(
            {
                "source_stage_id": _text(stage.get("id")),
                "source_order": stage["order"],
                "name": f"[Stage {stage['order']:02d}] {stage['name']}",
                "scenario_ids": ordered_ids,
                "status": "covered"
                if stage_rows and all(row["status"] == "covered" for row in stage_rows)
                else "gap",
            }
        )
    if not all_scenario_ids:
        assessment_status = "deferred"
    elif all(test["status"] == "covered" for test in tests):
        assessment_status = "covered"
    else:
        assessment_status = "gap"
    return (
        {
            "source_scenario_id": source["id"],
            "source_title": source["title"],
            "name": f"[AVL] {source['id']} - {source['title']}",
            "status": assessment_status,
            "tests": tests,
        },
        rows,
    )


def _match_row(
    source: dict[str, Any],
    stage: dict[str, Any],
    identifier: dict[str, Any],
    attack_id: str,
    platform_raw: str,
    platform: str | None,
    catalog: list[dict[str, Any]],
) -> dict[str, Any]:
    exact_technique = [item for item in catalog if attack_id in item["attack_ids"]]
    matches = [
        item["id"]
        for item in exact_technique
        if platform is not None and platform in item["platforms"]
    ]
    parent_candidates = [
        item["id"]
        for item in catalog
        if _parent_or_child_match(attack_id, item["attack_ids"])
    ]
    incompatible = [item["id"] for item in exact_technique if item["id"] not in matches]
    review_only = sorted(set(parent_candidates + incompatible))
    if platform is None:
        status, reason = "gap", "unknown_platform"
    elif matches:
        status, reason = "covered", "exact_attack_and_platform"
    else:
        status, reason = "gap", "no_exact_platform_match"
    row = _row(source, stage, identifier, platform or "", attack_id, status, reason)
    row["platform_raw"] = platform_raw
    row["matching_scenario_ids"] = sorted(set(matches))
    row["review_only_scenario_ids"] = review_only
    return row


def _row(
    source: dict[str, Any],
    stage: dict[str, Any],
    identifier: dict[str, Any],
    platform: str,
    attack_id: str,
    status: str,
    reason: str,
) -> dict[str, Any]:
    return {
        "scenario_id": source["id"],
        "scenario_title": source["title"],
        "stage_order": stage["order"],
        "stage_name": stage["name"],
        "identifier_id": _text(identifier.get("id")),
        "identifier_title": _text(identifier.get("title")),
        "platform": platform,
        "platform_raw": "",
        "attack_id": attack_id,
        "status": status,
        "reason": reason,
        "matching_scenario_ids": [],
        "review_only_scenario_ids": [],
    }


def _merge_work_item(
    work_items: dict[tuple[str, str], dict[str, Any]],
    source: dict[str, Any],
    stage: dict[str, Any],
    identifier: dict[str, Any],
    row: dict[str, Any],
) -> None:
    if row["status"] != "gap" or not row["attack_id"]:
        return
    platform_key = row["platform"] or f"unknown:{row['platform_raw'].casefold()}"
    key = (row["identifier_id"], platform_key)
    item = work_items.setdefault(
        key,
        {
            "identifier_id": row["identifier_id"],
            "identifier_title": row["identifier_title"],
            "platform": row["platform"] or None,
            "platform_raw": row["platform_raw"],
            "behavioral_intent": _sanitize_text(identifier.get("behavioral_intent")),
            "tactics": _stable_strings(identifier.get("tactics") or []),
            "references": _safe_references(identifier.get("references") or []),
            "uncovered_attack_ids": set(),
            "occurrences": [],
        },
    )
    item["uncovered_attack_ids"].add(row["attack_id"])
    occurrence = {
        "scenario_id": source["id"],
        "stage_order": stage["order"],
        "stage_name": stage["name"],
    }
    if occurrence not in item["occurrences"]:
        item["occurrences"].append(occurrence)


def _finalize_work_item(item: dict[str, Any]) -> dict[str, Any]:
    attack_ids = sorted(item["uncovered_attack_ids"])
    seed = f"{item['identifier_id']}|{item['platform']}|{item['platform_raw']}"
    work_item_id = hashlib.sha256(seed.encode()).hexdigest()[:16]
    slug_source = (
        f"{item['identifier_id']}-{item['platform'] or item['platform_raw']}-{work_item_id}"
    )
    slug = _slug(slug_source)
    return {
        "schema_version": SCHEMA_VERSION,
        "work_item_id": work_item_id,
        "identifier": {"id": item["identifier_id"], "title": item["identifier_title"]},
        "platform": {"canonical": item["platform"], "source": item["platform_raw"]},
        "attack_ids": attack_ids,
        "tactics": item["tactics"],
        "behavioral_intent": item["behavioral_intent"],
        "prerequisites": [],
        "references": item["references"],
        "occurrences": sorted(
            item["occurrences"],
            key=lambda value: (value["scenario_id"], value["stage_order"]),
        ),
        "model": "gpt-daybreak-blue-latest",
        "max_parallel_agents": 3,
        "review_status": "pending",
        "required_review": [
            "defensive_intent",
            "bounded_behavior",
            "platform_fidelity",
            "exact_attack_tags",
            "failure_and_cleanup",
            "citations",
            "synthetic_tests",
            "secret_scan",
        ],
        "prompt_packet_path": f"daybreak_packets/{slug}/prompt.json",
        "draft_output_path": f"daybreak_drafts/{slug}/draft.json",
        "promotion_path": f"custom-scenarios/anvilogic-coverage/{slug}",
        "automatic_upload": False,
    }


def _daybreak_prompt_packet(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "work_item_id": item["work_item_id"],
        "task": "Design a bounded defensive AttackIQ Scenario Wizard candidate.",
        "identifier": item["identifier"],
        "attack_ids": item["attack_ids"],
        "platform": item["platform"],
        "behavioral_intent": item["behavioral_intent"],
        "tactics": item["tactics"],
        "prerequisites": item["prerequisites"],
        "references": item["references"],
        "required_response": [
            "feasibility",
            "safety_classification",
            "design_rationale",
            "scenario_wizard_configuration_or_source",
            "tags",
            "prerequisites",
            "cleanup_behavior",
            "synthetic_tests",
        ],
        "constraints": {
            "defensive_only": True,
            "bounded_behavior": True,
            "no_credentials_or_tenant_data": True,
            "no_upload": True,
        },
    }


def _catalog_entry(scenario: dict[str, Any]) -> dict[str, Any]:
    platforms: set[str] = set()
    raw = scenario.get("supported_platforms")
    values: Iterable[Any]
    if isinstance(raw, dict):
        values = raw.keys()
    elif isinstance(raw, list | tuple | set):
        values = raw
    elif isinstance(raw, str):
        values = [raw]
    else:
        values = []
    for value in values:
        if isinstance(value, dict):
            value = value.get("name") or value.get("display_name") or value.get("platform")
        platform = canonical_platform(value)
        if platform:
            platforms.add(platform)
    return {
        "id": _text(scenario.get("id")),
        "attack_ids": extract_attack_ids_from_tags(scenario),
        "platforms": platforms,
    }


def _structured_tag_labels(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if not isinstance(value, dict):
        return []
    nested = value.get("tag")
    labels = _structured_tag_labels(nested) if nested is not None else []
    for key in ("display_name", "name", "value"):
        if isinstance(value.get(key), str):
            labels.append(value[key])
    return labels


def _canonical_attack_values(value: Any) -> list[str]:
    values = value if isinstance(value, list) else [value]
    result: set[str] = set()
    for raw in values:
        if not isinstance(raw, str):
            continue
        result.update(match.group(0).upper() for match in ATTACK_ID_RE.finditer(raw))
    return sorted(result)


def _parent_or_child_match(attack_id: str, candidate_ids: set[str]) -> bool:
    parent = attack_id.split(".", 1)[0]
    for candidate in candidate_ids:
        candidate_parent = candidate.split(".", 1)[0]
        if parent == candidate_parent and candidate != attack_id:
            return True
    return False


def _validate_anvilogic_scenario(item: Any, line_number: int) -> None:
    if not isinstance(item, dict) or item.get("schema_version") != SCHEMA_VERSION:
        raise ReconciliationError(
            f"Anvilogic JSONL line {line_number} has an unsupported schema."
        )
    if not _text(item.get("id")) or not _text(item.get("title")):
        raise ReconciliationError(f"Anvilogic JSONL line {line_number} needs an ID and title.")
    stages = item.get("stages")
    if not isinstance(stages, list):
        raise ReconciliationError(f"Anvilogic JSONL line {line_number} stages must be a list.")
    if not all(isinstance(stage, dict) for stage in stages):
        raise ReconciliationError(
            f"Anvilogic JSONL line {line_number} stages must contain objects."
        )
    expected_order = list(range(1, len(stages) + 1))
    actual_order = [stage.get("order") for stage in stages if isinstance(stage, dict)]
    if actual_order != expected_order:
        raise ReconciliationError(
            f"Anvilogic JSONL line {line_number} stages must have contiguous order."
        )
    if any(not _text(stage.get("name")) for stage in stages):
        raise ReconciliationError(f"Anvilogic JSONL line {line_number} has an unnamed stage.")
    if any(not isinstance(stage.get("identifiers"), list) for stage in stages):
        raise ReconciliationError(
            f"Anvilogic JSONL line {line_number} stage identifiers must be lists."
        )
    for stage in stages:
        for identifier in stage["identifiers"]:
            if not isinstance(identifier, dict) or not _text(identifier.get("id")):
                raise ReconciliationError(
                    f"Anvilogic JSONL line {line_number} identifiers need non-empty IDs."
                )
            for field in ("attack_ids", "platforms", "tactics", "references", "rule_ids"):
                if not isinstance(identifier.get(field), list):
                    raise ReconciliationError(
                        f"Anvilogic JSONL line {line_number} identifier {field} must be a list."
                    )


def _safe_references(value: Any) -> list[str]:
    references: list[str] = []
    for raw in value if isinstance(value, list) else []:
        if not isinstance(raw, str):
            continue
        parsed = urlsplit(raw.strip())
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            continue
        hostname = parsed.hostname.casefold()
        try:
            address = ipaddress.ip_address(hostname)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            continue
        if (
            hostname == "localhost"
            or "." not in hostname
            or hostname.endswith((".corp", ".internal", ".lan", ".local", ".localhost"))
        ):
            continue
        references.append(raw.strip())
    return sorted(set(references))


def _sanitize_text(value: Any) -> str:
    text = _text(value)
    text = SENSITIVE_TEXT_RE.sub("[REDACTED]", text)
    return text[:4000]


def _stable_strings(value: Any) -> list[str]:
    if not isinstance(value, list | tuple | set):
        return []
    return sorted({_text(item) for item in value if _text(item)})


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return slug[:96] or "work-item"


def _text(value: Any) -> str:
    return str(value).strip() if isinstance(value, str | int | float) else ""


def _crosswalk_key(item: dict[str, Any]) -> tuple[Any, ...]:
    return (
        item["scenario_id"],
        item["stage_order"],
        item["identifier_id"],
        item["platform"],
        item["platform_raw"],
        item["attack_id"],
    )


def _terminal_records(result: dict[str, Any]) -> list[dict[str, Any]]:
    records = [
        {
            "kind": "mapping",
            "scenario_id": row["scenario_id"],
            "stage_order": row["stage_order"],
            "identifier_id": row["identifier_id"],
            "platform": row["platform"],
            "platform_raw": row["platform_raw"],
            "attack_id": row["attack_id"],
            "status": row["status"],
        }
        for row in result["crosswalk"]
    ]
    records.extend(
        {
            "kind": "scenario",
            "scenario_id": item["scenario_id"],
            "status": item["status"],
        }
        for item in result["coverage_summary"]["scenario_states"]
    )
    return records


def _crosswalk_csv(rows: list[dict[str, Any]]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=CROSSWALK_FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        rendered = dict(row)
        rendered["matching_scenario_ids"] = json.dumps(row["matching_scenario_ids"])
        rendered["review_only_scenario_ids"] = json.dumps(row["review_only_scenario_ids"])
        writer.writerow(rendered)
    return stream.getvalue().encode("utf-8")


def _prepare_output(outdir: Path, names: list[str]) -> None:
    if outdir.is_symlink():
        raise ReconciliationError("Plan output directory must not be a symbolic link.")
    outdir.mkdir(parents=True, exist_ok=True, mode=0o700)
    outdir.chmod(stat.S_IRWXU)
    for name in names:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ReconciliationError("Plan artifact path escaped the output directory.")
        parent = outdir / relative.parent
        parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        current = parent
        while current != outdir:
            current.chmod(stat.S_IRWXU)
            current = current.parent
    existing = [name for name in names if (outdir / name).exists()]
    if existing:
        raise ReconciliationError(
            "Plan artifacts already exist; choose a new output directory: "
            + ", ".join(sorted(existing))
        )


def _write_private(path: Path, body: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.parent.chmod(stat.S_IRWXU)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
        temporary.chmod(stat.S_IRUSR | stat.S_IWUSR)
        temporary.replace(path)
    except BaseException:
        with suppress(OSError):
            temporary.unlink(missing_ok=True)
        raise


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def _jsonl_bytes(values: list[dict[str, Any]]) -> bytes:
    return "".join(
        json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n" for value in values
    ).encode()


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise ReconciliationError(f"Could not hash input file: {path}") from exc
    return digest.hexdigest()
