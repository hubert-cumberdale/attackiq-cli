from __future__ import annotations

from contextlib import contextmanager
from typing import Any

import httpx
import pytest

import attackiq_cli.pagination as pagination
from attackiq_cli.client import AttackIQClient, AuthContext, paginate_results
from attackiq_cli.spec import Operation


def _operation(path: str = "/v1/results", method: str = "get") -> Operation:
    return Operation(
        operation_id="synthetic_list",
        method=method,
        path=path,
        summary="",
        parameters=[],
        request_body=None,
        tags=[],
        security=[],
    )


@contextmanager
def _client(pages: list[Any], *, base_url: str = "https://api.example.com"):
    requests: list[httpx.Request] = []
    remaining = list(pages)

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert remaining, "unexpected pagination request"
        page = remaining.pop(0)
        return page if isinstance(page, httpx.Response) else httpx.Response(200, json=page)

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        client = AttackIQClient(
            base_url,
            AuthContext(account_token="account-token", jwt=None),
            client=transport,
        )
        yield client, requests


def test_capped_pages_follow_server_page_size_without_count_or_short_page_cutoff():
    pages = [
        {"count": 3000, "results": [{"id": 1}], "next": "?page=2&page_size=1000"},
        {"count": 3000, "results": [{"id": 2}], "next": None},
    ]
    with _client(pages) as (client, requests):
        records = list(paginate_results(client, _operation(), page_size=2000))
    assert records == [{"id": 1}, {"id": 2}]
    assert [r.url.params["page_size"] for r in requests] == ["2000", "1000"]
    assert [r.url.params["page"] for r in requests] == ["1", "2"]


@pytest.mark.parametrize("extra", [0, 1])
def test_legacy_markers_obey_the_continuation_length_boundary(extra):
    marker = "private-marker-" + "x" * (
        pagination.MAX_CONTINUATION_LENGTH - len("private-marker-") + extra
    )
    pages = [
        {"results": [{"id": 1}], "next": marker},
        {"results": [{"id": 2}], "next": None},
    ]
    with _client(pages) as (client, requests):
        if extra:
            with pytest.raises(ValueError, match="continuation") as error:
                list(paginate_results(client, _operation(), page_size=10))
            assert "private-marker" not in str(error.value)
            assert len(requests) == 1
        else:
            assert list(paginate_results(client, _operation(), page_size=10)) == [
                {"id": 1}, {"id": 2},
            ]
            assert len(requests) == 2


@pytest.mark.parametrize("explicit", [False, True])
def test_cursor_walk_preserves_filters_and_duplicate_updated_rows_without_count(explicit):
    params: dict[str, Any] = {"assessment_results": True, "tag_id": "synthetic-tag"}
    if explicit:
        params["pagination"] = "cursor"
    original = dict(params)
    pages = [
        {
            "results": [{"id": "same", "version": 1}],
            "next": "?cursor=opaque%2Bposition%2F%3D&page_size=50",
        },
        {"results": [{"id": "same", "version": 2}], "next": "?cursor=last"},
        {"results": [{"id": "other"}], "next": None},
    ]
    with _client(pages) as (client, requests):
        records = list(paginate_results(client, _operation(), page_size=200, query_params=params))
    assert records == [{"id": "same", "version": 1}, {"id": "same", "version": 2}, {"id": "other"}]
    assert params == original
    assert ("page" not in requests[0].url.params) is explicit
    assert requests[1].url.params["cursor"] == "opaque+position/="
    assert requests[2].url.params["cursor"] == "last"
    for request in requests[1:]:
        assert "page" not in request.url.params
        assert request.url.params["page_size"] == "50"
        assert request.url.params["assessment_results"] == "true"
        assert request.url.params["tag_id"] == "synthetic-tag"
        if explicit:
            assert request.url.params["pagination"] == "cursor"
        assert request.headers["Authorization"] == "Token account-token"


@pytest.mark.parametrize(
    "next_url",
    [
        "https://evil.example/v1/results?cursor=private-cursor",
        "http://api.example.com/v1/results?cursor=private-cursor",
        "https://api.example.com:444/v1/results?cursor=private-cursor",
        "https://api.example.com:0/v1/results?cursor=private-cursor",
        "//evil.example/v1/results?cursor=private-cursor",
        "https://user:private-password@api.example.com/v1/results?cursor=private-cursor",
        "/v1/other?cursor=private-cursor",
        "https://api.example.com/v1/results?cursor=private-cursor#private-fragment",
        "https://api.example.com:bad/v1/results?cursor=private-cursor",
        "javascript:private-cursor",
        "\n?cursor=private-cursor",
        "https://api.example.com\\@evil.example/v1/results?cursor=private-cursor",
        "?cursor=" + "x" * 8192,
    ],
)
def test_untrusted_continuations_fail_without_another_request_or_private_errors(next_url):
    pages = [{"results": [{"id": 1}], "next": next_url}]
    with _client(pages) as (client, requests):
        with pytest.raises(ValueError) as error:
            list(
                paginate_results(
                    client,
                    _operation(),
                    page_size=10,
                    query_params={"assessment_results": True},
                )
            )
        assert len(requests) == 1
    for private in ["private-cursor", "private-password", "private-fragment", "evil.example"]:
        assert private not in str(error.value)


@pytest.mark.parametrize(
    "next_value",
    [
        "?cursor=one&cursor=two",
        "?cursor=",
        "?page=2&cursor=one",
        "?page=0",
        "?page=not-an-integer",
        "?page=2&page_size=11",
        "?page=2&new_filter=private",
        "?page=2&tag_id=changed",
        "?pagination=offset&page=2",
        "/v1/results",
        2,
        [],
    ],
)
def test_invalid_paging_or_changed_filters_fail_before_replay(next_value):
    pages = [{"results": [{"id": 1}], "next": next_value}]
    with _client(pages) as (client, requests):
        with pytest.raises(ValueError):
            list(
                paginate_results(
                    client,
                    _operation(),
                    page_size=10,
                    query_params={"assessment_results": True, "tag_id": "synthetic"},
                )
            )
        assert len(requests) == 1


def test_relative_continuation_preserves_configured_base_path_and_repeated_filters():
    params = {"assessment_results": True, "tag": ["one", "two"]}
    pages = [
        {"results": [{"id": 1}], "next": "?page=3&tag=one&tag=two&assessment_results=true"},
        {"results": [{"id": 2}], "next": None},
    ]
    with _client(pages, base_url="https://api.example.com/prefix") as (client, requests):
        list(paginate_results(client, _operation(), page_size=10, query_params=params))
    assert [r.url.path for r in requests] == ["/prefix/v1/results", "/prefix/v1/results"]
    assert requests[1].url.params.get_list("tag") == ["one", "two"]
    assert requests[1].url.params["page"] == "3"


@pytest.mark.parametrize("cursor", [False, True])
def test_repeated_continuations_are_rejected_before_duplicate_request(cursor):
    next_value = "?cursor=same" if cursor else "?page=1"
    pages = [
        {"results": [{"id": 1}], "next": next_value},
        {"results": [{"id": 2}], "next": next_value},
    ]
    with _client(pages) as (client, requests):
        with pytest.raises(ValueError, match="repeated a request"):
            list(
                paginate_results(
                    client,
                    _operation(),
                    page_size=10,
                    query_params={"assessment_results": True},
                )
            )
        assert len(requests) == (2 if cursor else 1)


def test_repeated_cursor_cannot_evade_cycle_detection_by_changing_page_size():
    pages = [
        {"results": [{"id": 1}], "next": "?cursor=same"},
        {"results": [{"id": 2}], "next": "?cursor=same&page_size=1"},
    ]
    with _client(pages) as (client, requests):
        with pytest.raises(ValueError, match="repeated a request"):
            list(
                paginate_results(
                    client,
                    _operation(),
                    page_size=10,
                    query_params={"assessment_results": True},
                )
            )
        assert len(requests) == 2


def test_hard_request_budget_errors_instead_of_claiming_completion(monkeypatch):
    monkeypatch.setattr(pagination, "MAX_PAGINATION_REQUESTS", 2)
    pages = [{"results": [{"id": 1}], "next": True}] * 2
    with _client(pages) as (client, requests):
        with pytest.raises(ValueError, match="safety limit"):
            list(paginate_results(client, _operation(), page_size=10))
        assert len(requests) == 2


@pytest.mark.parametrize("cursor", [False, True])
def test_max_pages_counts_requests_even_with_a_numbered_start_or_cursor(cursor):
    params: dict[str, Any] = {"assessment_results": True}
    if cursor:
        params["pagination"] = "cursor"
    else:
        params["page"] = 4
    next_value = "?cursor=second" if cursor else "?page=5"
    pages = [
        {"results": [{"id": 1}], "next": next_value},
        {"results": [{"id": 2}], "next": "?cursor=ignored"},
    ]
    with _client(pages) as (client, requests):
        records = list(
            paginate_results(
                client,
                _operation(),
                page_size=10,
                max_pages=2,
                query_params=params,
            )
        )
    assert records == [{"id": 1}, {"id": 2}]
    assert len(requests) == 2


@pytest.mark.parametrize(
    "params",
    [
        {"pagination": "cursor", "assessment_results": True, "ordering": "id"},
        {"pagination": "cursor"},
        {"cursor": "first", "assessment_results": False},
        {"cursor": "first", "page": 1, "assessment_results": True},
        {"pagination": "unknown"},
        {"cursor": "", "assessment_results": True},
        {"output": "csv"},
        {"output": " CSV "},
        {"export_observables": True},
        {"async_export": True},
        {"async_export": [True]},
        {"async_export": ["false", "true"]},
        {"async_export": ("1", "0")},
        {"export_observables": [False, True]},
        {"export_observables": ("1",)},
        {"output": ["json", "csv"]},
        {"output": (" CSV ", "json")},
        {"page": 0},
        {"page": True},
        {"page_size": 0},
    ],
)
def test_invalid_modes_and_export_selectors_never_start_pagination(params):
    with _client([]) as (client, requests):
        with pytest.raises(ValueError):
            list(paginate_results(client, _operation(), page_size=10, query_params=params))
        assert requests == []


def test_implicit_results_cursor_cannot_keep_ordering():
    pages = [{"results": [{"id": 1}], "next": "?cursor=next"}]
    with _client(pages) as (client, requests):
        with pytest.raises(ValueError, match="cannot be combined with ordering"):
            list(
                paginate_results(
                    client,
                    _operation(),
                    page_size=10,
                    query_params={"assessment_results": True, "ordering": "id"},
                )
            )
        assert len(requests) == 1


@pytest.mark.parametrize(
    "page",
    [
        None,
        {},
        {"results": None},
        {"results": {}},
        {"results": ["private-record"]},
        httpx.Response(200, content=b"private-response"),
    ],
)
def test_malformed_payloads_fail_with_safe_errors(page):
    with _client([page]) as (client, requests):
        with pytest.raises(ValueError) as error:
            list(paginate_results(client, _operation(), page_size=10))
        assert "private" not in str(error.value)
        assert len(requests) == 1


def test_empty_page_with_continuation_is_not_silent_completion():
    with _client([{"results": [], "next": "?page=2"}]) as (client, requests):
        with pytest.raises(ValueError, match="empty page with a continuation"):
            list(paginate_results(client, _operation(), page_size=10))
        assert len(requests) == 1


@pytest.mark.parametrize("next_value", [None, False, ""])
def test_empty_final_page_terminates_without_count(next_value):
    with _client([{"results": [], "next": next_value}]) as (client, requests):
        assert list(paginate_results(client, _operation(), page_size=10)) == []
        assert len(requests) == 1
