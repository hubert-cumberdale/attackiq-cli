import ssl
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest
from scenario_course import bounded_http
from scenario_course.bounded_http import EXPECTED, MAX_BYTES, check_http


@contextmanager
def fixture_server(body=EXPECTED, status=200, content_type="text/plain"):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            if status == 302:
                self.send_header("Location", "https://example.invalid/never-follow")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/health"
        finally:
            server.shutdown()
            thread.join(timeout=2)


def test_local_fixture_success():
    with fixture_server() as url:
        result = check_http(url)
    assert result.outcome == "ok"
    assert result.status == 200
    assert result.bytes_read == len(EXPECTED)


@pytest.mark.parametrize(
    "body,status,media,outcome",
    [
        (b"wrong", 200, "text/plain", "unexpected_response"),
        (EXPECTED, 200, "application/json", "unexpected_response"),
        (EXPECTED, 503, "text/plain", "unexpected_response"),
        (EXPECTED, 302, "text/plain", "unexpected_response"),
        (b"x" * 1000, 200, "text/plain", "response_too_large"),
    ],
)
def test_response_failures(body, status, media, outcome):
    with fixture_server(body, status, media) as url:
        result = check_http(url)
    assert result.outcome == outcome
    assert result.bytes_read <= MAX_BYTES + 1


@pytest.mark.parametrize(
    "url",
    [
        "http://example.invalid:8765/health",
        "http://localhost:8765/health",
        "http://127.0.0.1/health",
        "http://127.0.0.1:8765/other",
        "http://user:secret@127.0.0.1:8765/health",
        "ftp://127.0.0.1:8765/health",
        "http://127.0.0.1:8765/health?secret=x",
        "http://127.0.0.1:8765/health#x",
        "http://127.0.0.1:99999/health",
        None,
    ],
)
def test_url_rejected_before_connection(url, monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("invalid URL reached networking")

    monkeypatch.setattr(bounded_http, "HTTPConnection", forbidden)
    with pytest.raises(ValueError):
        check_http(url)


@pytest.mark.parametrize("timeout", [0, -1, 6, True, "2", None, float("nan"), float("inf")])
def test_invalid_timeout(timeout):
    with pytest.raises(ValueError):
        check_http("http://127.0.0.1:8765/health", timeout)


@pytest.mark.parametrize(
    "error,outcome",
    [
        (TimeoutError(), "timeout"),
        (ConnectionRefusedError(), "connection_failure"),
        (ssl.SSLCertVerificationError(), "tls_failure"),
    ],
)
def test_transport_failure_closes_connection(error, outcome, monkeypatch):
    class Connection:
        closed = False

        def request(self, *_args, **_kwargs):
            raise error

        def close(self):
            self.closed = True

    connection = Connection()
    monkeypatch.setattr(bounded_http, "HTTPConnection", lambda *_a, **_kw: connection)
    assert check_http("http://127.0.0.1:8765/health").outcome == outcome
    assert connection.closed


def test_https_keeps_certificate_and_hostname_checks(monkeypatch):
    def connect(_host, _port, *, timeout, context):
        assert timeout == 2
        assert context.verify_mode == ssl.CERT_REQUIRED
        assert context.check_hostname
        raise AssertionError("verified context inspected before connecting")

    monkeypatch.setattr(bounded_http, "HTTPSConnection", connect)
    with pytest.raises(AssertionError, match="verified context"):
        check_http("https://127.0.0.1:8765/health")
