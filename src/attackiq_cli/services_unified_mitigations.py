from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from attackiq_cli.service_core import ServiceContext, build_client, ensure_auth

LIST_OPERATION = "v1_unified_mitigations_with_relations_list"
LIST_PATH = "/v1/unified_mitigations_with_relations"
SUMMARY_FIELDS = ("id", "name", "source_type", "severity", "stage", "is_active", "modified")
ENUM_VALUES = {
    "source_type": frozenset({"ava", "custom", "integration", "repository"}),
    "severity": frozenset({"critical", "high", "medium", "low"}),
    "stage": frozenset({"dev", "prod", "staging", "test"}),
}
_DATE_TIME = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]+)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


@dataclass(frozen=True)
class UnifiedMitigationFilters:
    source_type: str | None = None
    severity: str | None = None
    stage: str | None = None
    is_active: bool | None = None
    include_inactive: bool = False
    include_empty_content: bool = False


def build_unified_mitigation_query_params(filters: UnifiedMitigationFilters) -> dict[str, Any]:
    params: dict[str, Any] = {}
    for field, allowed in ENUM_VALUES.items():
        value = getattr(filters, field)
        if value is not None:
            if not isinstance(value, str) or value.strip().lower() not in allowed:
                raise ValueError(
                    f"{field.replace('_', '-')} must be one of: " f"{', '.join(sorted(allowed))}."
                )
            params[field] = value.strip().lower()
    for field in ("is_active", "include_inactive", "include_empty_content"):
        value = getattr(filters, field)
        if value is None and field == "is_active":
            continue
        if not isinstance(value, bool):
            raise ValueError(f"{field.replace('_', '-')} must be true or false.")
        params[field] = value
    if filters.is_active is False and not filters.include_inactive:
        raise ValueError("is-active=false requires --include-inactive true.")
    return params


def _invalid_field(field: str) -> ValueError:
    return ValueError(f"Invalid unified mitigation field: {field}.")


def _summary_value(field: str, value: Any) -> Any:
    if field == "name":
        if not isinstance(value, str) or not value.strip():
            raise _invalid_field(field)
        if any(unicodedata.category(char) in {"Cc", "Cf", "Cs"} for char in value):
            raise _invalid_field(field)
        name = value.strip()
        if name.startswith(("=", "+", "-", "@")):
            name = "'" + name
        return name[:200]
    if value is None:
        return None
    if field == "is_active":
        if not isinstance(value, bool):
            raise _invalid_field(field)
        return value
    if not isinstance(value, str):
        raise _invalid_field(field)
    if field in ENUM_VALUES:
        if value == "":
            return None
        if value not in ENUM_VALUES[field]:
            raise _invalid_field(field)
        return value
    if field == "id":
        try:
            # UUID() accepts additional forms; output is always the canonical UUID string.
            return str(UUID(value))
        except ValueError:
            raise _invalid_field(field) from None
    if not _DATE_TIME.fullmatch(value):
        raise _invalid_field(field)
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise _invalid_field(field) from None
    return value


def build_unified_mitigation_summary_records(items: list[Any]) -> list[dict[str, Any]]:
    records = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Unified mitigation results must contain objects.")
        records.append({field: _summary_value(field, item.get(field)) for field in SUMMARY_FIELDS})
    return records


def summarize_unified_mitigation_page(payload: Any, *, page_size: int) -> list[dict[str, Any]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise ValueError("Unified mitigation response must contain a results array.")
    if len(payload["results"]) > page_size:
        raise ValueError("Unified mitigation response exceeds requested page size.")
    return build_unified_mitigation_summary_records(payload["results"])


def list_unified_mitigations(
    context: ServiceContext,
    *,
    filters: UnifiedMitigationFilters,
    page: int = 1,
    page_size: int = 50,
    insecure: bool = False,
    timeout: float | None = None,
    check_auth: bool = True,
) -> list[dict[str, Any]]:
    if type(page) is not int or page < 1:
        raise ValueError("page must be >= 1.")
    if type(page_size) is not int or not 1 <= page_size <= 200:
        raise ValueError("page-size must be between 1 and 200.")
    query = build_unified_mitigation_query_params(filters)
    operation = context.spec.get_operation(LIST_OPERATION)
    if operation.method.lower() != "get" or operation.path != LIST_PATH:
        raise ValueError("Unified mitigation inventory requires the read-only list operation.")
    if check_auth:
        ensure_auth(operation, context.auth)
    with build_client(
        context.base_url, context.config, context.auth, insecure=insecure, timeout=timeout
    ) as client:
        response = client.send(
            operation,
            path_params={},
            headers={},
            query_params={"page": page, "page_size": page_size, **query},
        )
        try:
            payload = response.json()
        except ValueError:
            raise ValueError("Unified mitigation response must be valid JSON.") from None
    return summarize_unified_mitigation_page(payload, page_size=page_size)
