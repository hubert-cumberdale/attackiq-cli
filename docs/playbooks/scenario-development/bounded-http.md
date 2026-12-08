# Example 2: bounded HTTP check

Check one synthetic HTTP endpoint on the same host. Success requires status 200, media type
`text/plain`, and the exact body `aiq-course-ok` followed by a newline. This establishes a
response match from that local fixture. It does not establish remote reachability, exploitation,
TLS support in a real environment, or detection coverage.

## Configuration and boundaries

Generation metadata:

```json
{
  "scenario_name": "Course Bounded HTTP",
  "scenario_description": "Check one explicit loopback fixture with bounded synthetic evidence.",
  "phase_description": "Check one explicit loopback fixture with bounded synthetic evidence."
}
```

Execution model:

```json
{
  "example": "http",
  "url": "http://127.0.0.1:8765/health",
  "timeout_seconds": 2
}
```

Only a canonical `http(s)://127.0.0.1:<port>/health` URL is accepted. There is no DNS lookup,
credentialed URL, proxy-environment use, redirect following, query string, or arbitrary target.
HTTPS uses `ssl.create_default_context()` with certificate and hostname checks enabled; a local
HTTPS fixture needs a certificate trusted by the runtime and valid for the loopback IP. This
course's fixture uses HTTP on loopback. It sends synthetic data without secrets.

The timeout must be finite and between 0.1 and 5 seconds. Each connection/socket operation has
that timeout. Body reads also check a monotonic deadline between chunks. This is not a hard
wall-clock limit for the whole request: connect, headers, and a final blocking read can add time.
At most 65 body bytes are consumed: 64 allowed bytes plus one byte to detect overflow. Bodies
are never logged or returned; there are no retries. HTTP library header limits are separate
from this body bound.

## Complete source

`examples/scenario-development/scenario_course/bounded_http.py`:

```python
"""One request to an explicit IPv4 loopback fixture; never follows redirects."""

from __future__ import annotations

import math
import ssl
import time
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from urllib.parse import urlsplit

EXPECTED = b"aiq-course-ok\n"
MAX_BYTES = 64


def validate_http(url: str, timeout_seconds: float) -> None:
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, int | float)
        or not math.isfinite(timeout_seconds)
        or not 0.1 <= timeout_seconds <= 5
    ):
        raise ValueError("timeout_seconds must be a finite number from 0.1 through 5")
    try:
        parts = urlsplit(url) if isinstance(url, str) else None
        valid = (
            parts is not None
            and parts.scheme in {"http", "https"}
            and parts.hostname == "127.0.0.1"
            and parts.port is not None
            and 1 <= parts.port <= 65535
            and parts.netloc == f"127.0.0.1:{parts.port}"
            and parts.path == "/health"
            and not parts.query
            and not parts.fragment
            and "?" not in url
            and "#" not in url
            and url == f"{parts.scheme}://127.0.0.1:{parts.port}/health"
        )
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("url must be http(s)://127.0.0.1:<port>/health")


@dataclass(frozen=True)
class HttpResult:
    outcome: str
    status: int | None = None
    bytes_read: int = 0


def check_http(url: str, timeout_seconds: float = 2.0) -> HttpResult:
    validate_http(url, timeout_seconds)
    parts = urlsplit(url)
    if parts.scheme == "https":
        connection = HTTPSConnection(
            "127.0.0.1", parts.port, timeout=timeout_seconds, context=ssl.create_default_context()
        )
    else:
        connection = HTTPConnection("127.0.0.1", parts.port, timeout=timeout_seconds)
    try:
        connection.request("GET", "/health", headers={"Accept": "text/plain"})
        with connection.getresponse() as response:
            if response.status != 200:
                return HttpResult("unexpected_response", response.status)
            media_type = response.getheader("Content-Type", "").split(";", 1)[0].lower()
            if media_type != "text/plain":
                return HttpResult("unexpected_response", response.status)
            body = bytearray()
            deadline = time.monotonic() + timeout_seconds
            while len(body) <= MAX_BYTES:
                if time.monotonic() >= deadline:
                    return HttpResult("timeout", response.status, len(body))
                chunk = response.read1(MAX_BYTES + 1 - len(body))
                if not chunk:
                    break
                body.extend(chunk)
            if len(body) > MAX_BYTES:
                return HttpResult("response_too_large", response.status, len(body))
            outcome = "ok" if body == EXPECTED else "unexpected_response"
            return HttpResult(outcome, response.status, len(body))
    except TimeoutError:
        return HttpResult("timeout")
    except ssl.SSLError:
        return HttpResult("tls_failure")
    except (OSError, HTTPException):
        return HttpResult("connection_failure")
    finally:
        connection.close()
```

This teaching example uses standard-library `http.client` instead of the repository's usual
`httpx` preference so the Wizard examples need no additional runtime dependencies. It sets
explicit timeouts, owns connection closure, retains TLS verification, and implements its own
small destination allowlist and bounded reads. See the [documented exceptions](advanced.md#documented-exceptions).

<details markdown="1">
<summary>Python explanation: parsing, exceptions, and finally</summary>

`urlsplit` separates a URL into fields; the code still validates each field and the canonical
whole string. A dataclass returns an outcome and bounded metadata instead of the raw response.
`try` encloses operations that can fail. Specific `except` clauses classify timeouts and TLS
errors before the broader transport error handler. `finally` closes the connection on every
exit, including early returns. The response context manager closes the response stream.
`bytearray` collects bounded byte chunks; a monotonic clock measures elapsed time without
being affected by wall-clock adjustments.

</details>

## Start the local fixture

In terminal A, from the repository root:

```bash
export PYTHONPATH="$PWD/examples/scenario-development"
.venv/bin/python -m scenario_course.fixture
```

The complete reusable fixture is:

<details markdown="1">
<summary>Fixture source</summary>

```python
"""Run only on your own authoring host; stop with Ctrl-C."""

from contextlib import suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from scenario_course.bounded_http import EXPECTED


class FixtureHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/health":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(EXPECTED)))
        self.end_headers()
        self.wfile.write(EXPECTED)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8765), FixtureHandler) as server:
        print("Synthetic fixture: http://127.0.0.1:8765/health (Ctrl-C to stop)")
        with suppress(KeyboardInterrupt):
            server.serve_forever()
```

</details>

In terminal B:

```bash
export PYTHONPATH="$PWD/examples/scenario-development"
.venv/bin/python -c 'from scenario_course.bounded_http import check_http; print(check_http("http://127.0.0.1:8765/health"))'
.venv/bin/python -m pytest -q examples/scenario-development/tests/test_http.py
```

Expected: `HttpResult(outcome='ok', status=200, bytes_read=14)`. Stop terminal A with Ctrl-C.
Recheck after stopping: expect `connection_failure` if no other listener occupies that port.
The tests use an ephemeral loopback port, exercise real HTTP response handling, and inject
transport exceptions without depending on an unreliable remote timeout.

<details markdown="1">
<summary>Complete focused tests</summary>

```python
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
```

</details>

## Decide what a failure means

| Outcome | Next step |
| --- | --- |
| Invalid parameter (`ValueError`) | Fix the URL or timeout; no request was sent |
| `timeout` | Check fixture responsiveness and the requested timeout |
| `connection_failure` | Start the fixture on the same host and verify its port |
| `tls_failure` | Inspect certificate trust and IP identity; keep verification enabled |
| `unexpected_response` | Check status, content type, and fixture version |
| `response_too_large` | Fix the fixture; do not remove the response bound |

## Exercise

Change the fixture to return status 302 with a redirect, then a 1000-byte body with status 200.
Predict the outcome and maximum body count. Explain why an unreachable remote host is not a
valid fixture for this exercise.

<details markdown="1">
<summary>Solution</summary>

302 returns `unexpected_response` without following the redirect or reading its body. The
1000-byte body returns `response_too_large` with 65 bytes read. A remote host is outside the
allowlist and introduces uncontrolled network behavior. The response-failure tests already
cover these cases; extend the local fixture tests when adding a new response rule.

</details>

**Next:** [Configurable multi-phase scenario](multi-phase.md). [Return to course](index.md).
