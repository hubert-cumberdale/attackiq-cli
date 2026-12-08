from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from attackiq_cli import backup_artifacts
from attackiq_cli.backup_catalog import BackupError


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

    redacted, report = backup_artifacts.redact_backup_payload(payload)
    encoded = json.dumps(redacted, sort_keys=True)

    assert report.redacted_count == 4
    assert "raw-password" not in encoded
    assert "raw-token" not in encoded
    assert "raw-signature" not in encoded
    assert "raw-cert" not in encoded
    assert "hostname" in encoded
    assert "keep benign detection content" in encoded


def test_write_backup_artifact_redacts_payload_and_returns_summary(tmp_path) -> None:
    summary = backup_artifacts.write_backup_artifact(
        output_dir=tmp_path,
        domain="Tenant SSO",
        operation_id="endpoint-catalog:/v1/sso",
        source="endpoint-catalog",
        classification="needs-redaction",
        records=[{"id": "sso-1", "client_secret": "raw-secret"}],
        sensitive_fields=("client_secret",),
        fail_on_unclassified=True,
    )

    artifact_text = (tmp_path / "tenant-sso.json").read_text(encoding="utf-8")
    assert "raw-secret" not in artifact_text
    assert backup_artifacts.REDACTED_VALUE in artifact_text
    assert summary["artifact"] == "tenant-sso.json"
    assert summary["redaction_status"] == "redacted"
    assert summary["redacted_paths"] == ["$.records[0].client_secret"]


def test_write_backup_artifact_rejects_unclassified_catalog_secret(tmp_path) -> None:
    with pytest.raises(BackupError, match="unclassified sensitive fields"):
        backup_artifacts.write_backup_artifact(
            output_dir=tmp_path,
            domain="tenant-sso",
            operation_id="endpoint-catalog:/v1/sso",
            source="endpoint-catalog",
            classification="needs-redaction",
            records=[{"id": "sso-1", "client_secret": "raw-secret"}],
            sensitive_fields=("api_token",),
            fail_on_unclassified=True,
        )


def test_valid_trailing_hyphen_domains_keep_distinct_artifacts(tmp_path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text("prior-manifest", encoding="utf-8")
    for domain in ("example", "example-", "manifest-"):
        summary = backup_artifacts.write_backup_artifact(
            output_dir=tmp_path, domain=domain, operation_id="example",
            source="endpoint-catalog", classification="backup-safe", records=[{"id": domain}],
        )
        assert summary["artifact"] == f"{domain}.json"
    for domain in ("example", "example-", "manifest-"):
        payload = json.loads((tmp_path / f"{domain}.json").read_text(encoding="utf-8"))
        assert payload["records"] == [{"id": domain}]
    assert manifest.read_text(encoding="utf-8") == "prior-manifest"


@pytest.mark.parametrize("domain", ["manifest", "MANIFEST", "manifest?"])
def test_artifact_writer_reserves_manifest_even_for_direct_calls(tmp_path, domain) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text("prior-manifest", encoding="utf-8")
    with pytest.raises(BackupError, match="reserved for the manifest"):
        backup_artifacts.write_backup_artifact(
            output_dir=tmp_path, domain=domain, operation_id="example",
            source="endpoint-catalog", classification="backup-safe", records=[],
        )
    assert manifest.read_text(encoding="utf-8") == "prior-manifest"


@pytest.mark.parametrize("existing", [False, True])
def test_partial_json_write_never_publishes_and_cleans_temporary_file(
    tmp_path, monkeypatch, existing
) -> None:
    destination = tmp_path / "artifact.json"
    if existing:
        destination.write_text("prior-artifact", encoding="utf-8")

    def failed_write(handle, _payload):
        handle.write('{"partial":')
        raise OSError("example-private-filesystem-error")

    monkeypatch.setattr(backup_artifacts, "write_json", failed_write)
    with pytest.raises(BackupError, match="disk space and permissions") as error:
        backup_artifacts.write_backup_json(destination, {"id": "example"})
    assert "example-private-filesystem-error" not in str(error.value)
    if existing:
        assert destination.read_text(encoding="utf-8") == "prior-artifact"
    else:
        assert not destination.exists()
    assert list(tmp_path.glob(".backup-*.tmp")) == []


def test_backup_json_replace_failure_cleans_temporary_file(tmp_path, monkeypatch) -> None:
    def failed_replace(_self, _target):
        raise OSError("example-private-filesystem-error")

    monkeypatch.setattr(Path, "replace", failed_replace)
    with pytest.raises(BackupError, match="disk space and permissions"):
        backup_artifacts.write_backup_json(tmp_path / "manifest.json", {})
    assert list(tmp_path.iterdir()) == []


def test_backup_json_published_with_private_permissions(tmp_path) -> None:
    destination = tmp_path / "manifest.json"
    backup_artifacts.write_backup_json(destination, {"artifacts": []})
    assert json.loads(destination.read_text(encoding="utf-8")) == {"artifacts": []}
    if os.name == "posix":
        assert destination.stat().st_mode & 0o777 == 0o600
    assert list(tmp_path.glob(".backup-*.tmp")) == []
