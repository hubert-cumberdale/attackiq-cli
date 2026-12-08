from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Annotated, Any

import httpx
import typer
from rich.console import Console

from attackiq_cli.cli_config import load_config_or_exit
from attackiq_cli.cli_usage import MissingInput
from attackiq_cli.config import ConfigError, validate_timeout
from attackiq_cli.exporter import SOURCE_TYPE_FIELD_ORDER, write_csv_records, write_json
from attackiq_cli.services import (
    ServiceContext,
    SourceTypeFilters,
    build_auth_context,
    build_source_type_summary_records,
    ensure_auth,
    resolve_base_url,
    warn_if_insecure_base_url,
)
from attackiq_cli.services import list_source_types as svc_list_source_types
from attackiq_cli.spec import SpecIndex

console = Console()

source_types_app = typer.Typer(
    help="Source type commands.",
    pretty_exceptions_show_locals=False,
)

__all__ = [
    "list_source_types",
    "source_types_app",
]


def warn_if_insecure(base_url: str) -> None:
    if warn_if_insecure_base_url(base_url):
        console.print("[yellow]Warning: Base URL uses http:// (TLS disabled).[/yellow]")


def _format_http_error_message(exc: httpx.HTTPError) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        return f"Request failed ({exc.response.status_code}): {exc}"
    if isinstance(exc, httpx.TimeoutException):
        return f"Request timed out: {exc}"
    if isinstance(exc, httpx.ConnectError):
        return f"Network connection failed: {exc}"
    return f"Request failed: {exc}"


def _print_http_error_and_exit(exc: httpx.HTTPError) -> None:
    console.print(f"[red]{_format_http_error_message(exc)}[/red]")
    raise typer.Exit(code=1) from exc


def _normalize_uuid(value: str, *, label: str) -> str:
    uuid_pattern = re.compile(
        r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
        r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
    )
    normalized = value.strip()
    if not uuid_pattern.match(normalized):
        raise typer.BadParameter(f"{label} must be a UUID.")
    return normalized


@source_types_app.command("list")
def list_source_types(
    ctx: typer.Context,
    company_id: Annotated[
        str,
        typer.Option(
            "--company-id",
            help="Company UUID required by the source-types endpoint.",
        ),
    ],
    connector_id: Annotated[
        str,
        typer.Option(
            "--connector-id",
            help="Global connector UUID to list source types for.",
        ),
    ],
    object_fingerprint: Annotated[
        str | None,
        typer.Option(
            "--object-fingerprint",
            help="Filter by source type object fingerprint.",
        ),
    ] = None,
    unassigned_for: Annotated[
        str | None,
        typer.Option(
            "--unassigned-for",
            help="Assessment or object UUID used by the unassigned_for filter.",
        ),
    ] = None,
    page_size: Annotated[
        int,
        typer.Option("--page-size", help="Number of results per page."),
    ] = 200,
    page: Annotated[
        int | None,
        typer.Option("--page", help="Page number within results."),
    ] = None,
    output_format: Annotated[
        str,
        typer.Option(
            "--output-format",
            help="Output format: json or csv.",
        ),
    ] = "json",
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Destination file for JSON output (defaults to stdout).",
        ),
    ] = None,
    insecure: Annotated[
        bool,
        typer.Option("--insecure", help="Disable TLS verification."),
    ] = False,
    timeout: Annotated[
        float | None,
        typer.Option("--timeout", help="Request timeout in seconds."),
    ] = None,
) -> None:
    if page_size < 1:
        raise typer.BadParameter("page-size must be >= 1.")
    if page is not None and page < 1:
        raise typer.BadParameter("page must be >= 1.")
    fmt = output_format.lower()
    if fmt not in {"json", "csv"}:
        raise typer.BadParameter("output-format must be json or csv.")
    if fmt == "csv" and output is None:
        raise MissingInput("CSV output requires --output.")
    if timeout is not None:
        try:
            timeout = validate_timeout(timeout)
        except ConfigError as exc:
            raise typer.BadParameter(str(exc)) from exc

    filters = SourceTypeFilters(
        company_id=_normalize_uuid(company_id, label="--company-id"),
        connector_id=_normalize_uuid(connector_id, label="--connector-id"),
        object_fingerprint=object_fingerprint,
        unassigned_for=(
            _normalize_uuid(unassigned_for, label="--unassigned-for")
            if unassigned_for is not None
            else None
        ),
    )

    cfg = load_config_or_exit()
    try:
        base_url = resolve_base_url(cfg, None)
    except ConfigError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    warn_if_insecure(base_url)
    if insecure:
        console.print("[yellow]Warning: TLS verification disabled for this request.[/yellow]")

    auth = build_auth_context(cfg, preferred_scheme="auto")
    index = SpecIndex.from_file(ctx.obj["spec_path"])
    op = index.get_operation("v1_source_types_list")
    try:
        warnings = ensure_auth(op, auth)
    except ValueError as exc:
        for line in str(exc).splitlines():
            console.print(f"[red]{line}[/red]")
        raise typer.Exit(code=1) from exc
    for warning in warnings:
        console.print(f"[yellow]{warning}[/yellow]")

    context = ServiceContext(config=cfg, base_url=base_url, auth=auth, spec=index)
    try:
        source_types = svc_list_source_types(
            context,
            page=page,
            page_size=page_size,
            filters=filters,
            insecure=insecure,
            timeout=timeout,
            check_auth=False,
        )
    except ValueError as exc:
        for line in str(exc).splitlines():
            console.print(f"[red]{line}[/red]")
        raise typer.Exit(code=1) from exc
    except httpx.HTTPError as exc:
        _print_http_error_and_exit(exc)

    records: list[dict[str, Any]] = build_source_type_summary_records(source_types)
    if fmt == "csv":
        if output is None:
            raise MissingInput("CSV output requires --output.")
        output.parent.mkdir(parents=True, exist_ok=True)
        write_csv_records(output, records, preferred_fields=SOURCE_TYPE_FIELD_ORDER)
        return

    if output is None:
        write_json(sys.stdout, records)
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    write_json(output, records)
