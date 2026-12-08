"""Fail-closed, non-exploitative probe engine for EASM AttackIQ scenarios.

Advisory applicability is immutable scenario profile data. Runtime parameters can
describe an EASM observation, but cannot broaden a vendor-defined affected range.
The engine never reads response bodies, follows redirects, or performs a
state-changing request.
"""

from __future__ import annotations

import re
import socket
import ssl
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from email.message import Message
from secrets import token_hex
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit, urlunsplit
from urllib.request import HTTPHandler, HTTPRedirectHandler, HTTPSHandler, Request, build_opener

MAX_REPORTED_LENGTH = 1_048_576
MAX_VERSION_TEXT = 80


class ProbeConfigurationError(ValueError):
    """Raised when a probe or immutable profile is unsafe or invalid."""


class ProbeTransportError(RuntimeError):
    """A sanitized transport failure that cannot disclose target details."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ARG002,D102
        return None


@dataclass(frozen=True)
class ParsedVersion:
    """Comparable vendor release plus optional Check Point hotfix take."""

    release: tuple[int, ...]
    hotfix_take: int | None = None


@dataclass(frozen=True)
class Observation:
    """Metadata retained for a request; response content is never retained."""

    status_code: int | None
    elapsed_ms: int
    bounded_content_length: int | None
    outcome: str

    @property
    def status_class(self) -> str:
        if self.status_code is None:
            return "network"
        return f"{self.status_code // 100}xx"


@dataclass(frozen=True)
class ProbeResult:
    """A gate decision and zero or more safe observations."""

    decision: str
    outcome: str
    observations: Sequence[Observation]
    gate_reason: str | None = None

    @property
    def phase_success(self) -> bool:
        return self.outcome == "possible_exposure"


Transport = Callable[[str, str, Mapping[str, str], bytes | None, int, bool], Observation]


def _normalized_product(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.lower()))


def _release_tuple(value: str) -> tuple[int, ...]:
    """Turn a validated vendor release core into a stable comparable tuple."""

    components: list[int] = []
    for token in re.findall(r"\d+|[A-Za-z]+", value):
        if token.isdigit():
            components.append(int(token))
        else:
            # Suffix ordering is needed for Cisco 17.9.4a and PAN-OS h-builds.
            ordinal = 0
            for character in token.lower():
                ordinal = ordinal * 27 + (ord(character) - ord("a") + 1)
            components.append(ordinal)
    if not components:
        raise ProbeConfigurationError("version must contain a release number")
    return tuple(components)


_NUMERIC_PREFIX = re.compile(
    r"(?ix)^(?:"
    r"pan-os|fortios(?:-6k7k)?|asyncos|adobe\s+aem|aem|"
    r"netscaler(?:\s+(?:adc|gateway))?|"
    r"microsoft\s+exchange(?:\s+server)?(?:\s+20(?:13|16|19))?|"
    r"exchange(?:\s+server)?(?:\s+20(?:13|16|19))?|"
    r"cisco\s+(?:ios\s+xe|asa|ftd)"
    r")\s+(?:version\s+)?"
)
_NUMERIC_CORE = re.compile(
    r"(?i)^\d+(?:\.\d+){0,4}(?:(?:-?[a-z]+\d*)|(?:-\d+(?:\.\d+)*))?$"
)
_IOS_CORE = re.compile(
    r"(?i)^\d+(?:\.\d+){1,3}(?:\(\d+\))?(?:[a-z]+\d*)?(?:-?[a-z]+\d*)?$"
)
_HEADER_NAME = re.compile(r"^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$")


def parse_vendor_version(value: str, scheme: str = "numeric") -> ParsedVersion:
    """Strictly parse supported vendor release formats; reject ambiguous text."""

    if not isinstance(value, str) or not value.strip() or len(value) > MAX_VERSION_TEXT:
        raise ProbeConfigurationError("version must be a short non-empty string")
    cleaned = " ".join(value.strip().split())
    if re.search(r"(?i)\b(?:unknown|unavailable|n/?a)\b", cleaned):
        raise ProbeConfigurationError("version is unknown")

    if scheme == "checkpoint":
        match = re.fullmatch(
            r"(?i)(?:check\s+point\s+)?(R\d+(?:\.\d+)?)"
            r"(?:\s+(?:jumbo\s+hotfix\s+accumulator\s+)?take\s+(\d+))?"
            r"(?:\s+(?:hotfix|fixed|protected)\s+CVE-\d{4}-\d{4,7})?",
            cleaned,
        )
        if not match:
            raise ProbeConfigurationError("malformed Check Point release or hotfix")
        return ParsedVersion(
            _release_tuple(match.group(1)[1:]),
            int(match.group(2)) if match.group(2) else None,
        )

    if scheme == "cisco_ios":
        cleaned = re.sub(
            r"(?i)^cisco\s+ios(?:\s+(?:xe|xr))?\s+(?:version\s+)?",
            "",
            cleaned,
        )
        if not _IOS_CORE.fullmatch(cleaned):
            raise ProbeConfigurationError("malformed Cisco IOS release")
        return ParsedVersion(_release_tuple(cleaned))

    if scheme != "numeric":
        raise ProbeConfigurationError("profile has an unsupported version scheme")
    cleaned = _NUMERIC_PREFIX.sub("", cleaned)
    cleaned = re.sub(r"(?i)^version\s+", "", cleaned)
    if not _NUMERIC_CORE.fullmatch(cleaned):
        raise ProbeConfigurationError("malformed vendor release")
    return ParsedVersion(_release_tuple(cleaned))


def _compare_versions(left: tuple[int, ...], right: tuple[int, ...]) -> int:
    width = max(len(left), len(right))
    normalized_left = left + (0,) * (width - len(left))
    normalized_right = right + (0,) * (width - len(right))
    return (normalized_left > normalized_right) - (normalized_left < normalized_right)


def _rule_applies_to_product(rule: Mapping[str, object], observed_product: str) -> bool:
    products = rule.get("products")
    if products is None:
        return True
    if not isinstance(products, list | tuple) or not products:
        raise ProbeConfigurationError("matrix rule products must be a non-empty list")
    normalized = _normalized_product(observed_product)
    return normalized in {_normalized_product(str(product)) for product in products}


def _matrix_value(value: object, scheme: str) -> tuple[int, ...]:
    if not isinstance(value, str):
        raise ProbeConfigurationError("matrix release must be a string")
    return parse_vendor_version(value, scheme).release


def _matches_rule(
    observed: ParsedVersion,
    rule: Mapping[str, object],
    scheme: str,
) -> bool:
    release = observed.release
    if "versions" in rule:
        versions = rule["versions"]
        if not isinstance(versions, list | tuple) or not versions:
            raise ProbeConfigurationError("matrix versions must be a non-empty list")
        return any(
            _compare_versions(release, _matrix_value(item, scheme)) == 0 for item in versions
        )

    branch = rule.get("branch")
    if branch is not None:
        branch_tuple = _matrix_value(branch, scheme)
        if release[: len(branch_tuple)] != branch_tuple:
            return False
    minimum = rule.get("min")
    maximum = rule.get("max")
    before = rule.get("before")
    if minimum is not None and _compare_versions(release, _matrix_value(minimum, scheme)) < 0:
        return False
    if maximum is not None and _compare_versions(release, _matrix_value(maximum, scheme)) > 0:
        return False
    if before is not None and _compare_versions(release, _matrix_value(before, scheme)) >= 0:
        return False
    return any(value is not None for value in (branch, minimum, maximum, before))


def version_is_affected(
    observed_product: str,
    observed_version: str,
    profile: Mapping[str, object],
) -> bool:
    """Evaluate only the immutable advisory matrix embedded in ``profile``."""

    policy = profile.get("version_policy")
    if not isinstance(policy, Mapping):
        raise ProbeConfigurationError("probe profile has no version policy")
    scheme = str(policy.get("scheme") or "numeric")
    parsed = parse_vendor_version(observed_version, scheme)

    fixed_patterns = policy.get("fixed_version_patterns", [])
    if not isinstance(fixed_patterns, list | tuple):
        raise ProbeConfigurationError("fixed version patterns must be a list")
    for pattern in fixed_patterns:
        if not isinstance(pattern, str) or len(pattern) > 160:
            raise ProbeConfigurationError("fixed version pattern is invalid")
        if re.search(pattern, observed_version):
            return False

    mode = policy.get("mode")
    if mode == "all_supported":
        return True
    if mode != "ranges":
        raise ProbeConfigurationError("probe profile has an unsupported version policy")
    rules = policy.get("rules")
    if not isinstance(rules, list | tuple) or not rules:
        raise ProbeConfigurationError("probe profile has no advisory matrix rules")
    return any(
        _rule_applies_to_product(rule, observed_product) and _matches_rule(parsed, rule, scheme)
        for rule in rules
        if isinstance(rule, Mapping)
    )


def _target_endpoint(target_url: str, profile: Mapping[str, object]) -> str:
    if not isinstance(target_url, str) or len(target_url) > 2048:
        raise ProbeConfigurationError("target must be a bounded string")
    parsed = urlsplit(target_url)
    protocol = str(profile.get("protocol") or "http")
    allowed_schemes = {"tcp"} if protocol == "tcp_connect" else {"http", "https"}
    if parsed.scheme not in allowed_schemes or not parsed.hostname:
        expected = "tcp" if protocol == "tcp_connect" else "HTTP or HTTPS"
        raise ProbeConfigurationError(f"target must use {expected} and include a host")
    if parsed.username or parsed.password:
        raise ProbeConfigurationError("target must not contain user information")
    if parsed.query or parsed.fragment:
        raise ProbeConfigurationError("target must not contain a query or fragment")
    try:
        parsed_port = parsed.port
    except ValueError as exc:
        raise ProbeConfigurationError("target contains an invalid port") from exc
    if parsed_port is not None and not 1 <= parsed_port <= 65535:
        raise ProbeConfigurationError("target contains an invalid port")
    required_port = profile.get("required_port")
    if required_port is not None and parsed_port != required_port:
        raise ProbeConfigurationError(f"target must explicitly use TCP port {required_port}")
    if protocol == "tcp_connect" and (parsed.path not in {"", "/"}):
        raise ProbeConfigurationError("TCP target must not contain a path")
    return urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))


def validate_configuration(
    target_url: str,
    observed_product: str,
    observed_version: str,
    approved: bool,
    prerequisites_confirmed: bool,
    source_zone: str,
    source_zone_approved: bool,
    timeout_seconds: int,
    verify_tls: bool,
    profile: Mapping[str, object],
) -> None:
    """Validate bounded runtime inputs and immutable request definitions."""

    _target_endpoint(target_url, profile)
    if not isinstance(observed_product, str) or len(observed_product) > 120:
        raise ProbeConfigurationError("observed product must be a bounded string")
    if not isinstance(observed_version, str) or len(observed_version) > MAX_VERSION_TEXT:
        raise ProbeConfigurationError("observed version must be a bounded string")
    for value, label in (
        (approved, "approved"),
        (prerequisites_confirmed, "prerequisites confirmed"),
        (source_zone_approved, "source zone approved"),
        (verify_tls, "verify TLS"),
    ):
        if type(value) is not bool:
            raise ProbeConfigurationError(f"{label} must be a boolean")
    if not isinstance(source_zone, str) or len(source_zone) > 120:
        raise ProbeConfigurationError("source zone must be a bounded string")
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 30:
        raise ProbeConfigurationError("timeout must be between 1 and 30 seconds")
    aliases = profile.get("product_aliases")
    requests = profile.get("requests")
    if not isinstance(aliases, list | tuple) or not aliases:
        raise ProbeConfigurationError("probe profile has no product aliases")
    if not isinstance(requests, list | tuple) or not requests or len(requests) > 8:
        raise ProbeConfigurationError("probe profile request count is invalid")
    if not isinstance(profile.get("version_policy"), Mapping):
        raise ProbeConfigurationError("probe profile has no immutable version policy")


def evaluate_gate(
    observed_product: str,
    observed_version: str,
    approved: bool,
    prerequisites_confirmed: bool,
    source_zone: str,
    source_zone_approved: bool,
    profile: Mapping[str, object],
) -> str | None:
    """Return a safe gate reason, or ``None`` when transport is authorized."""

    if approved is not True:
        return "approval_required"
    if not observed_product.strip():
        return "missing_product"
    product_aliases = profile.get("product_aliases")
    if not isinstance(product_aliases, list | tuple) or not product_aliases:
        raise ProbeConfigurationError("probe profile has no product aliases")
    aliases = {_normalized_product(str(alias)) for alias in product_aliases}
    if _normalized_product(observed_product) not in aliases:
        return "product_mismatch"
    if not observed_version.strip():
        return "missing_version"
    try:
        affected = version_is_affected(observed_product, observed_version, profile)
    except ProbeConfigurationError:
        return "malformed_version"
    if not affected:
        return "version_mismatch"
    prerequisites = profile.get("prerequisites", [])
    if prerequisites and prerequisites_confirmed is not True:
        return "prerequisites_unconfirmed"
    if profile.get("requires_source_zone") is True:
        if not source_zone.strip():
            return "source_zone_required"
        if source_zone_approved is not True:
            return "source_zone_not_approved"
    return None


def _bounded_content_length(headers: Mapping[str, str] | Message) -> int | None:
    raw_value = headers.get("Content-Length")
    if raw_value is None:
        return None
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return None
    if value < 0:
        return None
    return min(value, MAX_REPORTED_LENGTH)


def perform_network_request(
    method: str,
    url: str,
    headers: Mapping[str, str],
    body: bytes | None,
    timeout_seconds: int,
    verify_tls: bool,
) -> Observation:
    """Perform a header-only HTTP request or a zero-byte TCP connect canary."""

    if method == "CONNECT" and urlsplit(url).scheme == "tcp":
        parsed = urlsplit(url)
        port = parsed.port
        if parsed.hostname is None or port is None:
            raise ProbeConfigurationError("TCP target must include a host and port")
        started = time.monotonic()
        try:
            connection = socket.create_connection(
                (parsed.hostname, port), timeout=timeout_seconds
            )
            connection.close()
        except TimeoutError as exc:
            raise ProbeTransportError("timeout") from exc
        except OSError as exc:
            raise ProbeTransportError("transport_error") from exc
        elapsed_ms = max(0, int((time.monotonic() - started) * 1000))
        return Observation(None, elapsed_ms, None, "possible_exposure")

    context = ssl.create_default_context()
    if not verify_tls:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE  # nosec B501 - explicit compatibility option
    opener = build_opener(HTTPHandler(), HTTPSHandler(context=context), _NoRedirect())
    request = Request(url=url, data=body, headers=dict(headers), method=method)
    started = time.monotonic()
    try:
        response = opener.open(request, timeout=timeout_seconds)
        try:
            status_code = response.getcode()
            content_length = _bounded_content_length(response.headers)
        finally:
            response.close()
    except HTTPError as exc:
        status_code = exc.code
        content_length = _bounded_content_length(exc.headers)
        exc.close()
    except TimeoutError as exc:
        raise ProbeTransportError("timeout") from exc
    except URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            raise ProbeTransportError("timeout") from exc
        raise ProbeTransportError("transport_error") from exc
    except OSError as exc:
        raise ProbeTransportError("transport_error") from exc

    elapsed_ms = max(0, int((time.monotonic() - started) * 1000))
    if 200 <= status_code < 300:
        outcome = "possible_exposure"
    elif 300 <= status_code < 400:
        outcome = "redirected"
    elif status_code in {401, 403, 404, 405, 406, 410, 429}:
        outcome = "blocked"
    else:
        outcome = "inconclusive"
    return Observation(status_code, elapsed_ms, content_length, outcome)


# Backward-compatible name for tests and generated code that imported it directly.
perform_http_request = perform_network_request


def execute_probe(
    target_url: str,
    observed_product: str,
    observed_version: str,
    approved: bool,
    prerequisites_confirmed: bool,
    source_zone: str,
    source_zone_approved: bool,
    timeout_seconds: int,
    verify_tls: bool,
    profile: Mapping[str, object],
    transport: Transport = perform_network_request,
) -> ProbeResult:
    """Apply immutable gates, execute safe request shapes, and aggregate metadata."""

    validate_configuration(
        target_url,
        observed_product,
        observed_version,
        approved,
        prerequisites_confirmed,
        source_zone,
        source_zone_approved,
        timeout_seconds,
        verify_tls,
        profile,
    )
    gate_reason = evaluate_gate(
        observed_product,
        observed_version,
        approved,
        prerequisites_confirmed,
        source_zone,
        source_zone_approved,
        profile,
    )
    if gate_reason:
        return ProbeResult("blocked_by_gate", "not_executed", (), gate_reason)

    endpoint = _target_endpoint(target_url, profile)
    canary = token_hex(8)
    observations = []
    request_specs = profile.get("requests")
    if not isinstance(request_specs, list | tuple):
        raise ProbeConfigurationError("probe profile request count is invalid")
    for request_spec in request_specs:
        if not isinstance(request_spec, Mapping):
            raise ProbeConfigurationError("probe request must be an object")
        method = str(request_spec["method"]).upper()
        protocol = str(profile.get("protocol") or "http")
        allowed_methods = {"CONNECT"} if protocol == "tcp_connect" else {"GET", "HEAD", "POST"}
        if method not in allowed_methods:
            raise ProbeConfigurationError("probe profile contains an invalid method")
        path = str(request_spec.get("path") or "")
        if protocol != "tcp_connect" and (not path.startswith("/") or len(path) > 512):
            raise ProbeConfigurationError("probe profile contains an invalid path")
        rendered_path = path.format(canary=quote(canary, safe=""))
        body_template = request_spec.get("body")
        body = None
        if body_template is not None:
            rendered_body = str(body_template).format(canary=quote(canary, safe=""))
            if len(rendered_body) > 1024 or not rendered_body.isascii():
                raise ProbeConfigurationError("probe profile body exceeds the safety limit")
            body = rendered_body.encode("ascii")
        headers = {
            "Accept": "*/*",
            "Connection": "close",
            "User-Agent": "AttackIQ-EASM-Safe-Probe/2.0",
            "X-AttackIQ-Probe": canary,
        }
        profile_headers = request_spec.get("headers", {})
        if not isinstance(profile_headers, Mapping) or len(profile_headers) > 16:
            raise ProbeConfigurationError("probe profile headers are invalid")
        rendered_headers = {
            str(key): str(value).format(canary=quote(canary, safe=""))
            for key, value in profile_headers.items()
        }
        if any(
            not _HEADER_NAME.fullmatch(key)
            or len(key) > 80
            or len(value) > 512
            or "\r" in value
            or "\n" in value
            for key, value in rendered_headers.items()
        ):
            raise ProbeConfigurationError("probe profile headers exceed the safety limit")
        headers.update(rendered_headers)
        try:
            observation = transport(
                method,
                endpoint + rendered_path,
                headers,
                body,
                timeout_seconds,
                verify_tls,
            )
        except ProbeTransportError as exc:
            transport_outcome = (
                str(exc) if str(exc) in {"timeout", "transport_error"} else "transport_error"
            )
            observation = Observation(None, timeout_seconds * 1000, None, transport_outcome)
        observations.append(observation)

    outcomes = {observation.outcome for observation in observations}
    if "possible_exposure" in outcomes:
        aggregate_outcome = "possible_exposure"
    elif outcomes == {"blocked"}:
        aggregate_outcome = "blocked"
    elif outcomes.issubset({"blocked", "redirected"}) and "redirected" in outcomes:
        aggregate_outcome = "redirected"
    elif outcomes == {"timeout"}:
        aggregate_outcome = "timeout"
    else:
        aggregate_outcome = "inconclusive"
    return ProbeResult("executed", aggregate_outcome, tuple(observations))
