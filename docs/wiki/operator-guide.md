# Operator Guide

Start with the [quickstart](getting-started.md) for installation and first commands.
This reference follows the current source checkout; some command families are newer
than the supported production-ready release, `v0.1.27`. For development installation,
see [Contributing](https://github.com/hubert-cumberdale/attackiq-cli/blob/main/CONTRIBUTING.md#development-setup).
The quickstart examples are verified against `v0.1.27`. Consult the
[state reference](../STATE.md#release-status) for release selection and check your
installed command's `--help` before using a workflow from this reference.

## Safe use and file destinations

Read-only tenant commands still retrieve private data. Replace illustrative IDs and
paths before running examples, and keep exports, backups, plans, generated scenarios,
and join outputs in private directories outside Git. Use `umask 077` on Linux/macOS
and access-controlled folders on Windows. See the
[production operator runbook](../PRODUCTION_OPERATOR_RUNBOOK.md) for retention and approval rules.

Require explicit workflow approval before tenant writes, execution, uploads, or apply
steps. First-class mutation commands default to dry-run, but generic `call` sends the
resolved operation unless `--dry-run` is supplied. Local file writes also need an
appropriate private destination. Keep TLS verification enabled and credentials out
of logs, shell history, and shared evidence.

## Discover API operations

Spec discovery reads the bundled OpenAPI schema locally and requires no tenant access.
Filter by tag, search operation names, or inspect one operation's parameters:

```bash
attackiq spec list --tag AEV --limit 10 --offset 0
attackiq spec search scenario --fields operation_id,method,path --limit 5 --offset 5
attackiq spec show v1_scenarios_list
```

The bundled schema is `src/attackiq_cli/openapi.yaml`. A schema override takes effect
on the next CLI invocation; no code regeneration is required.

## Help and incomplete commands

Every command supports `--help` (exit code 0). Use explicit help with the supported
`v0.1.27` release. The automatic-help behavior below is unreleased and applies only
to the current source checkout. In that development checkout, empty command
groups and commands missing required arguments, options, option values, or conditional inputs
automatically show the affected command's full help followed by a missing-input error (exit
code 2). For example, `attackiq build test`, `attackiq scenarios show`, and
`attackiq assessments create --name Example` show help for that group or command.

Conditional inputs include scenario selections, assessment targets, join-mode inputs, credentials
for `auth set`, CSV destinations where required, and OpenAPI-required `call` parameters or request
bodies. These checks run before requests or output writes. `call --interactive` still prompts for
required request inputs. Commands with valid defaults, such as `attackiq spec list`, still run.
Invalid supplied values and API or configuration errors keep their existing handling.

## Shell autocomplete
Install shell completion for your current shell:

```bash
attackiq --install-completion
```

Preview completion script output:

```bash
attackiq --show-completion
ATTACKIQ_COMPLETION_SHELL=bash attackiq --show-completion
```

## Configuration

- Base URL: set via `ATTACKIQ_BASE_URL` env var or `attackiq config set --base-url https://example.attackiq.com`.
- Tokens:
  - Save an Account Token with `attackiq auth set --account-token "<account-token>"`.
  - Save a JWT with `attackiq auth set --jwt "<jwt>"`.
  - Overrides: `ATTACKIQ_ACCOUNT_TOKEN` or `ATTACKIQ_JWT` env vars.
- Inspect config: `attackiq config show` to view the effective settings.
- Clear saved tokens: `attackiq auth clear` removes stored credentials (env vars remain in effect).
- Defaults: `attackiq config set` supports `--timeout`, `--verify-tls/--no-verify-tls`,
  `--log-json/--no-log-json`, and `--log-level`.
- TLS: On by default. Use `--insecure` only for an explicitly approved lab test on commands that expose it.
- Logging: `attackiq config set --log-json --log-level INFO` for structured output.
- Validate: `attackiq config validate` checks effective config and warns on risky settings.
- Verbose: `attackiq call ... --verbose` enables detailed request logs (redacted).
- Spec override: `attackiq --spec-path /path/to/openapi.yaml` or `ATTACKIQ_OPENAPI_PATH`.

### Schema compatibility checks

Unreleased development uses the adopted provider schema. See
[supported and unavailable workflows](../API_SCHEMA_ADOPTION.md#supported-and-unavailable-workflows)
before using retained flags or metadata export commands.

Unreleased development rejects duplicate operation IDs when loading a schema. Asset list/detail
and blueprint list wrappers also check the expected operation ID, GET path, and required path
parameters before making requests. These checks apply to the asset CLI, service/TUI reads, and
Platform API asset paths. A missing blueprint operation produces a local unsupported-schema error.
Malformed path-parameter names also produce this controlled error without exposing their values.

If a command produces `Unsupported API schema`, select an independently verified compatible schema
with `--spec-path` or use a supported workflow. Clearing an override does not restore capabilities
absent from the adopted bundle. Asset detail checks either reviewed detail ID against its exact
route; it cannot use the collection route. Undeclared filters and blueprint inputs fail locally,
including false-valued filters and no-network previews.

Example:

```bash
attackiq config validate
```
Example output:

```text
Warnings:
- No auth token configured (Account Token or JWT).
Config OK
```

Config is stored in a platform-appropriate user config directory (overridable via
`ATTACKIQ_CONFIG_DIR`). File permissions are tightened where supported. Saved tokens
are stored locally; use them only when workstation policy permits. Environment
variables override saved settings. `auth clear` does not clear environment tokens.

Use quoted placeholders when configuring saved settings:

```bash
attackiq config set --base-url "https://<tenant-host>"
attackiq auth set --account-token "<account-token>"
attackiq config validate
```

See [authentication](authentication.md) for Account Token and JWT instructions.
`config validate` is a local configuration check, not a tenant connectivity test.

### Schema cache freshness

Unreleased development checks the selected schema's content hash on each load. A changed file
invalidates the index even when its size and timestamp stay the same. Legacy, incompatible, or
corrupt disk caches are rebuilt from the readable source; a missing or invalid source file reports
an error rather than using an old cached index. A format version also invalidates obsolete caches.

`ATTACKIQ_SPEC_CACHE_DIR` selects the persistent cache directory. True-like
`ATTACKIQ_SPEC_CACHE_DISABLE` values (`1`, `true`, `yes`, `on`, case-insensitive) disable disk
cache reads/writes; identical source content can still reuse an in-process index. YAML examples
that cannot be represented losslessly in JSON remain loadable and can use the memory cache.
Status diagnostics keep the existing `file`, `disk-cache`, and `memory` source labels.

These freshness checks do not establish API compatibility or adopt a candidate schema. See
[T4 preparation status](../API_SPEC_COMPATIBILITY_REVIEW.md#t4-preparation-status).

## Exporting responses

- If `--output-format` is omitted, response bodies are written only when `--output` is set.
- Use `--output-format pretty-json|raw|csv` to print to stdout or control file formatting.
- CSV output requires a JSON array of objects.
- Maintainer deep dive: [Call Flow](../CALL_FLOW.md).

`attackiq call` flags (selected):

- `--param/-p`, `--header/-H`, and `--cookie` accept `key=value` pairs.
- `--dry-run` previews the request without sending it and redacts auth headers.
- Path, query, body, and form values appear in dry-run output as supplied; do not include secrets
  in those fields when capturing or sharing a preview.
- `--interactive` to prompt for missing parameters or request bodies.
- `--body` or `--body-file` sends JSON; `--form` and `--form-file` send form or multipart
  payloads. JSON body options and form options are mutually exclusive.
- `--auth-scheme auto|account-token|jwt|none` to override auth resolution.
- `--base-url`, `--timeout`, `--insecure`, `--log-json/--no-log-json`, and `--log-level` for
  per-call overrides.

Example:

```bash
attackiq call v1_scenarios_list --param page=1 --param page_size=20 --output scenarios.json
attackiq call v1_scenarios_list --param page=1 --param page_size=20 --output-format pretty-json
attackiq call v1_scenarios_list --param page=1 --param page_size=20 --output-format csv --output scenarios.csv
```

## Exporting datasets
Use the export subcommands to pull common datasets to CSV or JSON.
Maintainer deep dive: [Export Flow](../EXPORT_FLOW.md).

Dataset exports traverse pages within the requested scope; `--page-size` controls each request's
size, not the total record count. For a bounded export, use a list command with explicit `--page`
and `--page-size` plus `--output`. Keep all destinations outside Git.

Unreleased shared JSON pagination follows validated numbered/cursor continuations, preserves
filters and duplicate updated rows, and fails on unsafe links, repeated positions, malformed pages,
or the 10,000-request safety limit. An explicit `--max-pages` bound on assessment exports returns
the requested subset. Results summary CLI/TUI views still expose numbered pages and report an
unsupported-view error if the response requires cursor navigation. A successful bounded export
does not certify all history or a stable snapshot. See the
[pagination and backoff rules](../API_PAGINATION_COMPATIBILITY.md) for details.

Common export options: `--output`, `--format`, `--page-size`, `--timeout`, `--insecure`.

Template export options:

- `--include-empty` (CSV only).
- `--scenario-details`, `--scenario-details-lenient/--scenario-details-strict`.
- `--scenario-details-retries`, `--scenario-concurrency` (`>= 1`).

Assessment export filters:

- `--max-pages`, `--asset-group-id`, `--blueprint-id`.
- `--name`.
- `--has-default-schedule/--no-has-default-schedule`, `--report-instance-type`.
- `--use-scenario-alert-rules/--no-use-scenario-alert-rules`, `--version`, `--zones-ordering`.

Examples:

```bash
attackiq export templates --output assessment_templates.csv
attackiq export templates --output assessment_templates.json --format json --scenario-details
attackiq export scenarios --output scenarios.csv
attackiq export assessments --output assessments.json --format json
attackiq export assessments --output assessments.csv --execution-strategy 1 --search "credential"
```

Notes:

- `attackiq tags list --page N` returns one explicit page (`N`) and does not auto-paginate.
- Export command `--page-size` values must be `>= 1`.

## Anvilogic coverage reconciliation

Planning is offline and uses exact ATT&CK technique/sub-technique plus canonical platform matches.
This repository owns the reconciliation command and artifact contract; the central platform team
owns end-to-end sequencing, compatible refs, approvals, recovery, and acceptance in its private
security-platform handbook.

```bash
attackiq reconcile anvilogic plan \
  --anvilogic-export <run-root>/anvilogic/threat_scenarios.jsonl \
  --scenarios-export <run-root>/attackiq/scenarios.json \
  --blank-template-id <zero-test-template-uuid> \
  --allow-partial \
  --outdir <run-root>/plan

attackiq reconcile anvilogic apply --plan <run-root>/plan/apply_plan.json
attackiq reconcile anvilogic apply --plan <run-root>/plan/apply_plan.json --apply
```

The planner writes private crosswalk, coverage, assessment, apply, manifest, and sanitized
Daybreak work-item artifacts. Apply verifies a zero-test template, creates exactly named stage
tests, records provenance, and resumes by adding only missing scenario memberships. It never sets
targets or schedules, runs assessments, or automatically uploads custom scenarios. See the
[Anvilogic reconciliation command reference](../ANVILOGIC_RECONCILIATION.md).

## Scenario commands

- `attackiq scenarios list --search "credential" --output-format json`
- `attackiq scenarios list --modified-after 2026-05-21T00:00:00Z`
- `attackiq scenarios show <scenario-id>`
- `attackiq scenarios tag <scenario-id> --tag CVE-2024-21762` previews an idempotent tag
  attachment.
- `attackiq scenarios tag <scenario-id> --tag CVE-2024-21762 --apply` resolves the tag and creates
  the relationship only when it is absent.
- `attackiq scenarios upload scenario.zip` previews the captured custom scenario upload request.
- `attackiq scenarios upload scenario.zip --apply` uploads a Scenario Wizard package through the
  out-of-spec `/v1/scenario_templates` endpoint captured from the UI.

Notes:

- `scenarios list` uses the current `modified_after` API filter; `--last-updated` remains a
  compatibility alias.
- `scenarios upload` posts multipart form-data using field `zip_file`.
- Tag attachment and uploads are dry-run by default; pass `--apply` to perform the mutation.
- `tags create` uses the tenant-observed `/v1/tags` create endpoint, which is not present in the
  bundled OpenAPI schema; dry-run remains offline and apply requires normal authenticated change
  control.
- `tags create` can resolve a non-empty existing tag set by name only when that set already has a
  tag visible through `/v1/tags`; use a tag-set UUID for an empty set.

## Tag commands

List and inspect tags, or search with table output (the search default):

```bash
attackiq tags list --search "detection" --page 1 --page-size 5
attackiq tags list --search "detection" --output-format csv --output tags.csv
attackiq tags show <tag-id>
attackiq tags search "detection" --limit 10
```

Tag creation is dry-run by default. With separately approved `--apply`, it
idempotently reuses an exact existing tag:

```bash
attackiq tags create "Microsoft Exchange" --tag-set Vendor
attackiq tags create CVE-2024-21762 --tag-set CVE --apply
```

The endpoint and tag-set resolution limits are described in
[scenario commands](#scenario-commands).

## Scenario Wizard commands

Use the [Wizard reference](../SCENARIO_WIZARD_LOCAL_CREATE.md) for prerequisites, trusted bundle
preparation, supported sources, validation rules, and local apply steps. Start with inspection and
preview commands:

```bash
attackiq scenario-wizard runtime inspect --zip /path/to/scenario-wizard-0.0.3.zip
attackiq scenario-wizard runtime validate --bundle /path/to/runtime-bundle --wizard-version 0.0.3
attackiq scenario-wizard create --dry-run --config scenario_configuration.json --output /path/to/private/generated-scenarios --runtime-bundle /path/to/runtime-bundle
attackiq scenario-wizard package --dry-run --scenario /path/to/private/generated-scenarios/example
```

Replace the illustrative paths. Preparation, creation, and packaging default to dry-run and write
only with `--apply`. Create/package execute supplied runtime code; validation does not establish
its trustworthiness. Use Python 3.12 for the runtime, keep caches and output outside Git, and follow
the [course handoff](../playbooks/scenario-development/packaging.md) for archive inspection and
separate lab validation. Inspection suppresses sensitive package configuration contents/checksums.

The [current campaign workspace](https://github.com/hubert-cumberdale/attackiq-cli/blob/main/custom-scenarios/current-threat-actors/README.md) builds 28
benign surrogate scenarios across three assessments. It provides reviewed upload and metadata
workflows with closed default gates; native prevention and detection validation require separately
verified targets, tenants, telemetry, and approval.
Campaign tag recovery previews missing pairs and applies them sequentially through `scenarios tag`,
with terminal evidence for earlier bulk requests and a private pending-operation ledger.

## Catalog commands

- `attackiq catalog validate --path catalog`
- `attackiq catalog list --path catalog --provider aws --technique T1550`
- `attackiq catalog list --path catalog --output-format csv --output catalog.csv`
- `attackiq catalog coverage --path catalog`
- `attackiq catalog coverage --path catalog --include-techniques`

Notes:

- Catalog commands are read-only and perform no network calls.
- The default catalog path is `catalog`.
- Catalog records are normalized into the shared contract concepts documented in
  [Catalog Contract](../CATALOG_CONTRACT.md).

## Template commands

- `attackiq templates list --search "credential" --output-format json`
- `attackiq templates show <template-id>`
- `attackiq templates tests --template-id <template-id>`
- `attackiq templates tests --template-id <template-id> --output-format csv --output template-tests.csv`

Notes:

- `templates list` supports `--page`, `--page-size`, `--search`, `--template-name`,
  `--project-name`, `--category`, `--assessment-type`, `--behavior`, `--output-format`,
  `--output`, `--insecure`, and `--timeout`.
- `templates tests` supports `--page`, `--page-size`, `--template-id`/`--project-template-id`,
  `--output-format`, `--output`, `--insecure`, and `--timeout`.
- CSV output requires `--output`.

## Assets commands

- `attackiq assets list --search "agent" --output-format json`
- `attackiq assets list --hostname "agent-host" --activity-type DEVICE`
- `attackiq assets list --deployment-state-id 2 --asset-group <asset-group-id> --output-format csv --output scenarios.csv`
- `attackiq assets show <asset-id>`

Notes:

- `assets list` supports `--page`, `--page-size`, `--search`, `--hostname`, `--ipv4-address`,
  `--ipv6-address`, `--deployment-state-id`, `--asset-group`, `--activity-type`, `--ordering`,
  `--deepsurface-last-seen-in-host-analysis-at`, `--deepsurface-sync-state`, and
  `--deepsurface-sync-state-changed-at`.
- CSV output requires `--output`.

## Asset Group commands

- `attackiq asset-groups list --search "Linux" --output-format json`
- `attackiq asset-groups list --company-id <company-id> --output-format csv --output asset-groups.csv`
- `attackiq asset-groups show <asset-group-id>`

Notes:

- `asset-groups list` supports `--page`, `--page-size`, `--search`, `--id`/`--asset-group-id`,
  `--name`, `--description`, `--company`, `--company-id`, `--user`, `--user-id`, `--created`,
  `--created-after`, `--modified`, and `--ordering`.
- CSV output requires `--output`.

## Blueprint commands

- `attackiq blueprints list --search "Default" --output-format json`
- `attackiq blueprints list --output-format csv --output blueprints.csv`

Notes:

- `blueprints list` supports `--page`, `--page-size`, `--search`, `--output-format`,
  `--output`, `--insecure`, and `--timeout`.
- CSV output requires `--output`.

## Integration commands

- `attackiq integrations list --status ACTIVE --output-format json`
- `attackiq integrations list --display-name "Sentinel" --output-format csv --output integrations.csv`

Notes:

- `integrations list` supports `--page`, `--page-size`, `--alert-correlation-plan`,
  `--company-connector-manager-setup`, `--company-connector-manager-setup-id`,
  `--description`, `--display-name`, `--implemented-mixins`, `--is-deleted true|false`,
  `--mode`, `--mttd-timezone`, `--status`, `--ordering`, `--output-format`, `--output`,
  `--insecure`, and `--timeout`.
- JSON and CSV output use a summary record shape that omits connector `configuration` and
  `additional_configuration_options`; use `attackiq call v1_company_connectors_list` only when an
  approved workflow explicitly needs the raw payload.
- CSV output requires `--output`.

## Source Type commands

- `attackiq source-types list --company-id <company-id> --connector-id <connector-id>`
- `attackiq source-types list --company-id <company-id> --connector-id <connector-id> --output-format csv --output source-types.csv`

Notes:

- `source-types list` supports required `--company-id` and `--connector-id` UUIDs plus `--page`,
  `--page-size`, `--object-fingerprint`, `--unassigned-for`, `--output-format`, `--output`,
  `--insecure`, and `--timeout`.
- JSON and CSV output use a summary record shape and do not include connector configuration.
- CSV output requires `--output`.

## Assessment Schedule commands

- `attackiq assessment-schedules list --output assessment-schedules.json`
- `attackiq assessment-schedules list --output-format csv --output assessment-schedules.csv`

Notes:

- `assessment-schedules list` supports `--output-format`, `--output`, `--insecure`, and
  `--timeout`.
- The bundled schema endpoint is unpaginated; output uses a summary record shape with project name,
  project template name, schedule version, crontab fields, timezone, and schedule-present status.
- The command does not set, clear, enable, disable, create, update, or delete schedules.
- CSV output requires `--output`.

## EDR Scan Schedule commands

- `attackiq edr-scan-schedules list --enabled true --output edr-scan-schedules.json`
- `attackiq edr-scan-schedules list --schedule-type WEEKLY --output-format csv --output edr-scan-schedules.csv`

Notes:

- `edr-scan-schedules list` supports `--page`, `--page-size`, `--data-source`, `--enabled`,
  `--schedule-type`, `--targeted`, `--output-format`, `--output`, `--insecure`, and `--timeout`.
- JSON and CSV output use a summary record shape that omits raw `target_asset_ids` and derives
  target scope through `targeted` and `target_asset_count`.
- The command does not retrieve schedule detail, fetch run history, create, update, delete, enable,
  disable, or apply schedules.
- CSV output requires `--output`.

## Unified Mitigation commands

Unreleased development only; this command is outside the immutable `v1.1.0` candidate contract.
It inventories unified mitigations without assuming every record is a detection rule.

```bash
attackiq unified-mitigations list --page 1 --page-size 5
attackiq unified-mitigations list --is-active false --include-inactive true
attackiq unified-mitigations list --source-type custom --stage test --severity high
```

The command fetches exactly one page, defaulting to page 1 with size 50. Page must be positive,
and page size must be 1-200. It never follows `next` links. The API excludes inactive records and
records with empty rule content by default; use `--include-inactive true` and
`--include-empty-content true` to include them. `--is-active false` requires
`--include-inactive true`. Boolean options accept `true` or `false`.

Source categories are `ava`, `custom`, `integration`, and `repository`; severities are `critical`,
`high`, `medium`, and `low`; stages are `dev`, `prod`, `staging`, and `test`. Filters are normalized
to lowercase. `--timeout` and explicit `--insecure` follow the shared HTTP client settings.

JSON (stdout by default) and CSV (`--output-format csv`, requiring `--output`) contain only `id`,
`name`, `source_type`, `severity`, `stage`, `is_active`, and `modified`. Optional absent values
become JSON null or empty CSV cells; active state remains a JSON boolean. Empty JSON pages are
`[]`; empty CSV pages contain the header. Missing/invalid names, malformed included fields,
oversized pages, and malformed response envelopes fail before output writes.

Names are private tenant text. The shared projection trims surrounding whitespace, rejects control
characters, Unicode format controls, and surrogate characters, prefixes names starting with
`=`, `+`, `-`, or `@` with an apostrophe, and then truncates to 200 characters. This applies to
both JSON and CSV. It does not detect arbitrary secrets embedded in names. Keep output private,
save files outside Git, and follow your organization's retention policy.

Rule content, notes, free-form source metadata, related projects/results, URLs, configuration,
and unknown fields are omitted. The command provides no raw output, all-pages option, related
counts, detail lookup, import, mutation, or apply mode. A page is not a complete tenant inventory.
See the [review and fixture evidence](../DETECTION_RULE_WRAPPER_REVIEW.md#implementation-follow-up-2026-11-25).

## Backup commands

- `attackiq backup configs --output-dir /tmp/aiq-config-backup-20260521T120000Z --tenant-alias tenant-a`
- `attackiq backup configs --output-dir /tmp/aiq-config-backup-20260521T120000Z --include integrations,source-types --max-pages 5`
- `attackiq backup configs --include observable-field-mappings --endpoint-catalog docs/CONFIGURATION_BACKUP_ENDPOINT_CATALOG.example.json --output-dir /tmp/aiq-observable-field-mappings-backup`

Notes:

- `backup configs` defaults to `integrations,source-types,detection-rules`.
- Artifacts and `manifest.json` are written to an output directory outside git with redaction
  enabled; there is no raw-response option.
- Optional endpoint-catalog domains such as `observable-field-mappings` require both `--include`
  and `--endpoint-catalog`; they are not default domains and do not have first-class CLI wrappers.
- Use `--endpoint-catalog` only for sanitized, reviewed discovered endpoints. Write-like and
  unsupported catalog entries are rejected.
- Maintainer/operator runbook: [Configuration Backup Runbook](../CONFIGURATION_BACKUP_RUNBOOK.md).

## Results commands

- `attackiq results list --mode summaries`
- `attackiq results list --mode phases --search "credential" --output-format json`
- `attackiq results list --mode logs --page 2 --page-size 50`
- `attackiq results phases --result-summary-id <result-summary-id>`
- `attackiq results logs --scenario-job-id <scenario-job-id> --output-format csv --output logs.csv`

Notes:

- Results commands are read-only and fetch one explicit page at a time.
- `results list --mode summaries` uses the assessment-results summaries endpoint and supports
  `--tag-id`.
- `results list --mode phases|logs` supports `--search`.
- `results phases` and `results logs` require exactly one of `--result-summary-id` or
  `--scenario-job-id`.
- CSV output requires `--output`.

## Validation Results Commands

- `attackiq validation-results list --days 7 --output-format json`
- `attackiq validation-results by-asset --project-ids <assessment-id>`
- `attackiq validation-results asset-executions <asset-id> --tag-ids <tag-id>`
- `attackiq validation-results scenario-executions <scenario-id> --output-format csv --output validation.csv`

Notes:

- Validation results commands are read-only.
- `list` and `by-asset` fetch one explicit page at a time with `--page` and `--page-size`.
- Shared filters are `--days`, `--project-ids`, `--scope-id`, and `--tag-ids`.
- CSV output requires `--output`.

## Assessments and tests commands

The CLI includes first-class `assessments` and `tests` groups for list/detail and mutation flows.
Mutation commands are dry-run by default; pass `--apply` to execute the network request.

Assessments:

- `attackiq assessments list --search "credential" --output-format json`
- `attackiq assessments list --id-in <assessment-id> --tag-id <tag-id>`
- `attackiq assessments show <assessment-id>`
- `attackiq assessments create --name "My Assessment" --scenario-id <scenario-uuid> [--scenario-id <scenario-uuid>] [--apply]`
- `attackiq assessments create-from-template --template-id <template-id> --name "My Assessment" [--blueprint-id <blueprint-id>] [--apply]`
- `attackiq assessments update-defaults <assessment-id> --asset-id <asset-uuid> [--asset-id <asset-uuid>] [--asset-group-id <asset-group-uuid>] [--apply]`
- `attackiq assessments run <assessment-id> [--apply]`

Assessment list notes:

- `assessments list` supports `--id`/`--id-in`, `--tag-id`, and repeatable or comma-separated
  `--tag-ids` in addition to the existing list filters.

Tests:

- `attackiq tests list --name "API Test" --output-format json`
- `attackiq tests show <test-id>`
- `attackiq tests create --assessment-id <assessment-id> --name "API Test" [--apply]`
- `attackiq tests add-scenarios <test-id> --scenario-id <scenario-uuid> [--scenario-id <scenario-uuid>] [--apply]`
- `attackiq tests get-status <test-id> [--apply]`

Notes:

- `assessments create` and `tests add-scenarios` also support `--scenario-ids-file <path>` with
  UUIDs (one per line or comma-separated).
- Dry-run output is consistent across mutation commands: call-plan JSON with
  `operation_id`, `path_params`, `query_params`, and `json_body` when the request has a body.

Known-safe dry-run examples (omit `--apply`):

```bash
attackiq assessments create --name "My Assessment" --scenario-id 00000000-0000-0000-0000-000000000000
attackiq assessments create-from-template --template-id d09d29ba-eed8-4212-bff2-4d1ee11ed80c --name "Template Assessment"
attackiq assessments update-defaults ef900dfe-1bb9-475d-944a-07ffaeb26ad4 --asset-id b77596ec-e4bf-418f-ae33-520555a6105a
attackiq assessments run ef900dfe-1bb9-475d-944a-07ffaeb26ad4
attackiq tests create --assessment-id ef900dfe-1bb9-475d-944a-07ffaeb26ad4 --name "API Test"
attackiq tests add-scenarios 03fef867-3227-4d47-a858-90f9ad8cf217 --scenario-id 00000000-0000-0000-0000-000000000000
attackiq tests get-status 03fef867-3227-4d47-a858-90f9ad8cf217
```

## Build payloads locally

`build` writes JSON payloads without contacting AttackIQ. The following examples
use illustrative UUIDs; replace them and choose private file destinations before
using the payloads. Generic calls below explicitly use `--dry-run`:

```bash
attackiq build assessment from-template \
  --template-id d09d29ba-eed8-4212-bff2-4d1ee11ed80c \
  --name "Test Assessment" \
  --blueprint-id ee15c9ab-2dbc-4d3f-9b86-35c00d0d1796 \
  --output create_assessment.json
attackiq call v1_assessments_project_from_template_create \
  --body-file create_assessment.json --dry-run

attackiq build test create \
  --assessment-id ef900dfe-1bb9-475d-944a-07ffaeb26ad4 \
  --name "API Test" --output create_test.json
attackiq call v1_tests_create --body-file create_test.json --dry-run

attackiq build test add-scenarios 03fef867-3227-4d47-a858-90f9ad8cf217 \
  --scenario-id 00000000-0000-0000-0000-000000000000 \
  --output add_scenarios.json
attackiq call v1_tests_bulk_add_scenarios_create \
  --param id=03fef867-3227-4d47-a858-90f9ad8cf217 \
  --body-file add_scenarios.json --dry-run
```

See [assessment workflows](attackiq-assessment-workflows.md) for the approved
transition from payload planning to tenant changes.

## TUI
Launch the read-only TUI with:

```bash
attackiq tui
```

Common options:

```bash
attackiq tui --page-size 50 --search "credential" --tag "windows"
attackiq tui --filter-debounce 0.25
```

The browser is read-only against AttackIQ. Export shortcuts write to `exports/`
under the working directory; launch from a private directory outside the repository
when exporting. Call-plan previews remain in memory and have no apply or export path.

Keybindings (TUI):

- `Ctrl+K` command palette
- `?` / `h` toggle keybinding help
- `Esc` dismiss overlays
- `[` previous tab
- `]` next tab
- `n` next page
- `p` previous page
- `r` refresh
- `e` export current workflow view as JSON
- `c` export current workflow view as CSV
- `Tab` focus next
- `q` quit
- `Enter` apply filters (also applied automatically on change)

Notes:

- Landing / Status, Scenarios, Assessments, Tests, Assets, Results, and Settings tabs are active.
- The command palette groups context-aware commands, supports keyword/alias search, and
  reports feedback. Its global `Clear all TUI caches` action manually invalidates caches.
- Status diagnostics show auth/base-URL sources, spec cache status/source, runtime source
  precedence, and cache-entry totals. Settings shows per-domain and aggregate cache counts.
- List/detail requests are cached across scenarios, results, assessments, tests, assets, and
  templates. Refresh clears the active tab's cache before reloading.
- `ATTACKIQ_TUI_CACHE_MAX` bounds each cache (default `128` entries).
  `ATTACKIQ_TUI_CACHE_TTL` sets an optional TTL in seconds (disabled by default).
  Expired entries are removed before diagnostics report cache statistics.
- Detail panes show staged load status; scenario detail includes Parameters and Relationships.
- Scenarios/results panes show structured-filter key maps with copyable examples.
- On the Scenarios tab, `Ctrl+K` -> `Preview new assessment request` accepts or prefills a
  scenario UUID, accepts additional comma-separated scenario UUIDs, requires an assessment name,
  and renders the local request body without sending or exporting it.
- On the Assessments tab, `Ctrl+K` -> `Preview assessment run request` opens a local call-plan
  preview. It accepts or prefills an assessment UUID, sends no request, and does not export the
  preview.
- On the Assessments tab, `Ctrl+K` -> `Preview assessment from template request` requires a
  template UUID and assessment name, accepts an optional blueprint UUID, and renders the local
  request body without sending or exporting it.
- On the Assessments tab, `Ctrl+K` -> `Preview new test request` accepts or prefills an assessment
  UUID, requires a test name, and renders the local request body without sending or exporting it.
- On the Assessments tab, `Ctrl+K` -> `Preview assessment default targets request` accepts or
  prefills an assessment UUID and requires at least one comma-separated asset or asset-group UUID
  list. It renders locally without sending or exporting the request.
- On the Tests tab, `Ctrl+K` -> `Preview test status request` opens a local call-plan preview. It
  accepts or prefills a test UUID, sends no request, and does not export the preview.
- On the Tests tab, `Ctrl+K` -> `Preview test scenario assignment request` accepts or prefills a
  test UUID plus comma-separated scenario UUIDs, then renders a bounded local request body without
  sending or exporting it.
- Results includes view modes (Summaries/Phases/Logs) via the view selector.
- Workflow tab state (filters/page/selection/view mode) persists across tab switches for Scenarios, Assessments, Tests, Assets, Results, and Settings.
- Maintainer deep dive: [TUI runtime and cache flow](../TUI_FLOW.md).
- Structured filter examples:
  - Scenarios: `sort=name dir=asc`
  - Results summaries: `sort=scenario dir=asc outcome=pass`
  - Results grouped views: `source=scenario_job_id key=job-`

## Joining datasets
Use the deterministic joiner to combine AttackIQ exports (assessments + scenarios) with a GitLab issues CSV.
The `attackiq join` command supports two modes:

- `datasets` (default): deterministic CSV joins and manifest creation.
- `det-pipeline`: staged normalization/reconciliation/recommendation/patch-planning pipeline.

See [Joiner](../JOINER.md) for the full workflow, outputs, and join semantics.

Example:

```bash
attackiq join datasets \
  --assessments assessments.csv \
  --scenarios scenarios.csv \
  --issues gitlab_issues.csv \
  --outdir joined \
  --timestamp 2026-01-26T00:00:00Z

attackiq join det-pipeline \
  --issues gitlab_issues.csv \
  --scenarios scenarios.csv \
  --outdir joined \
  --project-id 12345
```

Notes:

- `det-pipeline` requires `--issues`, `--scenarios`, `--outdir`, and `--project-id` even in dry-run.
- `--dry-run/--no-dry-run`, `--apply`, and recommendation/patch-plan flags are det-pipeline-only controls.

Module entrypoints:

```bash
python -m attackiq_cli.joiner.cli join \
  --assessments assessments.csv \
  --scenarios scenarios.csv \
  --issues gitlab_issues.csv \
  --outdir joined \
  --timestamp 2026-01-26T00:00:00Z

# Compatibility alias
python -m aiq_cli.joiner.cli join \
  --assessments assessments.csv \
  --scenarios scenarios.csv \
  --issues gitlab_issues.csv \
  --outdir joined
```

Key outputs:

- `assessment_scenario.csv`, `issue_scenario.csv`, `assessment_scenario_issue.csv`
- `issues_unmapped.csv`, `manifest.json`

## Security Practices

- Authorization headers are injected only at request time and are never echoed to stdout.
- Verbose and dry-run output redacts headers that include tokens, JWTs, or API keys.
- TLS verification is enabled by default; `--insecure` is an explicit per-command opt-out for
  networked flows that expose it.
- Timeouts and minimal request logging help avoid secret leakage.
- Retries use exponential backoff for transient failures (timeouts/5xx/429) on safe methods.
- Request body validation is a lightweight client-side preflight (types, required fields,
  selected formats, string length/pattern, numeric bounds, and common collection limits);
  complex API-side validation remains server-authoritative.
- CI and local release gates run `python3 scripts/check_secret_scan.py` with the explicit
  `security/secret-scan-allowlist.json` allowlist. Findings report only path, line, and rule label.

