from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any, Literal, cast

import pytest

import attackiq_cli.backup as backup
import attackiq_cli.backup_artifacts as backup_artifacts
import attackiq_cli.backup_catalog as backup_catalog
from attackiq_cli.client import AttackIQClient
from attackiq_cli.config import CliConfig
from attackiq_cli.services import ServiceContext, build_auth_context
from attackiq_cli.spec import Operation, SpecIndex


def _operation(operation_id: str, path: str) -> Operation:
    return Operation(
        operation_id=operation_id,
        method="get",
        path=path,
        summary="",
        parameters=[],
        request_body=None,
        tags=[],
        security=[],
    )


class SpecStub:
    def get_operation(self, operation_id: str) -> Operation:
        paths = {
            "v1_company_connectors_list": "/v1/company_connectors",
            "v1_source_types_list": "/v1/source_types",
            "v1_unified_mitigations_with_relations_list": "/v1/unified_mitigations_with_relations",
        }
        return _operation(operation_id, paths[operation_id])


def _context() -> ServiceContext:
    return ServiceContext(
        config=CliConfig(),
        base_url="https://api.example.com",
        auth=build_auth_context(CliConfig(), preferred_scheme="none"),
        spec=cast(SpecIndex, SpecStub()),
    )


class ResponseStub:
    def __init__(self, payload: Any):
        self._payload = payload

    def json(self) -> Any:
        return self._payload


class ClientStub:
    def __init__(self, responses: dict[str, list[dict[str, Any]]]):
        self.responses = responses
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def send(self, operation: Operation, *, query_params, **_kwargs) -> ResponseStub:
        self.calls.append((operation.operation_id, dict(query_params)))
        payloads = self.responses[operation.operation_id]
        if not payloads:
            raise AssertionError(f"Unexpected call for {operation.operation_id}")
        return ResponseStub(payloads.pop(0))


class ClientManager:
    def __init__(self, client: ClientStub):
        self.client = client

    def __enter__(self) -> ClientStub:
        return self.client

    def __exit__(self, exc_type, exc, tb) -> Literal[False]:
        return False


def _options(output_dir: Path, *, include: str | None = None) -> backup.ConfigBackupOptions:
    return backup.ConfigBackupOptions(
        output_dir=output_dir,
        domains=backup.normalize_backup_domains(include),
        page_size=100,
        max_pages=None,
        company_id=None,
        endpoint_catalog=None,
        tenant_alias="tenant-a",
        command="attackiq backup configs",
        insecure=False,
        timeout=None,
    )


def _fixture_json(name: str) -> Any:
    fixture_path = Path("tests/fixtures/config_backup") / name
    return json.loads(fixture_path.read_text(encoding="utf-8"))


def test_redact_backup_payload_redacts_nested_secrets_and_preserves_mapping_fields() -> None:
    payload = {
        "records": [
            {
                "id": "rule-1",
                "name": "Rule One",
                "mapping": {"source_field": "hostname", "target_field": "asset"},
                "configuration": {"password": "raw-password", "host": "example.com"},
                "metadata": {
                    "api_token": "raw-token",
                    "download_url": "https://example.com/file?sig=raw-signature",
                },
                "certificate": "-----BEGIN CERTIFICATE-----\nraw-cert\n-----END CERTIFICATE-----",
                "rule_content": "title: keep benign detection content",
            }
        ]
    }

    redacted, report = backup.redact_backup_payload(payload)
    encoded = json.dumps(redacted, sort_keys=True)

    assert report.redacted_count == 4
    assert "raw-password" not in encoded
    assert "raw-token" not in encoded
    assert "raw-signature" not in encoded
    assert "raw-cert" not in encoded
    assert "hostname" in encoded
    assert "keep benign detection content" in encoded


def test_run_configuration_backup_writes_redacted_artifacts_and_manifest(
    monkeypatch, tmp_path
) -> None:
    client = ClientStub(
        {
            "v1_company_connectors_list": [
                {
                    "results": [
                        {
                            "id": "company-connector-1",
                            "display_name": "Sentinel",
                            "company": {"id": "company-1", "name": "Tenant"},
                            "connector": {"id": "connector-1", "name": "Connector"},
                            "configuration": {"client_secret": "integration-secret"},
                        }
                    ],
                    "next": None,
                }
            ],
            "v1_source_types_list": [
                {
                    "results": [
                        {
                            "id": "source-type-1",
                            "name": "Alert",
                            "api_token": "source-secret",
                        }
                    ],
                    "next": None,
                }
            ],
            "v1_unified_mitigations_with_relations_list": [
                {
                    "results": [
                        {
                            "id": "rule-1",
                            "name": "Detection Rule",
                            "content": "title: keep rule content",
                            "signed_url": "https://example.com/rule?X-Amz-Signature=secret",
                        }
                    ],
                    "next": None,
                }
            ],
        }
    )
    monkeypatch.setattr(backup, "build_client", lambda *_args, **_kwargs: ClientManager(client))

    manifest = backup.run_configuration_backup(_context(), _options(tmp_path / "backup"))

    assert {artifact["domain"] for artifact in manifest["artifacts"]} == {
        "integrations",
        "source-types",
        "detection-rules",
    }
    assert (
        "v1_source_types_list",
        {"page": 1, "page_size": 100, "company": "company-1", "connector": "connector-1"},
    ) in client.calls
    for path in (tmp_path / "backup").glob("*.json"):
        text = path.read_text(encoding="utf-8")
        assert "integration-secret" not in text
        assert "source-secret" not in text
        assert "X-Amz-Signature=secret" not in text
    assert "keep rule content" in (tmp_path / "backup" / "detection-rules.json").read_text(
        encoding="utf-8"
    )


def test_fetch_paginated_records_rejects_malformed_results() -> None:
    client = ClientStub(
        {
            "v1_company_connectors_list": [
                {"results": {"id": "connector-1"}, "next": None},
            ]
        }
    )

    with pytest.raises(backup.BackupError, match="results must be a list"):
        backup.fetch_paginated_records(
            cast(AttackIQClient, client),
            _operation("v1_company_connectors_list", "/v1/company_connectors"),
            page_size=100,
            max_pages=None,
            response_label="Integration connector list",
        )


def test_fetch_paginated_records_respects_max_pages() -> None:
    client = ClientStub(
        {
            "v1_company_connectors_list": [
                {"results": [{"id": "connector-1"}], "next": "page-2"},
                {"results": [{"id": "connector-2"}], "next": None},
            ]
        }
    )

    records = backup.fetch_paginated_records(
        cast(AttackIQClient, client),
        _operation("v1_company_connectors_list", "/v1/company_connectors"),
        page_size=100,
        max_pages=1,
        response_label="Integration connector list",
    )

    assert records == [{"id": "connector-1"}]
    assert len(client.calls) == 1


def test_endpoint_catalog_rejects_write_like_backup_entries() -> None:
    catalog = {
        "version": 1,
        "endpoints": [
            {
                "domain": "tenant-sso",
                "method": "POST",
                "path": "/v1/sso",
                "classification": "write-like",
                "pagination": "none",
                "response_kind": "object",
            }
        ],
    }

    entries = {entry.domain: entry for entry in backup_catalog.validate_endpoint_catalog(catalog)}
    with pytest.raises(backup.BackupError, match="write-like"):
        backup_catalog.validate_requested_domains(("tenant-sso",), entries)


@pytest.mark.parametrize(
    "payload",
    [
        '{"version": 0, "version": 1, "endpoints": []}',
        '{"version": 1, "endpoints": [], "endpoints": []}',
        '{"version": 1, "endpoints": [{"method": "POST", "method": "GET"}]}',
        '{"version": 1, "endpoints": [{"classification": "write-like", '
        '"classification": "backup-safe"}]}',
        '{"version": 1, "endpoints": [{"query_params": '
        '{"nested": {"private-key": "secret-a", "private-key": "secret-b"}}}]}',
    ],
)
def test_endpoint_catalog_rejects_duplicate_keys_before_validation(tmp_path, payload) -> None:
    path = tmp_path / "catalog.json"
    path.write_text(payload, encoding="utf-8")
    with pytest.raises(backup_catalog.BackupError, match="duplicate JSON object keys") as error:
        backup_catalog.load_endpoint_catalog(path)
    assert "private-key" not in str(error.value)
    assert "secret-a" not in str(error.value)
    assert "secret-b" not in str(error.value)


def test_endpoint_catalog_loads_valid_json(tmp_path) -> None:
    path = tmp_path / "catalog.json"
    path.write_text('{"version": 1, "endpoints": []}', encoding="utf-8")
    assert backup_catalog.load_endpoint_catalog(path) == {}


@pytest.mark.parametrize("number", ["NaN", "Infinity", "-Infinity", "1e999", "-1e999"])
def test_endpoint_catalog_rejects_nonfinite_numbers_before_side_effects(
    tmp_path, monkeypatch, number
) -> None:
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        '{"version": 1, "endpoints": [{"domain": "example", "method": "GET", '
        '"path": "/v1/example", "classification": "backup-safe", '
        '"query_params": {"private-field": ' + number + '}}]}',
        encoding="utf-8",
    )
    output = tmp_path / "backup"

    def forbidden_client(*_args, **_kwargs):
        pytest.fail("invalid catalog reached client creation")

    monkeypatch.setattr(backup, "build_client", forbidden_client)
    options = replace(_options(output), endpoint_catalog=catalog)
    with pytest.raises(backup.BackupError, match="JSON numbers must be finite") as error:
        backup.run_configuration_backup(_context(), options)
    assert "private-field" not in str(error.value)
    assert number not in str(error.value)
    assert not output.exists()


@pytest.mark.parametrize("number", ["0", "-2", "0.125", "1e2"])
def test_endpoint_catalog_preserves_finite_query_numbers(tmp_path, number) -> None:
    path = tmp_path / "catalog.json"
    path.write_text(
        '{"version": 1, "endpoints": [{"domain": "example", "method": "GET", '
        '"path": "/v1/example", "classification": "backup-safe", '
        '"query_params": {"limit": ' + number + '}}]}',
        encoding="utf-8",
    )
    entries = backup_catalog.load_endpoint_catalog(path)
    assert entries["example"].query_params["limit"] == json.loads(number)


@pytest.mark.parametrize("version", [True, False, None, "1", 0, 2])
def test_endpoint_catalog_rejects_invalid_version(version) -> None:
    with pytest.raises(backup.BackupError, match="version must be 1"):
        backup_catalog.validate_endpoint_catalog({"version": version, "endpoints": []})


@pytest.mark.parametrize("level", ["root", "entry"])
@pytest.mark.parametrize("field", ["query_param", "sensitive_field", "private-extension"])
def test_catalog_rejects_undeclared_fields_before_side_effects(
    tmp_path, monkeypatch, level, field
) -> None:
    entry: dict[str, Any] = {
        "domain": "example", "method": "GET", "path": "/v1/example",
        "classification": "backup-safe",
    }
    payload: dict[str, Any] = {"version": 1, "endpoints": [entry]}
    (payload if level == "root" else entry)[field] = "private-value"
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps(payload), encoding="utf-8")
    output = tmp_path / "backup"

    def forbidden_client(*_args, **_kwargs):
        pytest.fail("undeclared catalog fields reached client creation")

    monkeypatch.setattr(backup, "build_client", forbidden_client)
    with pytest.raises(backup.BackupError, match="contains undeclared fields") as error:
        backup.run_configuration_backup(
            _context(), replace(_options(output), endpoint_catalog=catalog)
        )
    assert field not in str(error.value)
    assert "private-value" not in str(error.value)
    assert not output.exists()


def test_catalog_field_allowlists_match_published_schema() -> None:
    schema = json.loads(Path("docs/CONFIGURATION_BACKUP_ENDPOINT_CATALOG.schema.json").read_text())
    assert schema["additionalProperties"] is False
    assert set(schema["properties"]) == backup_catalog.CATALOG_ROOT_FIELDS
    entry_schema = schema["properties"]["endpoints"]["items"]
    assert entry_schema["additionalProperties"] is False
    assert set(entry_schema["properties"]) == backup_catalog.CATALOG_ENTRY_FIELDS


def test_catalog_preserves_endpoint_specific_query_parameter_names() -> None:
    query = {"custom_filter": "value", "include_inactive": False}
    entries = backup_catalog.validate_endpoint_catalog({"version": 1, "endpoints": [{
        "domain": "example", "method": "GET", "path": "/v1/example",
        "classification": "backup-safe", "query_params": query,
    }]})
    assert entries[0].query_params == query


@pytest.mark.parametrize(
    "field,value",
    [
        ("pagination", None), ("pagination", False), ("pagination", ""),
        ("response_kind", None), ("response_kind", 3), ("response_kind", "  "),
        ("required_params", None), ("sensitive_fields", None), ("operation_id", None),
        ("query_params", {"private-name": {"private-value": 1}}),
        ("query_params", {"private-name": ["private-value"]}),
    ],
)
def test_catalog_rejects_wrong_field_types_before_side_effects(
    tmp_path, monkeypatch, field, value
) -> None:
    entry = {
        "domain": "example", "method": "GET", "path": "/v1/example",
        "classification": "backup-safe", field: value,
    }
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps({"version": 1, "endpoints": [entry]}), encoding="utf-8")
    output = tmp_path / "backup"

    def forbidden_client(*_args, **_kwargs):
        pytest.fail("invalid catalog field type reached client creation")

    monkeypatch.setattr(backup, "build_client", forbidden_client)
    with pytest.raises(backup.BackupError) as error:
        backup.run_configuration_backup(
            _context(), replace(_options(output), endpoint_catalog=catalog)
        )
    assert "private-name" not in str(error.value)
    assert "private-value" not in str(error.value)
    assert not output.exists()


@pytest.mark.parametrize("pagination,kind", [(None, "paginated-list"), ("none", "object")])
def test_catalog_omitted_fields_retain_defaults(pagination, kind) -> None:
    entry = {
        "domain": "example", "method": "GET", "path": "/v1/example",
        "classification": "backup-safe",
    }
    if pagination is not None:
        entry["pagination"] = pagination
    result = backup_catalog.validate_endpoint_catalog({"version": 1, "endpoints": [entry]})[0]
    assert result.pagination == (pagination or "page")
    assert result.response_kind == kind
    assert result.required_params == ()
    assert result.sensitive_fields == ()
    assert result.operation_id is None


def test_catalog_preserves_all_scalar_query_types() -> None:
    query = {"text": "value", "int": 2, "float": 0.5, "bool": False, "null": None}
    result = backup_catalog.validate_endpoint_catalog({"version": 1, "endpoints": [{
        "domain": "example", "method": "GET", "path": "/v1/example",
        "classification": "backup-safe", "query_params": query,
    }]})[0]
    assert result.query_params == query


@pytest.mark.parametrize("path", [
    "https://example.invalid/v1/example", "//example.invalid/v1/example", "v1/example",
    "%2fv1/example",
    "/v1/example?private=value", "/v1/example#private", "/v1/../other", "/v1/./other",
    "/v1/%2e%2e/other", "/%2fexample.invalid/v1/example", "/v1/%5cother",
    "/v1/example%3fprivate=value", "/v1/example%23private", "/v1/example%0a",
    "/v1/example%zz", "/v1/example%ff", "/v1/example\nother", "/v1/example other",
])
def test_catalog_rejects_invalid_paths_before_side_effects(tmp_path, monkeypatch, path) -> None:
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps({"version": 1, "endpoints": [{
        "domain": "example", "method": "GET", "path": path, "classification": "backup-safe",
    }]}), encoding="utf-8")
    output = tmp_path / "backup"

    def forbidden_client(*_args, **_kwargs):
        pytest.fail("invalid catalog path reached client creation")

    monkeypatch.setattr(backup, "build_client", forbidden_client)
    with pytest.raises(backup.BackupError, match="path must be root-relative") as error:
        backup.run_configuration_backup(
            _context(), replace(_options(output), endpoint_catalog=catalog)
        )
    assert path not in str(error.value)
    assert not output.exists()


@pytest.mark.parametrize("path", ["/v1/example", "/v1/example/", "/v1/example.json"])
def test_catalog_preserves_valid_endpoint_paths(path) -> None:
    entries = backup_catalog.validate_endpoint_catalog({"version": 1, "endpoints": [{
        "domain": "example", "method": "GET", "path": path, "classification": "backup-safe",
    }]})
    assert entries[0].path == path


@pytest.mark.parametrize(
    "domain", ["a/b", "a?b", "a_b", "../outside", "-leading", "manifest", "MANIFEST"]
)
def test_catalog_rejects_unsafe_artifact_domain_before_side_effects(
    tmp_path, monkeypatch, domain
) -> None:
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps({"version": 1, "endpoints": [{
        "domain": domain, "method": "GET", "path": "/v1/example",
        "classification": "backup-safe",
    }]}), encoding="utf-8")
    output = tmp_path / "backup"

    def forbidden_client(*_args, **_kwargs):
        pytest.fail("unsafe domain reached client creation")

    monkeypatch.setattr(backup, "build_client", forbidden_client)
    with pytest.raises(backup.BackupError, match="domain must use") as error:
        backup.run_configuration_backup(
            _context(), replace(_options(output), endpoint_catalog=catalog)
        )
    assert domain not in str(error.value) or domain.lower() == "manifest"
    assert not output.exists()


@pytest.mark.parametrize("domain", ["a", "1-example", "example-domain", "EXAMPLE-DOMAIN"])
def test_catalog_valid_domain_preserves_case_normalization(domain) -> None:
    entries = backup_catalog.validate_endpoint_catalog({"version": 1, "endpoints": [{
        "domain": domain, "method": "GET", "path": "/v1/example",
        "classification": "backup-safe",
    }]})
    assert entries[0].domain == domain.lower()


def test_duplicate_catalog_fails_before_client_or_output_creation(tmp_path, monkeypatch) -> None:
    catalog = tmp_path / "catalog.json"
    catalog.write_text('{"version": 1, "version": 1, "endpoints": []}', encoding="utf-8")
    output = tmp_path / "backup"

    def forbidden_client(*_args, **_kwargs):
        pytest.fail("invalid catalog reached client creation")

    monkeypatch.setattr(backup, "build_client", forbidden_client)
    options = replace(_options(output), endpoint_catalog=catalog)
    with pytest.raises(backup.BackupError, match="duplicate JSON object keys"):
        backup.run_configuration_backup(_context(), options)
    assert not output.exists()


def test_malformed_later_page_does_not_publish_artifact_or_manifest(tmp_path, monkeypatch) -> None:
    client = ClientStub({"v1_company_connectors_list": [
        {"results": [{"id": "connector-1"}], "next": "page-2"},
        {"error": "private-response", "next": None},
    ]})
    monkeypatch.setattr(backup, "build_client", lambda *_args, **_kwargs: ClientManager(client))
    output = tmp_path / "backup"
    with pytest.raises(backup.BackupError, match="response results must be a list") as error:
        backup.run_configuration_backup(_context(), _options(output, include="integrations"))
    assert "private-response" not in str(error.value)
    assert len(client.calls) == 2
    assert not (output / "integrations.json").exists()
    assert not (output / "manifest.json").exists()


def test_manifest_write_failure_does_not_publish_partial_manifest(tmp_path, monkeypatch) -> None:
    client = ClientStub({"v1_company_connectors_list": [{"results": [], "next": None}]})
    monkeypatch.setattr(backup, "build_client", lambda *_a, **_k: ClientManager(client))
    original_write = backup_artifacts.write_json

    def failed_manifest_write(handle, payload):
        if payload.get("backup_type") == "configuration":
            handle.write('{"partial":')
            raise OSError("example-filesystem-error")
        original_write(handle, payload)

    monkeypatch.setattr(backup_artifacts, "write_json", failed_manifest_write)
    output = tmp_path / "backup"
    with pytest.raises(backup.BackupError, match="disk space and permissions"):
        backup.run_configuration_backup(_context(), _options(output, include="integrations"))
    assert (output / "integrations.json").exists()
    assert not (output / "manifest.json").exists()
    assert list(output.glob(".backup-*.tmp")) == []


@pytest.mark.parametrize("kind", ["file", "nonempty", "blocked-parent"])
def test_invalid_backup_output_preserves_existing_files_and_never_builds_client(
    tmp_path, monkeypatch, kind
) -> None:
    existing = tmp_path / "existing"
    if kind == "nonempty":
        existing.mkdir()
        sentinel = existing / "manifest.json"
        output = existing
    else:
        sentinel = existing
        output = existing if kind == "file" else existing / "child"
    sentinel.write_text("prior-backup", encoding="utf-8")

    def forbidden_client(*_args, **_kwargs):
        pytest.fail("invalid output path reached client creation")

    monkeypatch.setattr(backup, "build_client", forbidden_client)
    with pytest.raises(backup.BackupError):
        backup.run_configuration_backup(_context(), _options(output))
    assert sentinel.read_text(encoding="utf-8") == "prior-backup"


@pytest.mark.parametrize("max_pages,expected_calls", [(None, 2), (1, 1)])
def test_manifest_records_requested_pagination_scope(
    tmp_path, monkeypatch, max_pages, expected_calls
):
    client = ClientStub({"v1_company_connectors_list": [
        {"results": [{"id": "first"}], "next": "page-2"},
        {"results": [{"id": "second"}], "next": None},
    ]})
    monkeypatch.setattr(backup, "build_client", lambda *_a, **_k: ClientManager(client))
    output = tmp_path / "backup"
    options = replace(_options(output, include="integrations"), page_size=5, max_pages=max_pages)
    manifest = backup.run_configuration_backup(_context(), options)
    assert manifest["pagination"] == {"page_size": 5, "max_pages": max_pages}
    assert manifest["artifacts"][0]["record_count"] == expected_calls
    assert len(client.calls) == expected_calls
    stored = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert stored["pagination"] == manifest["pagination"]


def test_backup_output_permission_error_omits_filesystem_details(tmp_path, monkeypatch) -> None:
    def denied_mkdir(_self, *_args, **_kwargs):
        raise PermissionError("private-filesystem-details")

    monkeypatch.setattr(Path, "mkdir", denied_mkdir)
    with pytest.raises(backup.BackupError, match="check the path and permissions") as error:
        backup.prepare_backup_output_dir(tmp_path / "new-backup")
    assert "private-filesystem-details" not in str(error.value)


def test_endpoint_catalog_example_validates() -> None:
    example_path = Path("docs/CONFIGURATION_BACKUP_ENDPOINT_CATALOG.example.json")
    entries = backup_catalog.validate_endpoint_catalog(
        json.loads(example_path.read_text(encoding="utf-8"))
    )

    assert {entry.domain for entry in entries} == {
        "observable-field-mappings",
        "tenant-sso-settings",
    }


def test_observable_field_mappings_catalog_backup_redacts_declared_sensitive_fields(
    monkeypatch,
    tmp_path,
) -> None:
    client = ClientStub(
        {
            "endpoint_catalog_observable_field_mappings": [
                _fixture_json("observable_field_mappings_page.json")
            ],
        }
    )
    monkeypatch.setattr(backup, "build_client", lambda *_args, **_kwargs: ClientManager(client))
    options = backup.ConfigBackupOptions(
        output_dir=tmp_path / "backup",
        domains=("observable-field-mappings",),
        page_size=50,
        max_pages=1,
        company_id=None,
        endpoint_catalog=Path("docs/CONFIGURATION_BACKUP_ENDPOINT_CATALOG.example.json"),
        tenant_alias="tenant-a",
        command="attackiq backup configs --include observable-field-mappings",
        insecure=False,
        timeout=None,
    )

    manifest = backup.run_configuration_backup(_context(), options)

    assert client.calls == [
        (
            "endpoint_catalog_observable_field_mappings",
            {"page": 1, "page_size": 50, "include_inactive": False},
        )
    ]
    assert manifest["domains_requested"] == ["observable-field-mappings"]
    assert manifest["artifacts"] == [
        {
            "domain": "observable-field-mappings",
            "operation_id": "endpoint-catalog:/v1/observable_field_mappings",
            "source": "endpoint-catalog",
            "classification": "needs-redaction",
            "artifact": "observable-field-mappings.json",
            "record_count": 1,
            "redaction_status": "redacted",
            "redacted_field_count": 3,
            "redacted_paths": [
                "$.records[0].api_token",
                "$.records[0].client_secret",
                "$.records[0].configuration",
            ],
        }
    ]

    artifact_text = (tmp_path / "backup" / "observable-field-mappings.json").read_text(
        encoding="utf-8"
    )
    assert "raw-api-token" not in artifact_text
    assert "raw-client-secret" not in artifact_text
    assert "raw-authorization-value" not in artifact_text
    assert "hostname" in artifact_text
    assert "asset.name" in artifact_text


def test_observable_field_mappings_catalog_backup_rejects_unclassified_sensitive_field(
    monkeypatch,
    tmp_path,
) -> None:
    client = ClientStub(
        {
            "endpoint_catalog_observable_field_mappings": [
                _fixture_json("observable_field_mappings_unclassified_page.json")
            ],
        }
    )
    monkeypatch.setattr(backup, "build_client", lambda *_args, **_kwargs: ClientManager(client))
    options = backup.ConfigBackupOptions(
        output_dir=tmp_path / "backup",
        domains=("observable-field-mappings",),
        page_size=50,
        max_pages=1,
        company_id=None,
        endpoint_catalog=Path("docs/CONFIGURATION_BACKUP_ENDPOINT_CATALOG.example.json"),
        tenant_alias="tenant-a",
        command="attackiq backup configs --include observable-field-mappings",
        insecure=False,
        timeout=None,
    )

    with pytest.raises(backup.BackupError, match=r"\$\.records\[0\]\.password"):
        backup.run_configuration_backup(_context(), options)


def test_catalog_needs_redaction_fails_on_unclassified_sensitive_field(tmp_path) -> None:
    output_dir = backup.prepare_backup_output_dir(tmp_path / "catalog-backup")

    with pytest.raises(backup.BackupError, match="unclassified sensitive fields"):
        backup.write_backup_artifact(
            output_dir=output_dir,
            domain="tenant-sso",
            operation_id="endpoint-catalog:/v1/sso",
            source="endpoint-catalog",
            classification="needs-redaction",
            records=[{"id": "sso-1", "client_secret": "raw-secret"}],
            sensitive_fields=("api_token",),
            fail_on_unclassified=True,
        )
