from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from typing import Any, cast

import httpx
import pytest

import attackiq_cli.client as client_module
from attackiq_cli.client import AttackIQClient, AuthContext
from attackiq_cli.spec import Operation

NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)


def _operation() -> Operation:
    return Operation(
        operation_id="synthetic_results",
        method="get",
        path="/v1/results",
        summary="",
        parameters=[],
        request_body=None,
        tags=[],
        security=[],
    )


@pytest.fixture
def sleeps(monkeypatch):
    delays: list[float] = []
    monkeypatch.setattr(cast(Any, AttackIQClient._send_with_retry).retry, "sleep", delays.append)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW.astimezone(tz)

    monkeypatch.setattr(client_module, "datetime", Clock)
    return delays


@pytest.mark.parametrize(
    "header,delay",
    [
        ("3", 3.0),
        ("0", 0.0),
        (format_datetime(NOW + timedelta(seconds=12), usegmt=True), 12.0),
        (format_datetime(NOW - timedelta(seconds=12), usegmt=True), 0.0),
        (None, 1.0),
        ("invalid-private-header", 1.0),
        ("-1", 1.0),
        ("1.5", 1.0),
    ],
)
def test_429_honors_bounded_seconds_and_http_dates_or_uses_existing_fallback(header, delay, sleeps):
    requests: list[httpx.Request] = []

    def respond(request):
        requests.append(request)
        if len(requests) == 1:
            headers = {"Retry-After": header} if header is not None else {}
            return httpx.Response(429, headers=headers)
        return httpx.Response(200, json={"results": []})

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        client = AttackIQClient(
            "https://api.example.com",
            AuthContext(account_token=None, jwt=None),
            client=transport,
        )
        response = client.send(_operation(), path_params={}, query_params={}, headers={})
    assert response.status_code == 200
    assert len(requests) == 2
    assert sleeps == [delay]


@pytest.mark.parametrize(
    "header",
    [
        "31",
        "99999999999999999999999999999999999999999999",
        format_datetime(NOW + timedelta(seconds=60), usegmt=True),
    ],
)
def test_delays_beyond_budget_fail_instead_of_retrying_early(header, sleeps):
    requests: list[httpx.Request] = []

    def respond(request):
        requests.append(request)
        return httpx.Response(429, headers={"Retry-After": header})

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        client = AttackIQClient(
            "https://api.example.com",
            AuthContext(account_token=None, jwt=None),
            client=transport,
        )
        with pytest.raises(httpx.HTTPStatusError) as error:
            client.send(_operation(), path_params={}, query_params={}, headers={})
    assert error.value.response.status_code == 429
    assert len(requests) == 1
    assert sleeps == []


def test_429_exhaustion_keeps_three_attempts_and_two_bounded_waits(sleeps):
    requests: list[httpx.Request] = []

    def respond(request):
        requests.append(request)
        return httpx.Response(429, headers={"Retry-After": "2"})

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        client = AttackIQClient(
            "https://api.example.com",
            AuthContext(account_token=None, jwt=None),
            client=transport,
        )
        with pytest.raises(httpx.HTTPStatusError):
            client.send(_operation(), path_params={}, query_params={}, headers={})
    assert len(requests) == 3
    assert sleeps == [2.0, 2.0]


@pytest.mark.parametrize(
    "async_export",
    [True, "true", " TRUE ", "1", 1, [True], ["false", "true"], ["1", "0"], ("true",)],
)
@pytest.mark.parametrize("failure", ["timeout", "429", "transport", "503"])
def test_opted_in_export_get_is_never_replayed(async_export, failure, sleeps):
    requests: list[httpx.Request] = []

    def respond(request):
        requests.append(request)
        if failure == "timeout":
            raise httpx.ReadTimeout("synthetic timeout", request=request)
        if failure == "transport":
            raise httpx.ConnectError("synthetic transport failure", request=request)
        return httpx.Response(int(failure), headers={"Retry-After": "2"})

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        client = AttackIQClient(
            "https://api.example.com",
            AuthContext(account_token=None, jwt=None),
            client=transport,
        )
        with pytest.raises(httpx.HTTPError):
            client.send(
                _operation(),
                path_params={},
                query_params={"async_export": async_export},
                headers={},
            )
    assert len(requests) == 1
    assert sleeps == []


@pytest.mark.parametrize("async_export", [False, "false", 0, "0", [False, "0"], ("false",), []])
def test_false_export_selectors_preserve_safe_get_retries(async_export, sleeps):
    requests: list[httpx.Request] = []

    def respond(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(429, headers={"Retry-After": "2"})
        return httpx.Response(200, json={"results": []})

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        client = AttackIQClient(
            "https://api.example.com", AuthContext(account_token=None, jwt=None), client=transport
        )
        response = client.send(
            _operation(), path_params={}, query_params={"async_export": async_export}, headers={}
        )
    assert response.status_code == 200
    assert len(requests) == 2
    assert sleeps == [2.0]


def test_a_delay_that_grows_past_budget_is_not_slept_or_retried(monkeypatch, sleeps):
    delays = iter([1.0, 31.0])
    monkeypatch.setattr(client_module, "_retry_after_seconds", lambda _response: next(delays))
    requests: list[httpx.Request] = []

    def respond(request):
        requests.append(request)
        return httpx.Response(429)

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        client = AttackIQClient(
            "https://api.example.com",
            AuthContext(account_token=None, jwt=None),
            client=transport,
        )
        with pytest.raises(httpx.HTTPStatusError):
            client.send(_operation(), path_params={}, query_params={}, headers={})
    assert len(requests) == 1
    assert sleeps == []
