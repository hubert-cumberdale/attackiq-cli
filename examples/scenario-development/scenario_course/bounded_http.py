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
