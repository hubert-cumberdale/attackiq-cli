from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated

import httpx
import typer
from rich.console import Console

from attackiq_cli.cli_usage import MissingInput
from attackiq_cli.config import ConfigError, validate_timeout
from attackiq_cli.exporter import write_csv_records, write_json
from attackiq_cli.service_core import load_service_context, warn_if_insecure_base_url
from attackiq_cli.services_unified_mitigations import (
    SUMMARY_FIELDS,
    UnifiedMitigationFilters,
    build_unified_mitigation_query_params,
    list_unified_mitigations,
)

console = Console(stderr=True)
unified_mitigations_app = typer.Typer(
    help="Read-only unified mitigation inventory.",
    pretty_exceptions_show_locals=False,
)


def _optional_bool(value: str | None, *, label: str) -> bool | None:
    if value is None:
        return None
    normalized = value.strip().lower()
    if normalized not in {"true", "false"}:
        raise typer.BadParameter(f"{label} must be true or false.")
    return normalized == "true"


@unified_mitigations_app.command("list")
def list_inventory(
    ctx: typer.Context,
    source_type: Annotated[
        str | None,
        typer.Option(
            help="Source category: ava, custom, integration, or repository.",
        ),
    ] = None,
    severity: Annotated[
        str | None,
        typer.Option(
            help="Severity: critical, high, medium, or low.",
        ),
    ] = None,
    stage: Annotated[
        str | None, typer.Option(help="Lifecycle stage: dev, prod, staging, or test.")
    ] = None,
    is_active: Annotated[
        str | None, typer.Option(help="Filter active state: true or false.")
    ] = None,
    include_inactive: Annotated[
        str, typer.Option(help="Include inactive records: true or false.")
    ] = "false",
    include_empty_content: Annotated[
        str,
        typer.Option(
            help="Include records without rule content: true or false.",
        ),
    ] = "false",
    page: Annotated[int, typer.Option(help="Fetch this single page (>= 1).")] = 1,
    page_size: Annotated[int, typer.Option(help="Records per page, from 1 to 200.")] = 50,
    output_format: Annotated[str, typer.Option(help="Summary format: json or csv.")] = "json",
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Destination file; JSON defaults to stdout, CSV requires a file.",
        ),
    ] = None,
    insecure: Annotated[bool, typer.Option(help="Disable TLS verification explicitly.")] = False,
    timeout: Annotated[float | None, typer.Option(help="Request timeout in seconds.")] = None,
) -> None:
    """List one summary page. Excludes inactive and empty-content records by default."""
    fmt = output_format.lower()
    if fmt not in {"json", "csv"}:
        raise typer.BadParameter("output-format must be json or csv.")
    if fmt == "csv" and output is None:
        raise MissingInput("CSV output requires --output.")
    if page < 1:
        raise typer.BadParameter("page must be >= 1.")
    if not 1 <= page_size <= 200:
        raise typer.BadParameter("page-size must be between 1 and 200.")
    filters = UnifiedMitigationFilters(
        source_type=source_type,
        severity=severity,
        stage=stage,
        is_active=_optional_bool(is_active, label="is-active"),
        include_inactive=_optional_bool(include_inactive, label="include-inactive") is True,
        include_empty_content=_optional_bool(
            include_empty_content,
            label="include-empty-content",
        )
        is True,
    )
    try:
        build_unified_mitigation_query_params(filters)
        if timeout is not None:
            timeout = validate_timeout(timeout)
    except (ValueError, ConfigError) as exc:
        raise typer.BadParameter(str(exc)) from None

    try:
        context = load_service_context(ctx.obj["spec_path"])
    except (ConfigError, ValueError, OSError, KeyError):
        console.print("Unable to load configuration or API schema. Check local settings.")
        raise typer.Exit(1) from None
    if warn_if_insecure_base_url(context.base_url):
        console.print("Warning: Base URL uses http:// (TLS disabled).")
    if insecure or not context.config.verify_tls:
        console.print("Warning: TLS verification disabled for this request.")
    try:
        records = list_unified_mitigations(
            context,
            filters=filters,
            page=page,
            page_size=page_size,
            insecure=insecure,
            timeout=timeout,
        )
    except httpx.HTTPStatusError as exc:
        console.print(f"Request failed (HTTP {exc.response.status_code}).")
        raise typer.Exit(1) from None
    except httpx.TimeoutException:
        console.print("Request timed out. Check connectivity or increase --timeout.")
        raise typer.Exit(1) from None
    except httpx.HTTPError:
        console.print("Request failed. Check connectivity and configuration.")
        raise typer.Exit(1) from None
    except ValueError as exc:
        console.print(str(exc), markup=False)
        raise typer.Exit(1) from None
    except KeyError:
        console.print("API schema is missing the unified mitigation list operation.")
        raise typer.Exit(1) from None

    try:
        if output is not None:
            output.parent.mkdir(parents=True, exist_ok=True)
            if fmt == "csv":
                write_csv_records(
                    output,
                    records,
                    preferred_fields=SUMMARY_FIELDS,
                    include_preferred_missing=True,
                    include_other_fields=False,
                )
            else:
                write_json(output, records)
        else:
            write_json(sys.stdout, records)
    except OSError:
        console.print("Unable to write inventory output. Check destination permissions.")
        raise typer.Exit(1) from None
