# AttackIQ CLI

Candidate v0.2.0 Beta has different supported workflows and its own acceptance roster.
See [candidate upgrade and readiness guidance](docs/RELEASE_V0_2_0.md).
The production installation examples below remain pinned to v0.1.27.

[![CI](https://github.com/hubert-cumberdale/attackiq-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/hubert-cumberdale/attackiq-cli/actions/workflows/ci.yml)

AttackIQ CLI helps you work with the AttackIQ API from a terminal. Use it to
find content, inspect your tenant, and save data for analysis. It includes a
bundled API schema for local operation discovery and parameter validation.

- Browse AttackIQ scenarios, templates, and available API operations.
- Inspect assets, assessments, tests, and result summaries.
- Export data as JSON or CSV for reporting and other tools.

Unreleased development adds stricter backup catalog validation, reliable pagination and failure
handling, pagination scope in manifests, atomic JSON file publication, and safer request logs. See the
[configuration backup runbook](docs/CONFIGURATION_BACKUP_RUNBOOK.md) and
[current state](docs/STATE.md) for details and release boundaries.
If scenario-driven assessment creation returns 403, follow the
[template-based workaround](docs/wiki/attackiq-assessment-workflows.md#scenario-driven-creation-compatibility).
Unreleased development also adds `attackiq unified-mitigations list` for one page of private
inventory summaries; see [options and output rules](docs/wiki/operator-guide.md#unified-mitigation-commands).
Unreleased development also checks asset and blueprint operation bindings before requests and
rejects duplicate schema operation IDs. Schema caches refresh by source content, including
same-size replacements that retain timestamps. For incompatible schema overrides, follow the
[schema compatibility guidance](docs/wiki/operator-guide.md#schema-compatibility-checks).
Unreleased JSON pagination follows validated cursor continuations and honors bounded 429 waits;
export safety checks also cover repeated query values. See the
[paging limits and completeness rules](docs/API_PAGINATION_COMPATIBILITY.md).
Unreleased development adopts the supplied provider schema with 222 operations. Asset/blueprint
inventories, undeclared filters and blueprint inputs (including form/file fields), metadata CSV
exports, and reconciliation apply now report explicit unsupported-contract errors. Asset detail
reads use the documented detail
binding. See the [adoption behavior and compatible overrides](docs/API_SCHEMA_ADOPTION.md).

## Install

You need Python 3.10+ and Git. The current production-ready release is
**v0.1.27** (Beta), as declared in the [state reference](docs/STATE.md#release-status).
The immutable `v1.1.0` candidate remains non-GA; its version and package classifier do not
supersede that release decision. The live site also describes unreleased development behavior.
Use the tagged public release so the package and dependency constraints match.

On Linux or macOS, open a terminal and run:

```bash
git clone https://github.com/hubert-cumberdale/attackiq-cli.git
cd attackiq-cli
git checkout v0.1.27
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints.txt --upgrade pip
python -m pip install -c constraints.txt .
attackiq --version
```

The version command should print:

```text
attackiq-cli version 0.1.27
```

Keep this environment active when running the examples below.
This installation includes the CLI and terminal browser.

For PowerShell, follow the [Windows installation instructions](docs/wiki/getting-started.md#windows-powershell).
For enterprise package installation, use the [production operator runbook](docs/PRODUCTION_OPERATOR_RUNBOOK.md#install).

## Connect to AttackIQ

Use your tenant's API base URL and an Account Token provided through your
organization's approved process. Replace both quoted placeholders below.
Keep credentials in your session or approved secret manager.

```bash
export ATTACKIQ_BASE_URL="https://<tenant-host>"
export ATTACKIQ_ACCOUNT_TOKEN="<account-token>"
attackiq config validate
```

`config validate` checks local settings; it does not contact AttackIQ or prove
that a token has access. Check for `Config OK` and resolve any warnings before
using tenant commands.

Keep TLS verification enabled. Do not commit tokens, captured sessions,
or tenant data, or include credentials in shared terminal output.

For another authentication method, see [JWT configuration](docs/wiki/authentication.md#configure-jwt).
For saved workstation settings, see [persisted configuration](docs/wiki/operator-guide.md#configuration).

## Try a task

The following examples use local discovery or read-only AttackIQ requests.
Each tenant list requests page 1 with at most five records.
The CSV example also creates a local directory and writes a local file.

### Explore available API operations

List five operations from the bundled schema. This works without credentials
or a connection to AttackIQ.

```bash
attackiq spec list --limit 5
```

To learn which parameters an operation accepts, use the
[operation discovery examples](docs/wiki/operator-guide.md#discover-api-operations).

### Find scenarios

Search for scenarios related to credentials and inspect the first five matches.
Change the search text to suit your task.

```bash
attackiq scenarios list --search "credential" --page 1 --page-size 5
```

Use an ID from the response with `attackiq scenarios show` to inspect details;
see the [scenario command examples](docs/wiki/operator-guide.md#scenario-commands).

### Inspect assets

Read the first five assets to see what inventory is available in your tenant.

```bash
attackiq assets list --page 1 --page-size 5
```

See [asset filters and details](docs/wiki/operator-guide.md#assets-commands)
when you need a specific host or asset group.

### Review result summaries

Read the first five assessment result summaries without starting an assessment.

```bash
attackiq results list --mode summaries --page 1 --page-size 5
```

For phase results, logs, or validation results, follow the
[result command examples](docs/wiki/operator-guide.md#results-commands).

### Export five assets to CSV

Fetch the same asset page again and save up to five assets as CSV.
This writes `assets.csv` in a new private directory under your home directory,
outside the repository. The inventory can change between requests.

```bash
umask 077
export_dir="$(mktemp -d "$HOME/attackiq-exports.XXXXXX")"
attackiq assets list --page 1 --page-size 5 \
  --output-format csv --output "$export_dir/assets.csv"
```

Keep exported tenant data private and follow your organization's retention policy.
For larger datasets and pagination, see [exporting datasets](docs/wiki/operator-guide.md#exporting-datasets).

## Optional terminal browser

Launch the terminal browser after configuring your connection:

```bash
attackiq tui
```

The TUI is read-only against AttackIQ and lets you browse scenarios,
assessments, tests, assets, and results. Press `?` for help and `q` to quit.
Its export shortcuts write local files; run it from a private directory outside
the repository if you use them.

See [TUI controls and filters](docs/wiki/operator-guide.md#tui) for more options.

## Help and further reading

Use explicit command help to find arguments and options:

```bash
attackiq --help
attackiq scenarios list --help
attackiq assets list --help
```

Continue with the guide that matches your task:

- [Live documentation](https://hubert-cumberdale.github.io/attackiq-cli/):
  searchable guides and the scenario development course.
- [Operator guide](docs/wiki/operator-guide.md): command families, output rules,
  configuration, shell completion, and TUI controls.
- [Assessment workflows](docs/wiki/attackiq-assessment-workflows.md): build payloads,
  preview changes, create assessments and tests, and review apply steps.
- [Scenario upload](docs/playbooks/scenario-upload.md) and
  [Scenario Wizard](docs/SCENARIO_WIZARD_LOCAL_CREATE.md): prepare custom content.
- [Interactive scenario development](docs/playbooks/scenario-development/index.md):
  worked Python examples, exercises, testing, and package handoff.
- [Anvilogic reconciliation](docs/ANVILOGIC_RECONCILIATION.md) and
  [dataset joining](docs/JOINER.md): coverage planning and cross-tool data workflows.
- [Production operator runbook](docs/PRODUCTION_OPERATOR_RUNBOOK.md): approved
  workflows, private evidence handling, and enterprise installation.
- [Collaborator playbook](docs/COLLABORATOR_PLAYBOOK.md): repository workflow, pytest, Ruff,
  mypy, and CI troubleshooting. See [contributing](CONTRIBUTING.md) for specialist guidance
  and the [security policy](SECURITY.md).

Assessment creation, execution, uploads, and reconciliation apply require explicit
workflow approval. Review their guides and dry-run plans before using `--apply`.
Generic `attackiq call` can also send writes; use `--dry-run` to preview a request.
