from __future__ import annotations

import hashlib
import json
import os
from copy import deepcopy
from pathlib import Path

import pytest

import attackiq_cli.spec as spec_module
from attackiq_cli.spec import SpecIndex

SOURCE = "openapi: 3.0.3\npaths:\n  /items:\n    get:\n      operationId: list_old\n"


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    spec_module._SPEC_INDEX_MEMORY_CACHE.clear()
    monkeypatch.setenv(spec_module.ENV_SPEC_CACHE_DIR, str(tmp_path / "cache"))
    monkeypatch.delenv(spec_module.ENV_SPEC_CACHE_DISABLED, raising=False)
    yield
    spec_module._SPEC_INDEX_MEMORY_CACHE.clear()


def _replace_preserving_stat(path: Path, content: str) -> None:
    before = path.stat()
    assert len(content.encode()) == before.st_size
    path.write_text(content, encoding="utf-8")
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert path.stat().st_mtime_ns == before.st_mtime_ns


@pytest.mark.parametrize("layer", ["memory", "disk"])
@pytest.mark.parametrize("change", ["id", "path"])
def test_content_change_invalidates_cache_despite_equal_size_and_timestamp(tmp_path, layer, change):
    path = tmp_path / "synthetic.yaml"
    path.write_text(SOURCE, encoding="utf-8")
    first = SpecIndex.from_file(path)
    replacement = (
        SOURCE.replace("list_old", "list_new")
        if change == "id"
        else SOURCE.replace("/items", "/other")
    )
    _replace_preserving_stat(path, replacement)
    if layer == "disk":
        spec_module._SPEC_INDEX_MEMORY_CACHE.clear()
    second = SpecIndex.from_file(path)
    assert first is not second
    assert second.load_source == "file"
    operation = second.get_operation("list_new" if change == "id" else "list_old")
    assert operation.path == ("/other" if change == "path" else "/items")
    keys = list(spec_module._SPEC_INDEX_MEMORY_CACHE)
    assert len(keys) == 1
    assert keys[0][1] == hashlib.sha256(replacement.encode()).hexdigest()


def test_timestamp_only_change_reuses_identical_parsed_content(tmp_path, monkeypatch):
    path = tmp_path / "synthetic.yaml"
    path.write_text(SOURCE, encoding="utf-8")
    first = SpecIndex.from_file(path)
    before = path.stat()
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000))
    monkeypatch.setattr(spec_module, "_parse_spec", lambda _s: pytest.fail("must not reparse"))
    assert SpecIndex.from_file(path) is first
    assert first.load_source == "memory"


def test_version_change_invalidates_both_memory_and_disk_cache(tmp_path, monkeypatch):
    path = tmp_path / "synthetic.yaml"
    path.write_text(SOURCE, encoding="utf-8")
    first = SpecIndex.from_file(path)
    version = spec_module.SPEC_CACHE_VERSION + 1
    monkeypatch.setattr(spec_module, "SPEC_CACHE_VERSION", version)
    second = SpecIndex.from_file(path)
    assert second is not first
    assert second.load_source == "file"
    payload = json.loads(spec_module._cache_file_path(path).read_text())
    assert payload["version"] == version
    spec_module._SPEC_INDEX_MEMORY_CACHE.clear()
    assert SpecIndex.from_file(path).load_source == "disk-cache"


@pytest.mark.parametrize(
    "corruption",
    [
        "source-hash",
        "source-path",
        "payload",
        "payload-checksum",
        "boolean-version",
        "future-version",
        "legacy-version",
        "bad-json",
        "bad-utf8",
        "wrong-shape",
    ],
)
def test_stale_legacy_or_corrupt_disk_payload_falls_back_to_source(tmp_path, corruption):
    path = tmp_path / "synthetic.yaml"
    path.write_text(SOURCE, encoding="utf-8")
    SpecIndex.from_file(path)
    cache = spec_module._cache_file_path(path)
    payload = deepcopy(json.loads(cache.read_text()))
    if corruption == "source-hash":
        payload["source"]["sha256"] = "0" * 64
    elif corruption == "source-path":
        payload["source"]["path"] = str(tmp_path / "different.yaml")
    elif corruption == "payload":
        payload["spec"]["paths"]["/items"]["get"]["operationId"] = "stale_id"
    elif corruption == "payload-checksum":
        payload["spec_sha256"] = "0" * 64
    elif corruption == "boolean-version":
        payload["version"] = True
    elif corruption == "future-version":
        payload["version"] += 1
    elif corruption == "legacy-version":
        source_stat = path.stat()
        payload = {
            "source": {
                "path": str(path.resolve()),
                "mtime_ns": source_stat.st_mtime_ns,
                "size": source_stat.st_size,
            },
            "spec": {"paths": {"/stale": {"get": {"operationId": "legacy_stale"}}}},
        }
    elif corruption == "wrong-shape":
        payload["spec"] = []
    if corruption == "bad-json":
        cache.write_text("{", encoding="utf-8")
    elif corruption == "bad-utf8":
        cache.write_bytes(b"\xff")
    else:
        cache.write_text(json.dumps(payload), encoding="utf-8")
    spec_module._SPEC_INDEX_MEMORY_CACHE.clear()
    index = SpecIndex.from_file(path)
    assert index.load_source == "file"
    assert set(index.operations) == {"list_old"}
    refreshed = json.loads(cache.read_text())
    assert refreshed["version"] == spec_module.SPEC_CACHE_VERSION
    assert refreshed["source"]["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize("layer", ["memory", "disk"])
def test_unreadable_source_never_uses_a_previous_cached_index(tmp_path, monkeypatch, layer):
    path = tmp_path / "synthetic.yaml"
    path.write_text(SOURCE, encoding="utf-8")
    SpecIndex.from_file(path)
    if layer == "disk":
        spec_module._SPEC_INDEX_MEMORY_CACHE.clear()
    original = Path.read_bytes

    def denied_read(value):
        if value == path:
            raise PermissionError("synthetic source unavailable")
        return original(value)

    monkeypatch.setattr(Path, "read_bytes", denied_read)
    with pytest.raises(PermissionError, match="synthetic source unavailable"):
        SpecIndex.from_file(path)


def test_deleted_or_invalid_source_never_returns_old_operations(tmp_path):
    path = tmp_path / "synthetic.yaml"
    path.write_text(SOURCE, encoding="utf-8")
    first = SpecIndex.from_file(path)
    path.unlink()
    with pytest.raises(FileNotFoundError):
        SpecIndex.from_file(path)
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="mapping at the document root"):
        SpecIndex.from_file(path)
    path.write_text(SOURCE, encoding="utf-8")
    assert SpecIndex.from_file(path) is first


def test_parser_uses_the_bytes_that_were_fingerprinted_even_during_a_replacement(
    tmp_path, monkeypatch
):
    path = tmp_path / "synthetic.yaml"
    path.write_text(SOURCE, encoding="utf-8")
    replacement = SOURCE.replace("list_old", "list_new")
    original = spec_module._parse_spec
    inputs: list[str] = []

    def parse_snapshot(content):
        inputs.append(content)
        if len(inputs) == 1:
            _replace_preserving_stat(path, replacement)
        return original(content)

    monkeypatch.setattr(spec_module, "_parse_spec", parse_snapshot)
    first = SpecIndex.from_file(path)
    assert set(first.operations) == {"list_old"}
    assert set(SpecIndex.from_file(path).operations) == {"list_new"}
    assert inputs == [SOURCE, replacement]


def test_duplicate_ids_are_rejected_before_persistent_cache_is_written(tmp_path):
    path = tmp_path / "synthetic.yaml"
    path.write_text(SOURCE + "  /other:\n    get:\n      operationId: list_old\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate operation ID"):
        SpecIndex.from_file(path)
    assert not spec_module._cache_file_path(path).exists()
    assert not spec_module._SPEC_INDEX_MEMORY_CACHE


@pytest.mark.parametrize(
    "example,expected",
    [
        ("!!binary YWJj", b"abc"),
        ("{1: synthetic}", {1: "synthetic"}),
    ],
)
def test_non_json_yaml_examples_remain_loadable_without_a_persistent_cache(
    tmp_path, example, expected
):
    path = tmp_path / "synthetic.yaml"
    path.write_text(SOURCE + f"components:\n  schemas:\n    Example:\n      example: {example}\n")
    index = SpecIndex.from_file(path)
    assert set(index.operations) == {"list_old"}
    assert index._spec["components"]["schemas"]["Example"]["example"] == expected
    assert not spec_module._cache_file_path(path).exists()
    assert SpecIndex.from_file(path) is index


def test_cache_write_failure_does_not_prevent_a_valid_source_load(tmp_path, monkeypatch):
    path = tmp_path / "synthetic.yaml"
    path.write_text(SOURCE, encoding="utf-8")
    cache = spec_module._cache_file_path(path)
    original = Path.write_text

    def denied_write(value, *args, **kwargs):
        if value == cache:
            raise OSError("synthetic cache unavailable")
        return original(value, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", denied_write)
    index = SpecIndex.from_file(path)
    assert set(index.operations) == {"list_old"}
    assert not cache.exists()
    assert SpecIndex.from_file(path) is index


def test_unreadable_cache_metadata_and_contents_fall_back_to_the_source(tmp_path, monkeypatch):
    path = tmp_path / "synthetic.yaml"
    path.write_text(SOURCE, encoding="utf-8")
    SpecIndex.from_file(path)
    cache = spec_module._cache_file_path(path)
    spec_module._SPEC_INDEX_MEMORY_CACHE.clear()
    original_exists = Path.exists
    original_read = Path.read_text

    def denied_exists(value):
        if value == cache:
            raise PermissionError("private-cache-diagnostic")
        return original_exists(value)

    def denied_read(value, *args, **kwargs):
        if value == cache:
            raise PermissionError("private-cache-diagnostic")
        return original_read(value, *args, **kwargs)

    monkeypatch.setattr(Path, "exists", denied_exists)
    monkeypatch.setattr(Path, "read_text", denied_read)
    index = SpecIndex.from_file(path)
    assert index.load_source == "file"
    assert set(index.operations) == {"list_old"}
    assert SpecIndex.from_file(path) is index
