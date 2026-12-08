from __future__ import annotations

from typing import Any, Literal, cast

import attackiq_cli.services as services
import attackiq_cli.services_tags as services_tags
from attackiq_cli.client import AuthContext
from attackiq_cli.config import CliConfig
from attackiq_cli.spec import Operation, SpecIndex


def operation(operation_id: str, method: str = "get") -> Operation:
    paths = {
        "v1_tags_list": "/v1/tags",
        "v1_tagged_items_list": "/v1/tagged_items",
        "v1_tagged_items_create": "/v1/tagged_items",
    }
    return Operation(
        operation_id=operation_id,
        method=method,
        path=paths[operation_id],
        summary="",
        parameters=[],
        request_body=None,
        tags=[],
        security=[],
    )


class SpecStub:
    def get_operation(self, operation_id: str) -> Operation:
        return operation(operation_id, "post" if operation_id.endswith("create") else "get")


class ResponseStub:
    def __init__(self, payload: object) -> None:
        self.payload = payload

    def json(self) -> object:
        return self.payload


class ClientStub:
    def __init__(self, tags: list[dict[str, Any]], relations: list[dict[str, Any]] | None = None):
        self.tags = tags
        self.relations = relations or []
        self.calls: list[dict[str, Any]] = []

    def send(self, op: Operation, **kwargs: Any) -> ResponseStub:
        self.calls.append({"operation": op, **kwargs})
        if op.operation_id == "v1_tags_list":
            return ResponseStub({"results": self.tags, "next": None})
        if op.operation_id == "v1_tags_create":
            return ResponseStub({"id": "new-tag", **kwargs["json_body"]})
        if op.operation_id == "v1_tagged_items_list":
            return ResponseStub({"results": self.relations, "next": None})
        if op.operation_id == "v1_tagged_items_create":
            return ResponseStub({"id": "new-relation", **kwargs["json_body"]})
        raise AssertionError(op.operation_id)


class ClientManager:
    def __init__(self, client: ClientStub) -> None:
        self.client = client

    def __enter__(self) -> ClientStub:
        return self.client

    def __exit__(self, *_args: object) -> Literal[False]:
        return False


def context() -> services.ServiceContext:
    return services.ServiceContext(
        config=CliConfig(),
        base_url="https://api.example.com",
        auth=AuthContext(account_token="token", jwt=None),
        spec=cast(SpecIndex, SpecStub()),
    )


def test_create_tag_reuses_exact_display_name_in_requested_set(monkeypatch) -> None:
    client = ClientStub(
        [
            {
                "id": "tag-1",
                "name": "CVE-2023-27997",
                "display_name": "CVE-2023-27997",
                "tag_set": "set-cve",
                "tag_set_name": "CVE",
            }
        ]
    )
    monkeypatch.setattr(
        services_tags, "build_client", lambda *_args, **_kwargs: ClientManager(client)
    )

    result = services.create_or_reuse_tag(
        context(),
        name="CVE-2023-27997",
        display_name="CVE-2023-27997",
        tag_set="CVE",
        insecure=False,
        timeout=None,
        check_auth=False,
    )

    assert result["action"] == "reused"
    assert not any(call["operation"].operation_id == "v1_tags_create" for call in client.calls)


def test_create_tag_normalizes_name_and_creates_once(monkeypatch) -> None:
    client = ClientStub(
        [
            {
                "id": "seed",
                "name": "Cisco",
                "display_name": "Cisco",
                "tag_set": "set-vendor",
                "tag_set_name": "Vendor",
            }
        ]
    )
    monkeypatch.setattr(
        services_tags, "build_client", lambda *_args, **_kwargs: ClientManager(client)
    )

    result = services.create_or_reuse_tag(
        context(),
        name="Microsoft Exchange",
        display_name="Microsoft Exchange",
        tag_set="Vendor",
        insecure=False,
        timeout=None,
        check_auth=False,
    )

    assert result["action"] == "created"
    create_call = next(
        call for call in client.calls if call["operation"].operation_id == "v1_tags_create"
    )
    assert create_call["json_body"]["name"] == "Microsoft-Exchange"
    assert create_call["json_body"]["tag_set"] == "set-vendor"
    assert "visible" not in create_call["json_body"]


def test_create_tag_rejects_normalized_name_collision(monkeypatch) -> None:
    client = ClientStub(
        [
            {
                "id": "tag-1",
                "name": "Microsoft-Exchange",
                "display_name": "Different Label",
                "tag_set": "set-vendor",
                "tag_set_name": "Vendor",
            }
        ]
    )
    monkeypatch.setattr(
        services_tags, "build_client", lambda *_args, **_kwargs: ClientManager(client)
    )

    try:
        services.create_or_reuse_tag(
            context(),
            name="Microsoft Exchange",
            display_name="Microsoft Exchange",
            tag_set="Vendor",
            insecure=False,
            timeout=None,
            check_auth=False,
        )
    except ValueError as exc:
        assert "already exists" in str(exc)
    else:
        raise AssertionError("normalized name collision must fail closed")

    assert not any(call["operation"].operation_id == "v1_tags_create" for call in client.calls)


def test_attach_scenario_tag_reuses_existing_relation(monkeypatch) -> None:
    scenario_id = "00000000-0000-0000-0000-000000000001"
    client = ClientStub(
        [{"id": "tag-1", "name": "Cisco", "display_name": "Cisco"}],
        relations=[
            {
                "id": "relation-1",
                "content_type": "scenario",
                "object_id": scenario_id,
                "tag_id": "tag-1",
            }
        ],
    )
    monkeypatch.setattr(
        services_tags, "build_client", lambda *_args, **_kwargs: ClientManager(client)
    )
    monkeypatch.setattr(services_tags, "ensure_auth", lambda *_args, **_kwargs: [])

    result = services.attach_tag_to_scenario(
        context(),
        scenario_id=scenario_id,
        tag="Cisco",
        insecure=False,
        timeout=None,
        check_auth=False,
    )

    assert result["action"] == "reused"
    assert not any(
        call["operation"].operation_id == "v1_tagged_items_create" for call in client.calls
    )


def test_attach_scenario_tag_ignores_unrelated_relation(monkeypatch) -> None:
    scenario_id = "00000000-0000-0000-0000-000000000001"
    client = ClientStub(
        [{"id": "tag-1", "name": "Cisco", "display_name": "Cisco"}],
        relations=[
            {
                "id": "relation-other-tag",
                "content_type": "scenario",
                "object_id": scenario_id,
                "tag_id": "tag-2",
            }
        ],
    )
    monkeypatch.setattr(
        services_tags, "build_client", lambda *_args, **_kwargs: ClientManager(client)
    )
    monkeypatch.setattr(services_tags, "ensure_auth", lambda *_args, **_kwargs: [])

    result = services.attach_tag_to_scenario(
        context(),
        scenario_id=scenario_id,
        tag="Cisco",
        insecure=False,
        timeout=None,
        check_auth=False,
    )

    assert result["action"] == "created"


def test_attach_scenario_tag_creates_missing_relation(monkeypatch) -> None:
    scenario_id = "00000000-0000-0000-0000-000000000001"
    client = ClientStub([{"id": "tag-1", "name": "Cisco", "display_name": "Cisco"}])
    monkeypatch.setattr(
        services_tags, "build_client", lambda *_args, **_kwargs: ClientManager(client)
    )
    monkeypatch.setattr(services_tags, "ensure_auth", lambda *_args, **_kwargs: [])

    result = services.attach_tag_to_scenario(
        context(),
        scenario_id=scenario_id,
        tag="Cisco",
        insecure=False,
        timeout=None,
        check_auth=False,
    )

    assert result["action"] == "created"
    create_call = next(
        call for call in client.calls if call["operation"].operation_id == "v1_tagged_items_create"
    )
    assert create_call["json_body"] == {
        "content_type": "scenario",
        "object_id": scenario_id,
        "tag": "tag-1",
    }


def test_attach_scenario_tag_reuses_relation_from_later_page(monkeypatch) -> None:
    scenario_id = "00000000-0000-0000-0000-000000000001"

    class PaginatedClientStub(ClientStub):
        def send(self, op: Operation, **kwargs: Any) -> ResponseStub:
            if op.operation_id != "v1_tagged_items_list":
                return super().send(op, **kwargs)
            self.calls.append({"operation": op, **kwargs})
            if kwargs["query_params"]["page"] == 1:
                return ResponseStub(
                    {
                        "results": [
                            {
                                "id": "unrelated",
                                "content_type": "scenario",
                                "object_id": scenario_id,
                                "tag_id": "tag-2",
                            }
                        ],
                        "next": "page-2",
                    }
                )
            return ResponseStub(
                {
                    "results": [
                        {
                            "id": "relation-1",
                            "content_type": "scenario",
                            "object_id": scenario_id,
                            "tag_id": "tag-1",
                        }
                    ],
                    "next": None,
                }
            )

    client = PaginatedClientStub(
        [{"id": "tag-1", "name": "Cisco", "display_name": "Cisco"}]
    )
    monkeypatch.setattr(
        services_tags, "build_client", lambda *_args, **_kwargs: ClientManager(client)
    )
    monkeypatch.setattr(services_tags, "ensure_auth", lambda *_args, **_kwargs: [])

    result = services.attach_tag_to_scenario(
        context(),
        scenario_id=scenario_id,
        tag="Cisco",
        insecure=False,
        timeout=None,
        check_auth=False,
    )

    assert result["action"] == "reused"
    assert not any(
        call["operation"].operation_id == "v1_tagged_items_create" for call in client.calls
    )


def test_attach_scenario_tag_fails_closed_when_lookup_is_truncated(monkeypatch) -> None:
    scenario_id = "00000000-0000-0000-0000-000000000001"

    class TruncatedClientStub(ClientStub):
        def send(self, op: Operation, **kwargs: Any) -> ResponseStub:
            if op.operation_id != "v1_tagged_items_list":
                return super().send(op, **kwargs)
            self.calls.append({"operation": op, **kwargs})
            return ResponseStub({"results": [], "next": "another-page"})

    client = TruncatedClientStub(
        [{"id": "tag-1", "name": "Cisco", "display_name": "Cisco"}]
    )
    monkeypatch.setattr(
        services_tags, "build_client", lambda *_args, **_kwargs: ClientManager(client)
    )
    monkeypatch.setattr(services_tags, "ensure_auth", lambda *_args, **_kwargs: [])

    try:
        services.attach_tag_to_scenario(
            context(),
            scenario_id=scenario_id,
            tag="Cisco",
            insecure=False,
            timeout=None,
            check_auth=False,
        )
    except ValueError as exc:
        assert "lookup exceeded 10 pages" in str(exc)
    else:
        raise AssertionError("truncated relation lookup must fail closed")

    assert not any(
        call["operation"].operation_id == "v1_tagged_items_create" for call in client.calls
    )
