"""Bounded benign campaign exercises. No exploits, credentials, or native audit forgery.

Synthetic audit rehearsals are explicitly labeled and cannot validate native product
controls. Network operations pin an allowlisted RFC1918/loopback address, reject
redirects, bypass proxies, verify TLS, and send only fixed synthetic content.
"""

from __future__ import annotations

import http.client
import ipaddress
import re
import socket
import ssl
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit


class ConfigurationError(ValueError):
    pass


PRIVATE_NETWORKS = tuple(
    ipaddress.ip_network(value) for value in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
MARKER = "AttackIQ disposable campaign lab; synthetic data only\n"
SYNTHETIC = b"AIQ-SYNTHETIC-RECORDS\nrecord_id,value\ncanary-001,example\n"


def _boolean(model, name):
    if model.get(name) is not True:
        raise ConfigurationError(f"{name} must be explicitly true")


def validate(model):
    if not isinstance(model, dict):
        raise ConfigurationError("model must be an object")
    if model.get("mode") != "safe":
        raise ConfigurationError("Only safe mode is implemented; high fidelity is unavailable")
    for name in ("approved", "disposable_target", "synthetic_data_confirmed"):
        _boolean(model, name)
    identity = model.get("test_identity", "")
    if not re.fullmatch(r"aiq-canary-[A-Za-z0-9_-]{1,40}", identity):
        raise ConfigurationError("A dedicated aiq-canary identity is required")
    # References are identifiers only. This runtime never retrieves credentials.
    reference = model.get("synthetic_credential_reference", "")
    if reference and not re.fullmatch(r"(?:secret-ref|fixture):[A-Za-z0-9_./-]{1,160}", reference):
        raise ConfigurationError("Credential reference must be an identifier, not a credential")
    delay = model.get("cleanup_delay_seconds", 0)
    if type(delay) is not int or not 0 <= delay <= 5:
        raise ConfigurationError("cleanup delay must be an integer between 0 and 5")
    root = Path(model.get("lab_root", ""))
    if not root.is_absolute() or root == Path(root.anchor):
        raise ConfigurationError("An absolute dedicated lab root is required")
    if any(part.is_symlink() for part in (root, *root.parents)):
        raise ConfigurationError("Lab root and ancestors must not be symlinks")
    marker = root / ".aiq-lab-root"
    if not root.is_dir() or marker.is_symlink() or not marker.is_file():
        raise ConfigurationError("Lab root must contain the synthetic-only marker")
    if marker.stat().st_size > 128 or marker.read_text(encoding="utf-8") != MARKER:
        raise ConfigurationError("Invalid lab marker")
    return root


def endpoint(model, key):
    raw = model.get(key, "")
    if not isinstance(raw, str) or len(raw) > 2048:
        raise ConfigurationError("Invalid endpoint")
    try:
        url = urlsplit(raw)
        port = url.port or (443 if url.scheme == "https" else 80)
    except ValueError:
        raise ConfigurationError("Invalid endpoint") from None
    if (
        url.scheme not in ("http", "https")
        or not url.hostname
        or url.username
        or url.password
        or url.path not in ("", "/")
        or url.query
        or url.fragment
        or any(ch.isspace() or ord(ch) < 32 for ch in raw)
    ):
        raise ConfigurationError("Endpoint must be an HTTP(S) origin without credentials")
    allowed = model.get("allowed_ip_addresses")
    if not isinstance(allowed, list) or not 1 <= len(allowed) <= 8:
        raise ConfigurationError("One to eight exact allowed IP addresses are required")
    try:
        allowset = {ipaddress.ip_address(value) for value in allowed}
    except (ValueError, TypeError):
        raise ConfigurationError("Invalid IP allowlist") from None
    for address in allowset:
        if not (address.is_loopback or any(address in net for net in PRIVATE_NETWORKS)):
            raise ConfigurationError("Public and non-RFC1918 destinations are prohibited")
    endpoints = model.get("allowed_endpoints", [])
    if not isinstance(endpoints, list) or raw not in endpoints:
        raise ConfigurationError("Endpoint is not exactly allowlisted")
    try:
        resolved = {
            ipaddress.ip_address(info[4][0])
            for info in socket.getaddrinfo(url.hostname, port, type=socket.SOCK_STREAM)
        }
    except OSError:
        raise ConfigurationError("Endpoint resolution failed") from None
    if not resolved or not resolved.issubset(allowset):
        raise ConfigurationError("Every resolved address must be explicitly allowlisted")
    address = sorted(resolved, key=str)[0]
    if url.scheme != "https" and not address.is_loopback:
        raise ConfigurationError("TLS is mandatory for non-loopback destinations")
    return url, port, str(address)


def request(model, key, path, *, method="GET", body=None, websocket=False):
    url, port, pinned = endpoint(model, key)
    connection = http.client.HTTPConnection(url.hostname, port, timeout=5)
    sock = None
    try:
        sock = socket.create_connection((pinned, port), timeout=5)
        if url.scheme == "https":
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=url.hostname)
        connection.sock = sock
        headers = {"User-Agent": "AttackIQ-Synthetic-Lab/1.0", "X-AIQ-Synthetic": "true"}
        if websocket:
            headers.update(
                {
                    "Connection": "Upgrade",
                    "Upgrade": "websocket",
                    "Sec-WebSocket-Version": "13",
                    "Sec-WebSocket-Key": "YWlxLXN5bnRoZXRpYy1sYQ==",
                }
            )
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        # Do not process upgrade frames, response content, redirects, or cookies.
        status = response.status
        if 300 <= status <= 399:
            raise ConfigurationError("Redirects are prohibited")
        return {"path": path, "status": status, "synthetic": True}
    except (OSError, http.client.HTTPException):
        raise ConfigurationError("Bounded network operation failed; details redacted") from None
    finally:
        connection.close()
        if sock is not None:
            sock.close()


def exercise(profile, model, emit=lambda _event: None):
    root = validate(model)
    action = profile["action"]
    outcomes = []
    with tempfile.TemporaryDirectory(prefix="aiq-campaign-", dir=root) as temp:
        work = Path(temp)
        if action == "audit_rehearsal":
            for event_type in profile["events"]:
                event = {
                    "event_type": event_type,
                    "synthetic": True,
                    "provenance": "AttackIQ audit rehearsal; not native product telemetry",
                    "canary": model["test_identity"],
                }
                # Only fixed event names and validated synthetic identifiers reach the log.
                emit(event)
                outcomes.append(event)
        elif action == "probe":
            for path in profile["paths"]:
                outcomes.append(request(model, "target_url", path))
        elif action == "callback":
            outcomes.append(
                request(
                    model,
                    "sinkhole_url",
                    profile["path"],
                    websocket=profile.get("websocket", False),
                    method="GET" if profile.get("websocket") else "POST",
                    body=None if profile.get("websocket") else SYNTHETIC,
                )
            )
        elif action in ("collect", "discover", "marker", "notification", "xdo", "impact"):
            for filename in profile["files"]:
                if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", filename):
                    raise ConfigurationError("Invalid immutable filename")
                item = work / filename
                item.write_bytes(SYNTHETIC)
                if action in ("collect", "discover"):
                    if item.read_bytes() != SYNTHETIC:
                        raise ConfigurationError("Synthetic content changed")
                elif action == "notification":
                    item.unlink()
                    item.write_bytes(SYNTHETIC)
                elif action == "impact":
                    # Rename only. No encryption and no access to an existing corpus.
                    renamed = item.with_suffix(item.suffix + ".aiq-impact-marker")
                    item.rename(renamed)
                    renamed.rename(item)
                outcomes.append(
                    {"file": filename, "synthetic": True, "native_control_validation": False}
                )
        elif action == "compress":
            import zstandard

            source = work / "synthetic.csv"
            archive = work / "synthetic.csv.zst"
            source.write_bytes(SYNTHETIC)
            compressed = zstandard.ZstdCompressor(level=1).compress(source.read_bytes())
            archive.write_bytes(compressed)
            restored = zstandard.ZstdDecompressor().decompress(
                archive.read_bytes(), max_output_size=4096
            )
            if restored != SYNTHETIC:
                raise ConfigurationError("Synthetic archive failed roundtrip validation")
            outcomes.append({"compression": "zstd", "bytes": len(compressed), "synthetic": True})
        else:
            raise ConfigurationError("Unsupported immutable action")
        time.sleep(model["cleanup_delay_seconds"])
    return {
        "behavior": profile["key"],
        "observations": outcomes,
        "cleanup_verified": not work.exists(),
        "native_control_validation": False,
        "classification": profile["classification"],
    }
