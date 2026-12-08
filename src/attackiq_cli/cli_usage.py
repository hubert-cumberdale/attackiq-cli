"""Automatic command help for missing inputs, scoped to the AttackIQ app."""

from __future__ import annotations

from typing import Any, NoReturn

import click
import typer
from click.exceptions import NoArgsIsHelpError
from typer.core import TyperCommand, TyperGroup


class MissingInput(click.UsageError):
    """A conditional command requirement was not supplied."""


def _show_missing_input(error: click.UsageError, fallback: click.Context) -> NoReturn:
    ctx = error.ctx or fallback
    if isinstance(error, NoArgsIsHelpError):
        # Typer's rich formatter prints during get_help(); plain Click returns text.
        if error.message:
            click.echo(error.message, err=True, color=ctx.color)
        message = "Missing command."
    else:
        missing = isinstance(error, MissingInput | click.MissingParameter)
        if isinstance(error, click.BadOptionUsage):
            # Click also uses this type for values attached to boolean flags.
            # Identify value-taking options from metadata, never from error text.
            missing = any(
                isinstance(param, click.Option)
                and not param.is_flag
                and param.nargs > 0
                and error.option_name in param.opts + param.secondary_opts
                for param in ctx.command.get_params(ctx)
            )
        if not missing:
            raise error
        help_text = ctx.get_help()
        if help_text:
            click.echo(help_text, err=True, color=ctx.color)
        message = error.format_message()
    click.echo(f"Error: {message}", err=True)
    raise click.exceptions.Exit(2)


class _UsageParsing(click.Command):
    def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
        try:
            return super().parse_args(ctx, args)
        except click.UsageError as error:
            _show_missing_input(error, ctx)


class UsageCommand(_UsageParsing, TyperCommand):
    """Retain the leaf context when Click reports a missing option value."""


class UsageGroup(_UsageParsing, TyperGroup):
    """Handle parsing and conditional missing inputs through the root group."""

    def invoke(self, ctx: click.Context) -> Any:
        try:
            if not ctx._protected_args and not self.invoke_without_command:
                raise MissingInput("Missing command.", ctx=ctx)
            return super().invoke(ctx)
        except click.UsageError as error:
            _show_missing_input(error, ctx)


def configure_usage(app: typer.Typer) -> None:
    """Configure every registered group, including nested command families."""
    app.info.cls = UsageGroup
    app.info.no_args_is_help = True
    for command in app.registered_commands:
        command.cls = UsageCommand
    for group in app.registered_groups:
        group.cls = UsageGroup
        group.no_args_is_help = True
        if group.typer_instance is not None:
            configure_usage(group.typer_instance)
