from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Any

from attackiq_cli.client import AttackIQClient, paginate_results
from attackiq_cli.service_core import (
    ServiceContext,
    _is_uuid,
    _normalize_filter,
    _optional_text,
    build_client,
    ensure_auth,
)
from attackiq_cli.spec import Operation

_TAG_NAME_RE = re.compile(r"^[-a-zA-Z0-9_]+$")
_TAG_LOOKUP_MAX_PAGES = 10


@dataclass(frozen=True)
class TagChoice:
    name: str
    display_name: str | None
    tag_id: str

    def label(self) -> str:
        label = self.name
        if self.display_name and self.display_name != self.name:
            label = f"{self.name} ({self.display_name})"
        return f"{label} [{self.tag_id}]"


class AmbiguousTagError(ValueError):
    def __init__(self, tag: str, choices: list[TagChoice], message: str) -> None:
        super().__init__(message)
        self.tag = tag
        self.choices = choices


@dataclass(frozen=True)
class TagFilters:
    search: str | None = None
    name: str | None = None
    display_name: str | None = None
    content_type: str | None = None
    exclude_tags_by_tag_set: str | None = None
    object_fingerprint: str | None = None


@dataclass(frozen=True)
class TagSummary:
    tag_id: str | None
    name: str | None
    display_name: str | None

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> TagSummary:
        return cls(
            tag_id=_optional_text(payload.get("id")),
            name=_optional_text(payload.get("name")),
            display_name=_optional_text(payload.get("display_name")),
        )

    def to_record(self) -> dict[str, str | None]:
        return {
            "id": self.tag_id,
            "name": self.name,
            "display_name": self.display_name,
        }


def build_tag_create_operation() -> Operation:
    """Represent the tenant tag-create endpoint omitted by the bundled schema."""

    return Operation(
        operation_id="v1_tags_create",
        method="post",
        path="/v1/tags",
        summary="Create tag",
        parameters=[],
        request_body=None,
        tags=["scenarios"],
        security=[{"Account Token": []}, {"JSON Web Token": []}],
    )


def normalize_tag_name(value: str) -> str:
    """Return the API-safe stable name used when a display name contains spaces."""

    cleaned = value.strip()
    if not cleaned:
        raise ValueError("tag name must be non-empty")
    normalized = (
        cleaned
        if _TAG_NAME_RE.fullmatch(cleaned)
        else re.sub(r"[^a-zA-Z0-9_-]+", "-", cleaned)
    )
    normalized = normalized.strip("-")
    if not normalized or len(normalized) > 50:
        raise ValueError(
            "tag name must normalize to 1-50 letters, numbers, hyphens, or underscores"
        )
    return normalized


def _tag_set_id(records: list[dict[str, Any]], reference: str) -> str:
    if _is_uuid(reference):
        return reference
    matches = {
        str(record.get("tag_set"))
        for record in records
        if str(record.get("tag_set_name") or "").casefold() == reference.casefold()
        and record.get("tag_set")
    }
    if not matches:
        raise ValueError(f"No tag set found with name '{reference}'.")
    if len(matches) > 1:
        raise ValueError(f"Multiple tag sets found with name '{reference}'. Use a tag set UUID.")
    return matches.pop()


def _exact_tag_matches(
    records: list[dict[str, Any]],
    reference: str,
    *,
    tag_set_id: str | None = None,
) -> list[dict[str, Any]]:
    reference_folded = reference.casefold()
    return [
        record
        for record in records
        if (tag_set_id is None or str(record.get("tag_set")) == tag_set_id)
        and reference_folded
        in {
            str(record.get("name") or "").casefold(),
            str(record.get("display_name") or "").casefold(),
        }
        and record.get("id")
    ]


def _bounded_lookup_results(
    client: AttackIQClient,
    operation: Operation,
    *,
    query_params: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return a complete bounded lookup or fail before a mutation can duplicate state."""

    records: list[dict[str, Any]] = []
    for page in range(1, _TAG_LOOKUP_MAX_PAGES + 1):
        payload = client.send(
            operation,
            path_params={},
            query_params={"page": page, "page_size": 200, **(query_params or {})},
            headers={},
        ).json()
        if not isinstance(payload, dict):
            raise ValueError(f"{operation.operation_id} response must be an object.")
        items = payload.get("results", [])
        if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
            raise ValueError(f"{operation.operation_id} results must be a list of objects.")
        records.extend(items)
        if not payload.get("next"):
            return records
    raise ValueError(
        f"{operation.operation_id} lookup exceeded {_TAG_LOOKUP_MAX_PAGES} pages; "
        "use a more specific UUID."
    )


def create_or_reuse_tag(
    context: ServiceContext,
    *,
    name: str,
    display_name: str,
    tag_set: str,
    insecure: bool,
    timeout: float | None,
    check_auth: bool = True,
) -> dict[str, Any]:
    """Create a tag only when an exact tag in the requested set does not exist."""

    safe_name = normalize_tag_name(name)
    display = display_name.strip()
    if not display:
        raise ValueError("display name must be non-empty")
    if len(display) > 120:
        raise ValueError("display name must be at most 120 characters")
    tag_set_reference = tag_set.strip()
    if not tag_set_reference:
        raise ValueError("tag set must be non-empty")
    list_op = context.spec.get_operation("v1_tags_list")
    create_op = build_tag_create_operation()
    if check_auth:
        ensure_auth(list_op, context.auth)
        ensure_auth(create_op, context.auth)
    with build_client(
        context.base_url,
        context.config,
        context.auth,
        insecure=insecure,
        timeout=timeout,
    ) as client:
        if _is_uuid(tag_set_reference):
            resolved_tag_set_id = tag_set_reference
            records = _bounded_lookup_results(
                client,
                list_op,
                query_params={"display_name": display},
            )
        else:
            records = _bounded_lookup_results(client, list_op)
            resolved_tag_set_id = _tag_set_id(records, tag_set_reference)
        matches = _exact_tag_matches(records, display, tag_set_id=resolved_tag_set_id)
        if not matches:
            name_records = _bounded_lookup_results(
                client,
                list_op,
                query_params={"name": safe_name},
            )
            name_matches = _exact_tag_matches(
                name_records,
                safe_name,
                tag_set_id=resolved_tag_set_id,
            )
            if name_matches:
                raise ValueError(
                    f"Tag name '{safe_name}' already exists in tag set "
                    f"'{tag_set_reference}' with a different display name."
                )
        if len(matches) > 1:
            raise ValueError(
                f"Multiple exact tags found for '{display}' in tag set '{tag_set_reference}'."
            )
        if matches:
            return {"action": "reused", "tag": matches[0]}
        body = {
            "name": safe_name,
            "display_name": display,
            "tag_set": resolved_tag_set_id,
        }
        payload = client.send(
            create_op,
            path_params={},
            query_params={},
            headers={},
            json_body=body,
        ).json()
    if not isinstance(payload, dict):
        raise ValueError("Create tag response must be an object.")
    return {"action": "created", "tag": payload}


def resolve_tag_reference(
    context: ServiceContext,
    *,
    tag: str,
    insecure: bool,
    timeout: float | None,
    client: AttackIQClient | None = None,
) -> str:
    """Resolve a tag UUID, internal name, or display name to one unique UUID."""

    reference = tag.strip()
    if not reference:
        raise ValueError("tag must be non-empty")
    if _is_uuid(reference):
        return reference
    op = context.spec.get_operation("v1_tags_list")
    ensure_auth(op, context.auth)

    def resolve(active_client: AttackIQClient) -> str:
        records = _bounded_lookup_results(
            active_client,
            op,
            query_params={"search": reference},
        )
        matches = _exact_tag_matches(records, reference)
        if not matches:
            raise ValueError(f"No tag found with name or display name '{reference}'.")
        ids = {str(record["id"]) for record in matches}
        if len(ids) != 1:
            choices = [
                TagChoice(
                    name=str(record.get("name") or ""),
                    display_name=_optional_text(record.get("display_name")),
                    tag_id=str(record["id"]),
                )
                for record in matches
            ]
            preview = ", ".join(choice.label() for choice in choices[:5])
            raise AmbiguousTagError(
                reference,
                choices,
                f"Multiple tags found for '{reference}': {preview}. Use a tag UUID instead.",
            )
        return ids.pop()

    if client is not None:
        return resolve(client)
    with build_client(
        context.base_url,
        context.config,
        context.auth,
        insecure=insecure,
        timeout=timeout,
    ) as active_client:
        return resolve(active_client)


def attach_tag_to_scenario(
    context: ServiceContext,
    *,
    scenario_id: str,
    tag: str,
    insecure: bool,
    timeout: float | None,
    check_auth: bool = True,
) -> dict[str, Any]:
    """Idempotently attach a resolved tag to one scenario."""

    try:
        uuid.UUID(scenario_id)
    except ValueError as exc:
        raise ValueError("scenario ID must be a valid UUID") from exc
    list_op = context.spec.get_operation("v1_tagged_items_list")
    create_op = context.spec.get_operation("v1_tagged_items_create")
    if check_auth:
        ensure_auth(list_op, context.auth)
        ensure_auth(create_op, context.auth)
    with build_client(
        context.base_url,
        context.config,
        context.auth,
        insecure=insecure,
        timeout=timeout,
    ) as client:
        tag_id = resolve_tag_reference(
            context,
            tag=tag,
            insecure=insecure,
            timeout=timeout,
            client=client,
        )
        query = {"content_type": "scenario", "object_id": scenario_id, "tag": tag_id}
        returned = _bounded_lookup_results(client, list_op, query_params=query)
        records = [
            record
            for record in returned
            if str(record.get("object_id")) == scenario_id
            and str(record.get("tag_id") or record.get("tag")) == tag_id
            and str(record.get("content_type")) == "scenario"
        ]
        if records:
            return {
                "action": "reused",
                "scenario_id": scenario_id,
                "tag_id": tag_id,
                "relation": records[0],
            }
        created = client.send(
            create_op,
            path_params={},
            query_params=query,
            headers={},
            json_body={"content_type": "scenario", "object_id": scenario_id, "tag": tag_id},
        ).json()
    if not isinstance(created, dict):
        raise ValueError("Attach scenario tag response must be an object.")
    return {"action": "created", "scenario_id": scenario_id, "tag_id": tag_id, "relation": created}


def build_tag_query_params(filters: TagFilters) -> dict[str, Any]:
    params: dict[str, Any] = {}
    if (search := _normalize_filter(filters.search)) is not None:
        params["search"] = search
    if (name := _normalize_filter(filters.name)) is not None:
        params["name"] = name
    if (display_name := _normalize_filter(filters.display_name)) is not None:
        params["display_name"] = display_name
    if (content_type := _normalize_filter(filters.content_type)) is not None:
        params["content_type"] = content_type
    if (exclude := _normalize_filter(filters.exclude_tags_by_tag_set)) is not None:
        # CLI validates UUID; we keep this builder simple.
        params["exclude_tags_by_tag_set"] = exclude
    if (fingerprint := _normalize_filter(filters.object_fingerprint)) is not None:
        params["object_fingerprint"] = fingerprint
    return params


def resolve_tag_filter(
    context: ServiceContext,
    *,
    tag: str | None,
    insecure: bool,
    timeout: float | None,
    client: AttackIQClient | None = None,
) -> str | None:
    if not tag:
        return None
    if _is_uuid(tag):
        return tag
    op = context.spec.get_operation("v1_tags_list")
    ensure_auth(op, context.auth)

    def _build_tag_choices(results: list[dict[str, Any]]) -> list[TagChoice]:
        choices: list[TagChoice] = []
        for record in results:
            name = str(record.get("name") or "")
            display_name = record.get("display_name")
            tag_id = str(record.get("id") or "unknown-id")
            choices.append(TagChoice(name=name, display_name=display_name, tag_id=tag_id))
        return choices

    def _resolve_tag_id(active_client: AttackIQClient) -> str:
        payload = active_client.send(
            op,
            path_params={},
            query_params={"name": tag, "page": 1, "page_size": 200},
            headers={},
        ).json()
        results = list(payload.get("results") or [])
        matches = [record for record in results if record.get("name") == tag]
        if matches:
            results = matches
        if not results:
            raise ValueError(f"No tag found with name '{tag}'.")
        tag_ids = [record.get("id") for record in results if record.get("id")]
        if len(tag_ids) == 1:
            return str(tag_ids[0])
        choices = _build_tag_choices(results)
        preview = ", ".join(choice.label() for choice in choices[:5])
        if len(choices) > 5:
            preview = f"{preview}, +{len(choices) - 5} more"
        message = f"Multiple tags found for '{tag}': {preview}. Use a tag UUID instead."
        raise AmbiguousTagError(tag, choices, message)

    if client is None:
        with build_client(
            context.base_url,
            context.config,
            context.auth,
            insecure=insecure,
            timeout=timeout,
        ) as active_client:
            return _resolve_tag_id(active_client)
    return _resolve_tag_id(client)


def build_tag_summary_records(items: list[dict[str, Any]]) -> list[dict[str, str | None]]:
    return [TagSummary.from_payload(item).to_record() for item in items]


def list_tags(
    context: ServiceContext,
    *,
    page: int | None,
    page_size: int,
    filters: TagFilters,
    insecure: bool,
    timeout: float | None,
    check_auth: bool = True,
) -> list[dict[str, Any]]:
    op = context.spec.get_operation("v1_tags_list")
    if check_auth:
        ensure_auth(op, context.auth)
    query_params = build_tag_query_params(filters)
    with build_client(
        context.base_url,
        context.config,
        context.auth,
        insecure=insecure,
        timeout=timeout,
    ) as client:
        if page is None:
            return list(
                paginate_results(
                    client,
                    op,
                    page_size=page_size,
                    query_params=query_params or None,
                )
            )
        payload = client.send(
            op,
            path_params={},
            query_params={"page": page, "page_size": page_size, **(query_params or {})},
            headers={},
        ).json()
    return list(payload.get("results") or [])


def fetch_tag_detail(
    context: ServiceContext,
    *,
    tag_id: str,
    insecure: bool,
    timeout: float | None,
) -> dict[str, Any]:
    op = context.spec.get_operation("v1_tags_retrieve")
    ensure_auth(op, context.auth)
    with build_client(
        context.base_url,
        context.config,
        context.auth,
        insecure=insecure,
        timeout=timeout,
    ) as client:
        payload = client.send(
            op,
            path_params={"id": tag_id},
            query_params={},
            headers={},
        ).json()
    if not isinstance(payload, dict):
        raise ValueError("Tag detail response must be an object.")
    return payload


def search_tags(
    context: ServiceContext,
    *,
    query: str,
    limit: int,
    insecure: bool,
    timeout: float | None,
    check_auth: bool = True,
) -> list[dict[str, Any]]:
    op = context.spec.get_operation("v1_tags_list")
    if check_auth:
        ensure_auth(op, context.auth)
    with build_client(
        context.base_url,
        context.config,
        context.auth,
        insecure=insecure,
        timeout=timeout,
    ) as client:
        results = list(
            paginate_results(
                client,
                op,
                page_size=limit,
                query_params={"search": query},
                max_pages=1,
            )
        )
    if len(results) > limit:
        return results[:limit]
    return results
