"""Security boundaries and bounded synthetic behavior, exercised without tenant access."""

import json
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from campaign_runtime import MARKER, ConfigurationError, endpoint, exercise, validate  # noqa: E402
from content import (  # noqa: E402
    ASSESSMENTS,
    CATALOG,
    EXCLUDED_SAMPLE_IDS,
    PROFILES,
    SOURCES,
    defaults,
)


@pytest.fixture
def model(tmp_path):
    root = tmp_path / "disposable"
    root.mkdir()
    (root / ".aiq-lab-root").write_text(MARKER)
    return {
        **defaults(),
        "approved": True,
        "disposable_target": True,
        "synthetic_data_confirmed": True,
        "test_identity": "aiq-canary-test",
        "lab_root": str(root),
    }


@pytest.mark.parametrize("gate", ["approved", "disposable_target", "synthetic_data_confirmed"])
@pytest.mark.parametrize("value", [False, "true", 1, None])
def test_gates_are_strict(model, gate, value):
    with pytest.raises(ConfigurationError):
        validate({**model, gate: value})


def test_high_fidelity_is_unavailable(model):
    with pytest.raises(ConfigurationError):
        validate({**model, "mode": "high-fidelity", "approved": True})


def test_missing_marker_and_symlink_fail_closed(model, tmp_path):
    marker = Path(model["lab_root"]) / ".aiq-lab-root"
    marker.unlink()
    with pytest.raises(ConfigurationError):
        validate(model)
    external = tmp_path / "external-marker"
    external.write_text(MARKER)
    marker.symlink_to(external)
    with pytest.raises(ConfigurationError):
        validate(model)


def test_real_identity_and_inline_credential_rejected(model):
    with pytest.raises(ConfigurationError):
        validate({**model, "test_identity": "employee@example.org"})
    with pytest.raises(ConfigurationError):
        validate({**model, "synthetic_credential_reference": "a-real-password"})


def test_cleanup_even_if_reporter_fails(model):
    def fail(_event):
        raise RuntimeError("reporter failure")

    with pytest.raises(RuntimeError):
        exercise(PROFILES[0], model, emit=fail)
    assert list(Path(model["lab_root"]).iterdir()) == [Path(model["lab_root"]) / ".aiq-lab-root"]


@pytest.mark.parametrize(
    "profile",
    [p for p in PROFILES if p["action"] not in ("probe", "callback", "compress")],
    ids=lambda p: p["key"],
)
def test_synthetic_exercises_clean_up_and_never_claim_native_validation(model, profile):
    unrelated = Path(model["lab_root"]) / "existing.txt"
    unrelated.write_text("untouched")
    result = exercise(profile, model)
    assert result["cleanup_verified"] is True
    assert result["native_control_validation"] is False
    assert unrelated.read_text() == "untouched"
    assert not list(Path(model["lab_root"]).glob("aiq-campaign-*"))
    assert all(x["synthetic"] for x in result["observations"])


def test_allowlist_rejects_public_addresses_before_dns(model, monkeypatch):
    def unexpected(*_args, **_kwargs):
        raise AssertionError("DNS should not run for a public allowlist")

    monkeypatch.setattr(socket, "getaddrinfo", unexpected)
    with pytest.raises(ConfigurationError):
        endpoint(
            {
                **model,
                "target_url": "https://example.org",
                "allowed_endpoints": ["https://example.org"],
                "allowed_ip_addresses": ["8.8.8.8"],
            },
            "target_url",
        )


def test_mixed_public_private_dns_rejected(model, monkeypatch):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("10.0.0.1", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("8.8.8.8", 443)),
        ],
    )
    with pytest.raises(ConfigurationError):
        endpoint(
            {
                **model,
                "target_url": "https://lab.invalid",
                "allowed_endpoints": ["https://lab.invalid"],
                "allowed_ip_addresses": ["10.0.0.1"],
            },
            "target_url",
        )


@pytest.mark.parametrize(
    "origin",
    [
        "https://user:password@127.0.0.1",
        "https://127.0.0.1?token=x",
        "https://127.0.0.1/path",
        "https://127.0.0.1#x",
        "file:///etc/passwd",
    ],
)
def test_endpoint_rejects_secret_and_nonorigin_input(model, origin):
    with pytest.raises(ConfigurationError):
        endpoint(
            {
                **model,
                "target_url": origin,
                "allowed_endpoints": [origin],
                "allowed_ip_addresses": ["127.0.0.1"],
            },
            "target_url",
        )


def test_tls_required_on_private_destinations(model, monkeypatch):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("10.0.0.1", 80)),
        ],
    )
    with pytest.raises(ConfigurationError):
        endpoint(
            {
                **model,
                "target_url": "http://lab.invalid",
                "allowed_endpoints": ["http://lab.invalid"],
                "allowed_ip_addresses": ["10.0.0.1"],
            },
            "target_url",
        )


def test_probes_preserve_encoded_path_and_never_follow_redirect(model):
    observed = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            observed.append(self.path)
            self.send_response(302 if self.path.endswith("redirect") else 403)
            self.send_header("Location", "https://example.org/")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_port}"
    configured = {
        **model,
        "target_url": origin,
        "allowed_endpoints": [origin],
        "allowed_ip_addresses": ["127.0.0.1"],
    }
    profile = next(p for p in PROFILES if p["key"] == "sh_ps_paths")
    try:
        result = exercise(profile, configured)
        assert observed == ["/PSEMHUB/hub", "/%50SEMHUB/hub"]
        assert all(x["status"] == 403 for x in result["observations"])
        with pytest.raises(ConfigurationError, match="Redirects"):
            exercise({**profile, "paths": ["/redirect"]}, configured)
        assert observed[-1] == "/redirect"
        assert len(observed) == 3
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    assert not list(Path(model["lab_root"]).glob("aiq-campaign-*"))


def test_exact_three_assessments_and_nine_tests_with_grounded_safe_content():
    assert len(ASSESSMENTS) == 3
    assert sum(len(a["tests"]) for a in ASSESSMENTS) == 9
    assert len({p["name"] for p in PROFILES}) == len(PROFILES)
    for p in PROFILES:
        assert p["source"] in SOURCES
        assert p["techniques"] and p["telemetry"] and p["rollback"]
        assert p["classification"] == "benign-default"
    for a in ASSESSMENTS:
        for index in range(3):
            assert any(p["actor"] == a["key"] and p["test_index"] == index for p in PROFILES)
    assert all(c["classification"] == "lab-gated" for c in CATALOG)
    assert not any(identifier in json.dumps(PROFILES) for identifier in EXCLUDED_SAMPLE_IDS)
