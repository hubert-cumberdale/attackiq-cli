from __future__ import annotations

import hashlib
import json
import re
from typing import Any
from urllib.parse import parse_qsl, urljoin, urlsplit

import httpx

MAX_PAGINATION_REQUESTS = 10_000
MAX_CONTINUATION_LENGTH = 8192
_PAGING_KEYS = {"page", "page_size", "cursor", "pagination"}


def _positive_integer(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int | str):
        raise ValueError(f"{label} must be a positive integer.")
    if isinstance(value, str) and (not value.isascii() or not value.isdecimal()):
        raise ValueError(f"{label} must be a positive integer.")
    try:
        result = int(value)
    except ValueError:
        raise ValueError(f"{label} must be a positive integer.") from None
    if result < 1:
        raise ValueError(f"{label} must be a positive integer.")
    return result


def _true(value: Any) -> bool:
    return value is True or (
        isinstance(value, int | str) and str(value).strip().lower() in {"true", "1"}
    )


def _origin(url: str) -> tuple[str, str | None, int | None]:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Invalid pagination continuation origin.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Pagination continuation must not contain credentials.")
    port = parsed.port
    return (
        parsed.scheme,
        parsed.hostname,
        (port if port is not None else (443 if parsed.scheme == "https" else 80)),
    )


def require_numbered_continuation(value: Any) -> None:
    """Reject a cursor response in a consumer that exposes only numbered pages."""
    if not isinstance(value, str):
        return
    try:
        if len(value) > MAX_CONTINUATION_LENGTH:
            raise ValueError
        pairs = parse_qsl(urlsplit(value).query, keep_blank_values=True, max_num_fields=1000)
    except ValueError:
        raise ValueError("Invalid results pagination continuation.") from None
    if any(key == "cursor" or (key == "pagination" and item == "cursor") for key, item in pairs):
        raise ValueError(
            "Results returned cursor pagination; numbered-page CLI/TUI views cannot advance it."
        )


class PaginationState:
    """Track bounded JSON paging without trusting a continuation as a request destination."""

    def __init__(
        self,
        *,
        request_url: str | None,
        query_params: dict[str, Any] | None,
        page_size: int,
        max_pages: int | None,
        results_endpoint: bool,
    ):
        self.request_url = request_url
        self.params = dict(query_params or {})
        self.max_pages = (
            _positive_integer(max_pages, "max_pages") if max_pages is not None else None
        )
        self.params["page_size"] = _positive_integer(
            self.params.get("page_size", page_size), "page_size"
        )
        self.page_size_limit = self.params["page_size"]
        self.results_endpoint = results_endpoint
        self.requests = 0
        self._seen: set[str] = set()
        self.cursor_mode = "cursor" in self.params or self.params.get("pagination") == "cursor"
        if "pagination" in self.params and self.params["pagination"] != "cursor":
            raise ValueError("Unsupported JSON pagination mode.")
        if self.cursor_mode:
            if "page" in self.params:
                raise ValueError("Cursor pagination cannot be combined with page numbers.")
            self._validate_cursor_mode(self.params)
        else:
            self.params["page"] = _positive_integer(self.params.get("page", 1), "page")
        encoded_params = httpx.QueryParams(self.params)
        if (
            any(_true(value) for value in encoded_params.get_list("async_export"))
            or any(_true(value) for value in encoded_params.get_list("export_observables"))
            or any(value.strip().lower() == "csv" for value in encoded_params.get_list("output"))
        ):
            raise ValueError("JSON pagination does not support API export selectors.")
        self.filters = {key: value for key, value in self.params.items() if key not in _PAGING_KEYS}

    def _validate_cursor_mode(self, params: dict[str, Any]) -> None:
        if "cursor" in params and (not isinstance(params["cursor"], str) or not params["cursor"]):
            raise ValueError("Pagination cursor must be a nonempty string.")
        if self.results_endpoint:
            if not _true(params.get("assessment_results")):
                raise ValueError("Results cursor pagination requires assessment_results=true.")
            if "ordering" in params:
                raise ValueError("Results cursor pagination cannot be combined with ordering.")

    def start_request(self) -> None:
        if self.requests >= MAX_PAGINATION_REQUESTS:
            raise ValueError("Pagination safety limit reached before completion.")
        position = (
            ("cursor", self.params.get("cursor"))
            if self.cursor_mode
            else ("page", self.params["page"])
        )
        encoded = json.dumps(position).encode("utf-8")
        fingerprint = hashlib.sha256(encoded).hexdigest()
        if fingerprint in self._seen:
            raise ValueError(
                "Pagination continuation repeated a request; completion is unverified."
            )
        self._seen.add(fingerprint)
        self.requests += 1

    def advance(self, next_value: Any, *, has_items: bool) -> bool:
        if next_value is None or next_value is False or next_value == "":
            return False
        if not has_items:
            raise ValueError("Pagination returned an empty page with a continuation.")
        if self.max_pages is not None and self.requests >= self.max_pages:
            return False
        if isinstance(next_value, str) and len(next_value) > MAX_CONTINUATION_LENGTH:
            raise ValueError("Pagination continuation exceeds the supported length.")
        # Preserve legacy numbered-page markers without treating them as URLs or cursors.
        if next_value is True or (
            isinstance(next_value, str)
            and re.fullmatch(r"(?:[A-Za-z0-9_-]+|page=[0-9]+)", next_value)
        ):
            if self.cursor_mode:
                raise ValueError(
                    "Cursor pagination requires a continuation URL containing a cursor."
                )
            self.params["page"] += 1
            return True
        if not isinstance(next_value, str):
            raise ValueError("Pagination continuation must be a URL or a numbered-page marker.")
        self.params = self._continuation_params(next_value)
        return True

    def _continuation_params(self, value: str) -> dict[str, Any]:
        if (
            not self.request_url
            or len(value) > MAX_CONTINUATION_LENGTH
            or any(ord(char) <= 32 or ord(char) == 127 for char in value)
            or "\\" in value
            or "#" in value
        ):
            raise ValueError("Invalid pagination continuation URL.")
        try:
            target = urljoin(self.request_url, value)
            if _origin(target) != _origin(self.request_url):
                raise ValueError("Pagination continuation must use the configured origin.")
            parsed = urlsplit(target)
            if parsed.path != urlsplit(self.request_url).path:
                raise ValueError("Pagination continuation must use the same endpoint path.")
            pairs = parse_qsl(parsed.query, keep_blank_values=True, max_num_fields=1000)
        except ValueError:
            # URL parsing errors can include private URL components; keep the error static.
            raise ValueError("Invalid pagination continuation origin, path, or query.") from None
        query: dict[str, list[str]] = {}
        for key, item in pairs:
            query.setdefault(key, []).append(item)
        for key, values in query.items():
            if key in _PAGING_KEYS:
                if len(values) != 1:
                    raise ValueError("Pagination continuation repeats a paging parameter.")
            elif key not in self.filters or values != httpx.QueryParams(
                {key: self.filters[key]}
            ).get_list(key):
                raise ValueError("Pagination continuation changes or introduces a filter.")
        paging = {key: values[0] for key, values in query.items() if key in _PAGING_KEYS}
        if "pagination" in paging and paging["pagination"] != "cursor":
            raise ValueError("Unsupported JSON pagination mode.")
        cursor = "cursor" in paging or paging.get("pagination") == "cursor"
        params = {**self.filters, "page_size": self.params["page_size"], **paging}
        if "page_size" in paging:
            params["page_size"] = _positive_integer(paging["page_size"], "page_size")
            if params["page_size"] > self.page_size_limit:
                raise ValueError("Pagination continuation increases the requested page size.")
        if cursor:
            if "page" in paging or "cursor" not in paging:
                raise ValueError("Cursor continuation must contain a cursor and no page number.")
            if "pagination" not in params and "pagination" in self.params:
                params["pagination"] = self.params["pagination"]
            self._validate_cursor_mode(params)
            self.cursor_mode = True
        elif self.cursor_mode or "page" not in paging:
            raise ValueError("Pagination continuation is missing the required paging state.")
        else:
            params["page"] = _positive_integer(paging["page"], "page")
        return params
