# Getting Started

Candidate v0.2.0 Beta has different supported workflows and its own acceptance roster.
See [candidate upgrade and readiness guidance](../RELEASE_V0_2_0.md).
The production installation examples below remain pinned to v0.1.27.

## Install the supported release

Use Python 3.10+ and Git. The current production-ready release is `v0.1.27`,
according to the [state reference](../STATE.md#release-status). Install the public
release with its matching constraints, without development extras. The immutable `v1.1.0`
candidate is non-GA. Guides on the live site may also describe unreleased commands; check your
installed command's `--help` before proceeding beyond this quickstart.

### Linux and macOS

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

### Windows PowerShell

Use PowerShell with Python 3.10+ available through the Python launcher:

```powershell
git clone https://github.com/hubert-cumberdale/attackiq-cli.git
Set-Location attackiq-cli
git checkout v0.1.27
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c constraints.txt --upgrade pip
.\.venv\Scripts\python.exe -m pip install -c constraints.txt .
.\.venv\Scripts\attackiq.exe --version
```

These commands call the virtual environment directly, so activation is optional.
For the commands below, use `.\.venv\Scripts\attackiq.exe` in place of `attackiq`
if the environment is not active. If your workstation permits script activation,
run `.\.venv\Scripts\Activate.ps1` to use `attackiq` directly.

Both installation paths should report `attackiq-cli version 0.1.27`.
For enterprise package installation, use the
[production operator runbook](../PRODUCTION_OPERATOR_RUNBOOK.md#install).
For source development, follow the separate
[development installation](https://github.com/hubert-cumberdale/attackiq-cli/blob/main/CONTRIBUTING.md#development-setup).

## Configure

Replace the quoted placeholders with your tenant's API base URL and Account Token.
Prefer session environment variables or an approved secret manager.

On Linux/macOS:

```bash
export ATTACKIQ_BASE_URL="https://<tenant-host>"
export ATTACKIQ_ACCOUNT_TOKEN="<account-token>"
attackiq config validate
```

On Windows PowerShell:

```powershell
$env:ATTACKIQ_BASE_URL="https://<tenant-host>"
$env:ATTACKIQ_ACCOUNT_TOKEN="<account-token>"
.\.venv\Scripts\attackiq.exe config validate
```

`config validate` checks local settings without contacting the tenant. Resolve
warnings before proceeding; `Config OK` does not prove that credentials work.
Keep TLS verification enabled and never commit or share credentials.

For JWT authentication, see [authentication](authentication.md#configure-jwt).
For saved settings, see [operator configuration](operator-guide.md#configuration).

## First commands

Spec discovery is local. The tenant examples below are read-only and explicitly
request page 1 with at most five records:

```bash
attackiq spec list --limit 5
attackiq scenarios list --search "credential" --page 1 --page-size 5
attackiq assets list --page 1 --page-size 5
attackiq results list --mode summaries --page 1 --page-size 5
```

Use `attackiq --help` or a command's `--help` for its supported options.
Explore more examples, private CSV export rules, completion, and the optional
read-only `attackiq tui` browser in the [operator guide](operator-guide.md).
Exports write local files; keep tenant data in private directories outside Git
and follow your organization's retention policy.

## Task and production guides

- [Assessment workflows](attackiq-assessment-workflows.md): payloads, previews, and apply steps.
- [Production operator runbook](../PRODUCTION_OPERATOR_RUNBOOK.md): review before tenant use.
- [Configuration backup runbook](../CONFIGURATION_BACKUP_RUNBOOK.md): review before backups.
- [Public release and enterprise delivery](../PUBLIC_RELEASE.md): package and promotion guidance.

Require explicit workflow approval for tenant writes, execution, uploads, and
reconciliation apply. Review dry-run plans before using `--apply`; generic `call`
requires `--dry-run` to preview an operation without sending it.
