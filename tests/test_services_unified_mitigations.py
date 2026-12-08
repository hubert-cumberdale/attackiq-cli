from __future__ import annotations

import copy
import json
from contextlib import nullcontext
from pathlib import Path
from typing import Any, cast

import httpx
import pytest

import attackiq_cli.services_unified_mitigations as svc
from attackiq_cli.config import CliConfig
from attackiq_cli.service_core import ServiceContext, build_auth_context
from attackiq_cli.spec import SpecIndex

FIXTURE = Path(__file__).parent / "fixtures" / "unified_mitigations.json"
FIELDS = ["id", "name", "source_type", "severity", "stage", "is_active", "modified"]


@pytest.fixture
def payload() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(FIXTURE.read_text(encoding="utf-8")))


@pytest.fixture
def context() -> ServiceContext:
    config = CliConfig()
    return ServiceContext(
        config=config,
        base_url="https://api.example.com",
        auth=build_auth_context(config, preferred_scheme="none"),
        spec=SpecIndex.from_file(Path("src/attackiq_cli/openapi.yaml")),
    )


def test_projection_excludes_sensitive_fields_and_preserves_types(payload):
    original = copy.deepcopy(payload)
    records = svc.build_unified_mitigation_summary_records(payload["results"])
    assert all(list(row) == FIELDS for row in records)
    assert "PRIVATE_FIXTURE_MARKER" not in json.dumps(records)
    assert records[0]["is_active"] is True
    assert records[1] == dict.fromkeys(FIELDS) | {"name": "Minimal synthetic rule"}
    assert payload == original


@pytest.mark.parametrize("prefix", ["=", "+", "-", "@", "  ="])
def test_names_are_formula_safe_in_shared_projection(prefix):
    records = svc.build_unified_mitigation_summary_records([{"name": prefix + "Synthetic"}])
    assert records[0]["name"] == "'" + (prefix + "Synthetic").strip()


def test_names_are_bounded():
    records = svc.build_unified_mitigation_summary_records([{"name": "=" + "x" * 300}])
    assert len(records[0]["name"]) == 200
    assert records[0]["name"].startswith("'=")


@pytest.mark.parametrize("value", ["line\nbreak", "tab\tname", "\x1b[31m", "\u202ename", "\ud800"])
def test_names_reject_controls_and_invalid_unicode(value):
    with pytest.raises(ValueError, match="Invalid unified mitigation field: name"):
        svc.build_unified_mitigation_summary_records([{"name": value}])


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", "PRIVATE_FIXTURE_MARKER"),
        ("id", {}),
        ("name", None),
        ("name", {}),
        ("name", "   "),
        ("source_type", "PRIVATE_FIXTURE_MARKER"),
        ("source_type", []),
        ("severity", 1),
        ("severity", "urgent"),
        ("stage", "production"),
        ("is_active", "false"),
        ("is_active", 0),
        ("modified", "2026-02-30T00:00:00Z"),
        ("modified", "2026-11-25"),
        ("modified", "2026-11-25T12:00:00"),
        ("modified", {}),
    ],
)
def test_malformed_fields_fail_without_values(field, value):
    with pytest.raises(ValueError) as error:
        svc.build_unified_mitigation_summary_records([{"name": "Synthetic", field: value}])
    assert str(error.value) == f"Invalid unified mitigation field: {field}."


def test_query_mapping_and_inactive_scope():
    assert svc.build_unified_mitigation_query_params(
        svc.UnifiedMitigationFilters(
            source_type=" CUSTOM ",
            severity="high",
            stage="test",
            is_active=False,
            include_inactive=True,
            include_empty_content=True,
        )
    ) == {
        "source_type": "custom",
        "severity": "high",
        "stage": "test",
        "is_active": False,
        "include_inactive": True,
        "include_empty_content": True,
    }


@pytest.mark.parametrize(
    "filters",
    [
        svc.UnifiedMitigationFilters(source_type="unknown"),
        svc.UnifiedMitigationFilters(severity="unknown"),
        svc.UnifiedMitigationFilters(stage="unknown"),
        svc.UnifiedMitigationFilters(is_active=False),
        svc.UnifiedMitigationFilters(is_active=cast(Any, "false")),
        svc.UnifiedMitigationFilters(include_inactive=cast(Any, 1)),
        svc.UnifiedMitigationFilters(include_empty_content=cast(Any, "false")),
    ],
)
def test_invalid_filters_fail(filters):
    with pytest.raises(ValueError):
        svc.build_unified_mitigation_query_params(filters)


def test_only_bounded_get_list_is_called(monkeypatch, context, payload, caplog):
    calls = []

    class Client:
        def send(self, operation, **kwargs):
            calls.append((operation, kwargs))
            return httpx.Response(200, json=payload)

    def build_client(*_args, **kwargs):
        assert kwargs == {"insecure": False, "timeout": 5.0}
        return nullcontext(Client())

    monkeypatch.setattr(svc, "build_client", build_client)
    records = svc.list_unified_mitigations(
        context,
        filters=svc.UnifiedMitigationFilters(),
        page=2,
        page_size=50,
        insecure=False,
        timeout=5.0,
        check_auth=False,
    )
    assert len(calls) == 1  # next URL in fixture is never followed
    operation, kwargs = calls[0]
    assert operation.operation_id == "v1_unified_mitigations_with_relations_list"
    assert operation.method.lower() == "get"
    assert operation.path == "/v1/unified_mitigations_with_relations"
    assert kwargs == {
        "path_params": {},
        "headers": {},
        "query_params": {
            "page": 2,
            "page_size": 50,
            "include_inactive": False,
            "include_empty_content": False,
        },
    }
    assert "PRIVATE_FIXTURE_MARKER" not in json.dumps(records) + caplog.text


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {},
        {"results": None},
        {"results": {}},
        {"results": [None]},
        {"results": ["PRIVATE_FIXTURE_MARKER"]},
    ],
)
def test_malformed_envelopes_and_rows(payload):
    with pytest.raises(ValueError) as error:
        svc.summarize_unified_mitigation_page(payload, page_size=50)
    assert "PRIVATE_FIXTURE_MARKER" not in str(error.value)


def test_empty_page_and_oversized_page():
    assert svc.summarize_unified_mitigation_page({"results": []}, page_size=1) == []
    with pytest.raises(ValueError, match="exceeds requested page size"):
        svc.summarize_unified_mitigation_page(
            {"results": [{"name": "Synthetic"}] * 2},
            page_size=1,
        )


@pytest.mark.parametrize(("page", "page_size"), [(0, 50), (1, 0), (1, 201), (None, 50), (True, 50)])
def test_invalid_pagination_precedes_client_creation(monkeypatch, context, page, page_size):
    def forbidden(*_args, **_kwargs):
        pytest.fail("client must not be created")

    monkeypatch.setattr(svc, "build_client", forbidden)
    with pytest.raises(ValueError):
        svc.list_unified_mitigations(
            context,
            filters=svc.UnifiedMitigationFilters(),
            page=page,
            page_size=page_size,
            insecure=False,
            timeout=None,
            check_auth=False,
        )


@pytest.mark.parametrize(
    ("method", "path"),
    [("post", "/v1/unified_mitigations_with_relations"), ("get", "/v1/unified_mitigations")],
)
def test_custom_spec_cannot_redirect_to_adjacent_operations(monkeypatch, context, method, path):
    operation = context.spec.get_operation("v1_unified_mitigations_with_relations_list")
    from dataclasses import replace

    monkeypatch.setattr(
        context.spec,
        "get_operation",
        lambda _: replace(
            operation,
            method=method,
            path=path,
        ),
    )
    with pytest.raises(ValueError, match="requires the read-only list operation"):
        svc.list_unified_mitigations(
            context,
            filters=svc.UnifiedMitigationFilters(),
            page=1,
            page_size=50,
            insecure=False,
            timeout=None,
            check_auth=False,
        )
