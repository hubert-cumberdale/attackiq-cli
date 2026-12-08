# Architecture Overview

## Purpose
The AttackIQ CLI provides a secure, schema-driven command line interface to the AttackIQ API.
It loads a bundled OpenAPI schema, validates parameters, and executes API requests with
safe defaults (timeouts, TLS verification, redacted logging).
The CLI defines capabilities, then abstractions. The TUI consumes those abstractions and
adds UI affordances while keeping endpoint interaction in shared services.

## System Context
- Users invoke `attackiq` commands locally.
- The CLI reads configuration and tokens from disk/env.
- Requests are sent to the AttackIQ API over HTTP(S).
- http:// base URLs are permitted when configured; TLS/insecure mode is surfaced in runtime diagnostics.
- The joiner consumes exported CSVs (AttackIQ + GitLab) and produces deterministic CSV outputs.

```mermaid
flowchart TD
    User[User CLI invocation] --> CLI[src/attackiq_cli/cli.py + cli_*.py + __main__.py]
    CLI --> Services[src/attackiq_cli/services.py]
    Services --> Config[src/attackiq_cli/config.py]
    Services --> Spec[src/attackiq_cli/spec.py + src/attackiq_cli/openapi.yaml]
    Services --> Client[src/attackiq_cli/client.py]
    Client --> API[AttackIQ API]
    Config --> Services
    Spec --> Services
    CLI --> Exporter[src/attackiq_cli/exporter.py]
    CLI --> Reconcile[anvilogic_reconcile.py + anvilogic_apply.py]
    Reconcile --> Output
    Reconcile --> Services
    TUI --> Exporter
    Exporter --> Output[CSV/JSON files]
    TUI[TUI (tui.py)] --> Services
    Joiner[Joiner (joiner/*)] --> Output
    CLI --> Output
    Client --> Logging[logging_utils.py]
```

## Major Components
- CLI app wiring: `src/attackiq_cli/cli.py`, `src/attackiq_cli/__main__.py`
- CLI command families: focused `src/attackiq_cli/cli_*.py` modules
- TUI entrypoint and helpers: `src/attackiq_cli/tui.py`,
  `src/attackiq_cli/tui_app.py`, `src/attackiq_cli/tui_assessments.py`,
  `src/attackiq_cli/tui_assets.py`, `src/attackiq_cli/tui_provider.py`,
  `src/attackiq_cli/tui_provider_state.py`,
  `src/attackiq_cli/tui_display.py`, `src/attackiq_cli/tui_domains.py`,
  `src/attackiq_cli/tui_exports.py`,
  `src/attackiq_cli/tui_filters.py`, `src/attackiq_cli/tui_record_lists.py`,
  `src/attackiq_cli/tui_record_text.py`, `src/attackiq_cli/tui_results.py`,
  `src/attackiq_cli/tui_tasks.py`, `src/attackiq_cli/tui_scenarios.py`,
  `src/attackiq_cli/tui_settings.py`,
  `src/attackiq_cli/tui_styles.py`, `src/attackiq_cli/tui_tests.py`, and
  `src/attackiq_cli/tui_widgets.py`
- Configuration: `src/attackiq_cli/config.py`
- OpenAPI parsing: `src/attackiq_cli/spec.py` and bundled `src/attackiq_cli/openapi.yaml`
- API client + pagination: `src/attackiq_cli/client.py`
- JSON pagination state and continuation validation: `src/attackiq_cli/pagination.py`
- Export workflows: `src/attackiq_cli/exporter.py`
- Joiner workflows: `src/attackiq_cli/joiner/*` (deterministic CSV joins)
- Service layer: `src/attackiq_cli/services.py`
- Logging utilities: `src/attackiq_cli/logging_utils.py`
- Utilities: `src/attackiq_cli/utils.py`
- Compatibility alias package: `src/aiq_cli/*` (backwards-compatible module path)

## Module Responsibilities
- `src/attackiq_cli/cli.py`: top-level Typer app assembly, global callback/version/completion
  behavior, command registration, and compatibility imports for previously monolithic command
  symbols.
- `src/attackiq_cli/cli_call.py`: generic `attackiq call` command parsing, OpenAPI request
  validation, dry-run previews, response formatting, and ad hoc request execution.
- `src/attackiq_cli/cli_export.py`: `export` Typer command family, pagination orchestration,
  export option validation, optional scenario enrichment, and JSON/CSV output handling.
- `src/attackiq_cli/cli_scenarios.py`: `scenarios` Typer command family, list/show/tag/upload
  option validation, backend selection, dry-run/apply tag attachment, package upload redaction,
  and JSON/CSV output handling.
- `src/attackiq_cli/cli_tags.py`: `tags` Typer command family, read-only list/show/search output,
  and dry-run/apply idempotent tag creation.
- `src/attackiq_cli/cli_assessments.py`: `assessments` Typer command family, read-only
  list/detail output handling, dry-run/apply assessment mutations, and assessment defaults
  orchestration.
- `src/attackiq_cli/cli_tests.py`: `tests` Typer command family, read-only list/detail output
  handling, dry-run/apply test mutations, and test status orchestration.
- `src/attackiq_cli/cli_join.py`: top-level `join` command option validation and dispatch into
  dataset and DET pipeline joiner workflows.
- `src/attackiq_cli/cli_tui.py`: top-level `tui` command option validation and launch handoff to
  the Textual app.
- `src/attackiq_cli/cli_backup.py`: read-only `backup configs` Typer command family for redacted
  tenant configuration capture and manifest/artifact status output.
- `src/attackiq_cli/cli_build.py`: no-network `build` Typer command family for generating
  assessment/test request payloads and suggested `attackiq call` commands.
- `src/attackiq_cli/cli_config.py`: `config` and `auth` Typer command family for local
  configuration display, validation, save, token storage, and secret masking.
- `src/attackiq_cli/cli_catalog.py`: local read-only `catalog` Typer command family for BAS
  catalog validation, normalized listing, and coverage summaries.
- `src/attackiq_cli/cli_platform_api.py`: experimental read-only `platform-api parity` Typer
  command family for comparing native and Platform API scenario/asset list IDs.
- `src/attackiq_cli/cli_scenario_wizard.py`: local `scenario-wizard` Typer command family for
  runtime inspect/validate/prepare and create/package dry-run/apply UX over Scenario Wizard
  helpers.
- `src/attackiq_cli/cli_spec.py`: read-only `spec` Typer command family for listing, searching,
  and showing bundled OpenAPI operations.
- `src/attackiq_cli/__main__.py`: CLI entrypoint wiring and version output.
- `src/attackiq_cli/tui.py`: TUI launch orchestration and compatibility imports for extracted TUI
  symbols.
- `src/attackiq_cli/cli_reconcile.py`: offline `reconcile anvilogic plan` orchestration and the
  explicit apply gate for the generated mutation plan.
- `src/attackiq_cli/anvilogic_reconcile.py`: normalized-input validation, exact ATT&CK/platform
  matching, assessment/test planning, sanitized Daybreak packets, private artifacts, and hashes.
- `src/attackiq_cli/anvilogic_apply.py`: zero-test template verification, exact-name collision
  checks, provenance state, live membership inspection, and idempotent missing-only additions.
- `src/attackiq_cli/tui_app.py`: Textual app shell, tab orchestration, command-palette dispatch,
  cache/status actions, paging/export routing, help, and focus controls.
- `src/attackiq_cli/tui_provider.py`: read-only service fetching, bounded in-session caches,
  cache statistics and clearing, workspace resolution, and compatibility imports for runtime state
  symbols.
- `src/attackiq_cli/tui_provider_state.py`: TUI runtime state model and pure auth, base URL, spec
  cache, environment-label, and workspace-display derivation.
- `src/attackiq_cli/tui_assessments.py`: Assessments tab state, async loading, rendering,
  filtering, paging, detail, export actions, and view-state restoration.
- `src/attackiq_cli/tui_assets.py`: Assets tab state, async loading, rendering, filtering, paging,
  detail, export actions, and view-state restoration.
- `src/attackiq_cli/tui_display.py`: pure TUI shortcut text, command-palette matching/group hints,
  and runtime error formatting.
- `src/attackiq_cli/tui_domains.py`: read-only TUI domain-controller metadata for tab switching,
  command palette availability, focus prefixes, and filter-help text.
- `src/attackiq_cli/tui_exports.py`: shared TUI timestamped export path construction and JSON/CSV
  file writing helpers used by list tabs.
- `src/attackiq_cli/tui_filters.py`: pure TUI structured-filter parsing, typed filter coercion,
  and sort-field resolution helpers shared by tabs.
- `src/attackiq_cli/tui_record_lists.py`: pure TUI result grouping, list filtering, and
  scenario/assessment/test/asset/settings/results sort helpers.
- `src/attackiq_cli/tui_record_text.py`: pure TUI record ID extraction, fallback labels, and
  scenario/assessment/test/asset detail text builders.
- `src/attackiq_cli/tui_results.py`: Results tab models, state, async loading, view-mode grouping,
  rendering, filtering, paging, detail, export actions, and view-state restoration.
- `src/attackiq_cli/tui_scenarios.py`: Scenarios tab state, async loading, rendering, filtering,
  paging, detail, export actions, and view-state restoration.
- `src/attackiq_cli/tui_settings.py`: Settings tab state, rendering, filtering, export actions,
  and record/detail builders for runtime/config/cache diagnostics.
- `src/attackiq_cli/tui_tasks.py`: TUI task lifecycle and blocking executor handoff helpers for
  cancellation, task replacement, debounced filter reload scheduling, and tab background work.
- `src/attackiq_cli/tui_tests.py`: Tests tab state, async loading, rendering, filtering, paging,
  detail, export actions, and view-state restoration.
- `src/attackiq_cli/tui_styles.py`: shared Textual stylesheet for the TUI app shell, overlays,
  panes, filters, footer, and results status display.
- `src/attackiq_cli/tui_widgets.py`: shared TUI header/banner/filter/list/detail/status widgets
  and placeholder workflow tab shell.
- `src/attackiq_cli/config.py`: load/save config, env overrides, validation helpers.
- `src/attackiq_cli/spec.py`: parse OpenAPI, construct `Operation` objects, parameter lookup, and
  content/version-based schema caching. The hashed source snapshot is also the parsed snapshot;
  disk payload checksums detect accidental corruption before reuse. Indexed query/body/response
  metadata supports local unsupported-workflow checks; asset detail bindings are route-checked.
  See [schema adoption](API_SCHEMA_ADOPTION.md) for current capability limits.
- `src/attackiq_cli/client.py`: HTTP client, schema-input preflight, auth header selection,
  safe-method retries, and pagination helpers.
- `src/attackiq_cli/exporter.py`: export routines and formatting for datasets.
- `src/attackiq_cli/service_core.py`, `src/attackiq_cli/services.py`, and focused
  `src/attackiq_cli/services_*.py` modules: shared orchestration for config/spec/client usage,
  domain query builders, summary records, and read-only fetch helpers across CLI and TUI.
- `src/attackiq_cli/services_assessment_tests.py`: assessment and test filter normalization,
  summary records, read-only list/detail helpers, and TUI page fetch helpers.
- `src/attackiq_cli/services_tags.py`: tag filter/summary helpers, bounded tag resolution,
  idempotent tag creation, and scenario-tag relationship creation.
- `src/attackiq_cli/services_mutations.py`: assessment/test apply-mode service calls, synthetic
  operation builders for out-of-spec endpoints, and mutation response normalization.
- `src/attackiq_cli/mutation_plans.py`: pure assessment/test mutation call-plan builders shared by
  CLI dry-runs and TUI previews.
- `src/attackiq_cli/tui_mutation_preview.py`: read-only TUI mutation preview model and redaction
  helpers for in-memory call-plan rendering without client or apply hooks.
- `src/attackiq_cli/tui_preview.py`: local new-assessment, assessment-from-template,
  assessment-default targets, assessment-run, new-test, test-scenario assignment, and test-status
  request-preview validation, shared rendering, and Textual modal controls over the shared dry-run
  call-plan and redaction adapter.
- `src/attackiq_cli/services_assets.py`: asset filter normalization, summary records, native and
  Platform API read-only list helpers, and TUI page/detail fetch helpers.
- `src/attackiq_cli/services_asset_groups.py`: asset-group filter normalization, summary records,
  read-only list pagination, and detail fetch helpers for `v1_asset_groups_*`.
- `src/attackiq_cli/services_blueprints.py`: blueprint filter normalization, summary records, and
  read-only list fetch helper for `v1_blueprints_list`.
- `src/attackiq_cli/services_integrations.py`: integration connector filter normalization,
  configuration-safe summary records, and read-only list fetch helper for
  `v1_company_connectors_list`.
- `src/attackiq_cli/services_results.py`: results mode query selection, validation-result filters,
  read-only result list fetches, validation-result fetches, and phase result/log join helpers.
- `src/attackiq_cli/services_scenarios.py`: scenario filter normalization, summary records,
  read-only native and Platform API list behavior, detail fetches, and health checks.
- `src/attackiq_cli/services_templates.py`: assessment-template and template-test filter
  normalization, summary records, TUI page/detail helpers, and read-only list fetch helpers.
- `src/attackiq_cli/backup_artifacts.py`: redacted backup payload handling, artifact JSON writing,
  endpoint-catalog redaction classification checks, and file permission tightening.
- `src/attackiq_cli/backup_fetchers.py`: configuration-backup domain fetchers, endpoint-catalog
  read-only fetch execution, pagination validation, and source-type request derivation.
- `src/attackiq_cli/scenario_wizard.py`: Scenario Wizard image-tar prepare planning/apply
  orchestration and compatibility exports for focused create, image, package, process,
  bundle-runtime, and validation modules.
- `src/attackiq_cli/scenario_wizard_create.py`: Scenario Wizard create dry-run planning, isolated
  fixture-backed apply execution, temporary configuration transport, runtime dependency setup, and
  generated-file result collection.
- `src/attackiq_cli/scenario_wizard_image.py`: Scenario Wizard image-tar runtime inspection,
  bounded layer spooling, Docker whiteout/index handling, selected-file materialization, safe path
  normalization, sensitive-file exclusion, and requirements credential filtering.
- `src/attackiq_cli/scenario_wizard_package.py`: Scenario Wizard package dry-run planning,
  fixture-backed apply execution, runtime site-package linking, dependency copying, and package
  result collection.
- `src/attackiq_cli/scenario_wizard_process.py`: allowlisted local subprocess environment
  construction and redacted subprocess output capture shared by Scenario Wizard create/package
  workflows.
- `src/attackiq_cli/scenario_wizard_runtime.py`: Scenario Wizard cache resolution, wrapper ZIP
  inspection with sensitive-file suppression, runtime-bundle validation summaries, bundle-copy
  dry-run planning, and bundle-copy apply behavior.
- `src/attackiq_cli/joiner/det_pipeline.py`: deterministic DET stages A-E, artifact writing,
  dry-run/apply report orchestration, and compatibility exports for apply executors.
- `src/attackiq_cli/joiner/det_pipeline_apply.py`: GitLab retry/client behavior plus apply-gated
  GitLab issue updates and AttackIQ assessment creation.
- `src/attackiq_cli/joiner/*`: remaining deterministic join helpers for AttackIQ exports and
  GitLab issues CSVs.
- `src/attackiq_cli/logging_utils.py`: structured logging helpers (text/JSON).
- `src/attackiq_cli/utils.py`: shared helpers for formatting and I/O.

## Key Data Structures
- `Operation` (from `spec.py`): normalized OpenAPI operation with path, method, parameters.
- `AuthContext` (from `client.py`): token storage and auth scheme selection.
- `AttackIQClient` (from `client.py`): request sender with safe-method retries and logging.
- `ScenarioFilters` (from `services.py`): normalized scenario list filters shared by CLI/TUI.
- Export rows (dicts): normalized records used for CSV/JSON output.

## Request and Pagination Flow
```mermaid
sequenceDiagram
    participant User
    participant CLI as CLI (Typer)
    participant Spec as Spec Loader
    participant Client as AttackIQClient
    participant API as AttackIQ API
    participant Export as Exporter

    User->>CLI: run command
    CLI->>Spec: resolve Operation
    CLI->>Client: send request
    Client->>API: HTTP(S) request
    API-->>Client: response (page)
    alt has next page (CLI exports)
        Client->>API: request next page
        API-->>Client: response (page)
    end
    CLI->>Export: format/export results
    Export-->>User: file or stdout
```

## Data Flow (Typical Request)
1. User runs a CLI command (Typer entrypoint).
2. CLI loads config and OpenAPI spec.
3. CLI resolves an `Operation` and validates inputs.
4. `AttackIQClient` builds headers and sends request via httpx.
5. Response is validated/serialized and written to stdout or file.

## Security and Reliability Defaults
- TLS verification is enabled by default; `--insecure` is explicit.
- Explicit request timeouts are required.
- Retries apply only to transient failures (timeouts/5xx/429).
- Authorization headers are redacted in logs.

## Configuration and Auth
- Config is persisted in a user config directory with env overrides.
- Auth tokens are stored locally or read from env vars.
- `AuthContext` selects the correct scheme per operation.

Unreleased shared JSON pagination uses `PaginationState` to validate continuation origins, paths,
filters, and page/cursor bounds while `AttackIQClient` retains request ownership. It honors bounded
429 Retry-After waits and disables automatic replay for async-export opt-in. Numbered result
summary views reject cursor responses. See [pagination compatibility](API_PAGINATION_COMPATIBILITY.md)
for consumer boundaries, completeness limits, and release documentation dependencies.

## Pagination
- List endpoints accept `page` and `page_size`; CLI export flows use `paginate_results` to iterate.
- TUI list/detail views fetch one page at a time and track `next` flags for paging.

## Logging
- `setup_logging` supports text or JSON formats.
- Structured logs include event names and redacted fields.

## Error Handling
- Validation errors raise `typer.BadParameter` to provide user-friendly CLI messages.
- HTTP errors raise `httpx.HTTPStatusError` and are surfaced with status codes.
- Retry logic applies to safe methods only (`GET`/`HEAD`/`OPTIONS`) for transient failures
  (timeouts/5xx/429).
- Configuration errors are surfaced early during CLI argument parsing.

## Scaling Considerations
- Use pagination (`page`/`page_size`) for list endpoints to avoid large responses.
- Prefer streaming export outputs instead of loading all results in memory.
- Respect API rate limits; rely on backoff/retries for transient failures on safe methods.

## Non-Goals
- Full SDK generation or codegen beyond the bundled OpenAPI schema.
- Automatic schema evolution without explicit updates to `openapi.yaml`.
- Handling arbitrary API retries beyond transient failure classes.

## Testing Strategy
- Unit tests live in `tests/` and focus on client behavior, spec parsing, and exporters.
- CLI behavior is validated through targeted tests and utilities.

## Extension Points
- Add new commands in focused `src/attackiq_cli/cli_*.py` modules when they fit an existing
  command family; keep `src/attackiq_cli/cli.py` for app registration, global options, and
  compatibility imports.
- Add export helpers in `src/attackiq_cli/exporter.py`.
- Extend spec parsing in `src/attackiq_cli/spec.py` as schema needs grow.
- Add CLI abstractions in `src/attackiq_cli/services.py` for reuse by the TUI.

## Focused Deep Dives
- `attackiq call` runtime and validation contract: `docs/CALL_FLOW.md`.
- TUI runtime/state/cache/palette contract: `docs/TUI_FLOW.md`.
- TUI dry-run preview guardrail: `docs/TUI_DRY_RUN_PREVIEW_DESIGN.md`.
- Export and pagination contract: `docs/EXPORT_FLOW.md`.
- Joiner + DET pipeline contract: `docs/JOINER_FLOW.md`.
- Anvilogic coverage planning, apply, and Daybreak review boundary:
  `docs/ANVILOGIC_RECONCILIATION.md`.
- Contract sources and verification scripts: `docs/contracts/*.yaml`,
  `scripts/render_deep_dives.py`, `scripts/verify_deep_dives.py`.
