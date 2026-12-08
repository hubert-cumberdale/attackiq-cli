from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Annotated

import httpx
import typer
from rich.console import Console

from attackiq_cli.anvilogic_apply import (
    ApplyPlanError,
    AttackIQApplyBackend,
    apply_reconciliation_plan,
    load_apply_plan,
)
from attackiq_cli.anvilogic_reconcile import (
    ReconciliationError,
    build_reconciliation,
    load_anvilogic_export,
    load_attackiq_export,
    write_reconciliation,
)
from attackiq_cli.cli_config import load_config_or_exit
from attackiq_cli.config import ConfigError, validate_timeout
from attackiq_cli.service_core import (
    ServiceContext,
    build_auth_context,
    resolve_base_url,
    warn_if_insecure_base_url,
)
from attackiq_cli.spec import SpecIndex

console = Console()

reconcile_app = typer.Typer(
    no_args_is_help=True,
    help="Build and apply deterministic cross-product reconciliation plans.",
    pretty_exceptions_show_locals=False,
)
anvilogic_reconcile_app = typer.Typer(
    no_args_is_help=True,
    help="Reconcile normalized Anvilogic coverage with AttackIQ scenarios.",
    pretty_exceptions_show_locals=False,
)
reconcile_app.add_typer(anvilogic_reconcile_app, name="anvilogic")


def _uuid(value: str, label: str) -> str:
    try:
        uuid.UUID(value)
    except ValueError as exc:
        raise typer.BadParameter(f"{label} must be a UUID.") from exc
    return value


@anvilogic_reconcile_app.command("plan")
def plan_anvilogic_reconciliation(
    anvilogic_export: Annotated[
        Path,
        typer.Option(
            "--anvilogic-export",
            exists=True,
            readable=True,
            help="Normalized threat_scenarios.jsonl from anvilogic-cli.",
        ),
    ],
    scenarios_export: Annotated[
        Path,
        typer.Option(
            "--scenarios-export",
            exists=True,
            readable=True,
            help="Complete AttackIQ scenarios JSON export.",
        ),
    ],
    blank_template_id: Annotated[
        str,
        typer.Option(
            "--blank-template-id",
            help="Assessment-template UUID that apply must verify has zero tests.",
        ),
    ],
    outdir: Annotated[
        Path,
        typer.Option("--outdir", help="New or empty private plan directory."),
    ],
    allow_partial: Annotated[
        bool,
        typer.Option(
            "--allow-partial",
            help="Allow unresolved stages to remain as empty or partially populated tests.",
        ),
    ] = False,
) -> None:
    template_id = _uuid(blank_template_id.strip(), "--blank-template-id")
    try:
        source = load_anvilogic_export(anvilogic_export)
        scenarios = load_attackiq_export(scenarios_export)
        result = build_reconciliation(
            source,
            scenarios,
            blank_template_id=template_id,
            allow_partial=allow_partial,
        )
        manifest = write_reconciliation(
            outdir,
            result,
            anvilogic_export=anvilogic_export,
            attackiq_export=scenarios_export,
        )
    except (OSError, ReconciliationError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    counts = manifest["counts"]
    console.print(
        "[green]Plan complete:[/green] "
        f"{counts['executable_assessments']} executable, "
        f"{counts['deferred_assessments']} deferred, and "
        f"{counts['daybreak_work_items']} Daybreak work item(s) in {outdir}."
    )


@anvilogic_reconcile_app.command("apply")
def apply_anvilogic_reconciliation(
    ctx: typer.Context,
    plan: Annotated[
        Path,
        typer.Option("--plan", exists=True, readable=True, help="Generated apply_plan.json."),
    ],
    apply: Annotated[
        bool,
        typer.Option("--apply", help="Create or resume the planned assessments and tests."),
    ] = False,
    insecure: Annotated[
        bool,
        typer.Option("--insecure", help="Disable TLS verification for apply requests."),
    ] = False,
    timeout: Annotated[
        float | None,
        typer.Option("--timeout", help="Request timeout in seconds."),
    ] = None,
) -> None:
    try:
        payload = load_apply_plan(plan)
    except ApplyPlanError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    if not apply:
        typer.echo(
            json.dumps(
                {
                    "apply_required": True,
                    "assessment_count": len(payload["assessments"]),
                    "deferred_count": len(payload["deferred_scenario_ids"]),
                    "plan": str(plan),
                    "prohibited_actions": payload["prohibited_actions"],
                    "sent": False,
                },
                indent=2,
                sort_keys=True,
            )
        )
        return
    try:
        effective_timeout = validate_timeout(timeout) if timeout is not None else None
        config = load_config_or_exit()
        base_url = resolve_base_url(config, None)
        if warn_if_insecure_base_url(base_url) or insecure or not config.verify_tls:
            console.print("[yellow]Warning: request transport is not fully verified.[/yellow]")
        context = ServiceContext(
            config=config,
            base_url=base_url,
            auth=build_auth_context(config, preferred_scheme="auto"),
            spec=SpecIndex.from_file(ctx.obj["spec_path"]),
        )
        state_name = payload.get("state_file")
        if state_name != "applied_state.json":
            raise ApplyPlanError("Apply plan state filename is invalid.")
        state_path = plan.parent / state_name
        state = apply_reconciliation_plan(
            payload,
            plan_path=plan,
            state_path=state_path,
            backend=AttackIQApplyBackend(
                context,
                insecure=insecure,
                timeout=effective_timeout,
            ),
        )
    except (ApplyPlanError, ConfigError, OSError, ValueError, httpx.HTTPError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    console.print(
        "[green]Apply complete:[/green] "
        f"{state['counts']['applied_assessments']} assessment(s), "
        f"{state['counts']['applied_tests']} test(s); state written to {state_path}."
    )


__all__ = [
    "anvilogic_reconcile_app",
    "apply_anvilogic_reconciliation",
    "plan_anvilogic_reconciliation",
    "reconcile_app",
]
