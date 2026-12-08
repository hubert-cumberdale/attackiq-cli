# Production Operator Runbook

Candidate v0.2.0 Beta has different supported workflows and its own acceptance roster.
See [candidate upgrade and readiness guidance](RELEASE_V0_2_0.md).
The production installation examples below remain pinned to v0.1.27.

This runbook is for named operators using `attackiq-cli` in production. The current
production-ready release line is `v0.1.27` for standard documented CLI workflows. Continue to use
normal change-control and require workflow-specific approval for destructive, high-volume,
custom-scenario, or apply-mode production activity.

Lab-only health gates are not part of the production roster.

The `v1.1.0` Gate 5 rollout was deferred on 2026-09-02 before it began. The historical readiness
record remains in `docs/GA_GATE_5_READINESS_CHECKLIST.md`; it does not authorize tenant activity or
start a rollout clock.

## Install

Use a clean virtual environment from a release checkout so `constraints.txt` and package metadata
come from the same tag:

```bash
git clone https://github.com/hubert-cumberdale/attackiq-cli.git
cd attackiq-cli
git checkout v0.1.27
python -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints.txt --upgrade pip
python -m pip install -c constraints.txt .
attackiq --version
```

Expected version output:

```text
attackiq-cli version 0.1.27
```

If using an existing checkout:

```bash
git fetch --tags origin
git checkout v0.1.27
python -m pip install -c constraints.txt --upgrade pip
python -m pip install -c constraints.txt .
attackiq --version
```

Do not select the current release by sorting all tags. The historical `v1.0.0` tag is retained as
historical/non-production context; use the release line documented in `docs/STATE.md`.

### Install From Enterprise Package Repository

Before upload and after download, verify the package artifact directory, including
`constraints.txt`, checksums, promotion manifest, dependency integrity, SBOM, and package
provenance, from a release checkout:

```bash
release_package_dir="<package-dir-outside-git>"
python3 scripts/verify_enterprise_package.py "$release_package_dir" --require-constraints
python3 scripts/build_artifactory_promotion_evidence.py \
  "$release_package_dir" \
  --artifactory-url https://artifactory.example.com/artifactory \
  --repository-path api/pypi/attackiq-cli-local \
  --output "$release_package_dir/ARTIFACTORY_PROMOTION_EVIDENCE.json"
python3 scripts/build_signing_attestation_evidence.py \
  "$release_package_dir" \
  --signing-profile enterprise-release \
  --output "$release_package_dir/SIGNING_ATTESTATION_EVIDENCE.json"
python3 scripts/verify_enterprise_evidence.py \
  "$release_package_dir" \
  --require-artifactory \
  --require-signing
```

Keep generated Artifactory and signing evidence in the enterprise release record if it includes
internal repository coordinates or signing profile names; do not commit it to this repository. The
evidence verifier checks local evidence consistency and the standardized external
signing/attestation/trust-root field groups; enterprise signing trust-root verification remains
operator-owned.

When direct Artifactory access is unavailable, complete the public-safe evidence record in
`docs/NO_ARTIFACTORY_RELEASE_EVIDENCE_TEMPLATE.md` for package build, package verification,
credential-free Artifactory/signing evidence generation, enterprise evidence verification, and the
local wheelhouse install simulation. Store any filled template with private paths, operator names,
change-ticket IDs, or trust-root identifiers in the approved enterprise release system, not in git.
`docs/RELEASE_AUDIT_WRAPPER_EVALUATION.md` explains why the current release line uses this explicit
template path rather than a repository-owned executing wrapper.

After package download, complete `docs/POST_DOWNLOAD_PACKAGE_EVIDENCE_CHECKLIST.md` to cross-check
package artifacts, signatures, attestations, trust-root verification, and install smoke evidence
against one external release record.

If your organization has promoted the release wheel to Artifactory or another approved enterprise
package repository, install from that package index with the `constraints.txt` promoted with the
enterprise package or an approved internal constraints record:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints.txt --upgrade pip
python -m pip install -c constraints.txt \
  --index-url <artifactory-python-index-url> \
  attackiq-cli==0.1.27
attackiq --version
attackiq config validate
```

Do not commit package-index credentials, pip config files, `.netrc` files, downloaded wheels, or
enterprise package directories.
Keep registry authentication in the approved enterprise secret manager or user-level package
configuration outside this repository.

Use least-privilege package credentials: scope them to the approved package repository/path, grant
only upload plus read-back verification rights for promotion operators, and keep delete,
administration, and cross-repository promotion rights out of release tokens. Signing and attestation
verification must use the enterprise-approved trust root, with the trust-root identifier and
verified subject digests recorded against the standardized external evidence fields in the
enterprise release system.

## Configure

Prefer environment variables for production sessions:

```bash
export ATTACKIQ_BASE_URL="https://<tenant-host>"
export ATTACKIQ_ACCOUNT_TOKEN="<redacted>"
# or:
export ATTACKIQ_JWT="<redacted>"
attackiq config validate
```

`attackiq config validate` should report `Config OK` and no unexpected TLS or auth warnings.

Saved credentials are supported when local workstation policy allows them:

```bash
attackiq config set --base-url "https://<tenant-host>"
attackiq auth set --account-token "<redacted>"
attackiq config validate
```

Keep TLS verification enabled. Use `--insecure` only for an approved lab exception, never as a
routine production setting.

## Live Smoke Harness

After installation and configuration, operators can run the scripted low-risk smoke workflow. It
requires an explicit opt-in so it cannot contact a tenant by accident:

```bash
.venv/bin/python scripts/live_smoke.py --dry-run
ATTACKIQ_LIVE_SMOKE=1 .venv/bin/python scripts/live_smoke.py \
  --output-dir /tmp/aiq-cli-live-smoke-20260514
```

The harness runs `config validate`, local spec discovery, bounded read-only list checks, and
mutation call-plan generation with fake UUIDs. It does not run `--apply` commands and does not
include lab-only health gates. On success it prints only pass/fail summaries and
aggregate counts. On failure it redacts token-like values and URLs before printing captured CLI
output. Live execution refuses page sizes above 5 and, before launching any command, fails unless
the effective base URL uses `https://` and persisted configuration has TLS verification enabled.
The plan-only `--dry-run` skips this preflight and remains offline.

The `--output-dir` contains raw tenant inventory responses and dry-run call plans. Keep it outside
git, restrict retention to the approved evidence window, and record only redacted summaries in
issues, PRs, and handoffs.

## Approved Standard Workflows

Development checkouts automatically show the relevant full help when a group has no subcommand
or a command lacks required inputs, including conditional selections and CSV destinations.
The command exits with 2 and performs no request or output write. Explicit `--help` exits with 0;
valid default commands still run. This is unreleased behavior, separate from the `v0.1.27`
production release. See [current CLI behavior](STATE.md#cli-surface-area).

These workflows are approved for standard production operator use with normal change-control:

- Configuration checks:
  - `attackiq config validate`
  - `attackiq config show`
- Local spec discovery:
  - `attackiq spec list --limit 3 --fields operation_id,method,path`
  - `attackiq spec show <operation_id>`
- Read-only tenant inventory with bounded pages:
  - `attackiq tags list --page 1 --page-size 5 --output /tmp/aiq-tags.json`
  - `attackiq templates list --page 1 --page-size 5 --output /tmp/aiq-templates.json`
  - `attackiq asset-groups list --page 1 --page-size 5 --output /tmp/aiq-asset-groups.json`
  - `attackiq blueprints list --page 1 --page-size 5 --output /tmp/aiq-blueprints.json`
  - `attackiq integrations list --page 1 --page-size 5 --output /tmp/aiq-integrations.json`
  - `attackiq source-types list --company-id <company-id> --connector-id <connector-id> --page 1 --page-size 5 --output /tmp/aiq-source-types.json`
  - `attackiq scenarios list --page 1 --page-size 5 --output /tmp/aiq-scenarios.json`
  - `attackiq assets list --page 1 --page-size 5 --output /tmp/aiq-assets.json`
  - `attackiq assessments list --page 1 --page-size 5 --output /tmp/aiq-assessments.json`
  - `attackiq tests list --page 1 --page-size 5 --output /tmp/aiq-tests.json`
- Read-only schedule inventory:
  - `attackiq assessment-schedules list --output /tmp/aiq-assessment-schedules.json`
  - `attackiq edr-scan-schedules list --page 1 --page-size 5 --output /tmp/aiq-edr-scan-schedules.json`
  - The accepted assessment schedule endpoint is unpaginated in the bundled schema; review output
    size expectations before running in very large tenants.
  - EDR scan schedule output is summary-only and omits raw `target_asset_ids`; retrieve, runs,
    create, update, and delete behavior is out of scope for the wrapper.
- Unreleased unified mitigation inventory (outside the published release and frozen candidate):
  - `attackiq unified-mitigations list --page 1 --page-size 5`
  - This returns seven summary fields and excludes rule bodies and related details. Keep names
    and IDs private. Review the [filter, pagination, and output rules](wiki/operator-guide.md#unified-mitigation-commands)
    before using it; it is not part of the historical live-smoke roster.
- Read-only detail lookups for known IDs:
  - `attackiq tags show <tag-id> --output /tmp/aiq-tag.json`
  - `attackiq templates show <template-id> --output /tmp/aiq-template.json`
  - `attackiq templates tests --template-id <template-id> --page 1 --page-size 5 --output /tmp/aiq-template-tests.json`
  - `attackiq asset-groups show <asset-group-id> --output /tmp/aiq-asset-group.json`
  - `attackiq assets show <asset-id> --output /tmp/aiq-asset.json`
  - `attackiq scenarios show <scenario-id> --output /tmp/aiq-scenario.json`
  - `attackiq assessments show <assessment-id> --output /tmp/aiq-assessment.json`
  - `attackiq tests show <test-id> --output /tmp/aiq-test.json`
- Bounded exports approved by the tenant owner:
  - `attackiq export scenarios --page-size 100 --format csv --output /tmp/aiq-scenarios.csv`
  - `attackiq export tests --page-size 100 --format csv --output /tmp/aiq-tests.csv`
- Redacted configuration backup approved by the tenant owner:
  - `attackiq backup configs --output-dir /tmp/aiq-config-backup-<UTC timestamp> --tenant-alias <alias> --page-size 200 --max-pages <N>`

Write outputs to `/tmp` or another approved scratch location. Do not commit API responses, tenant
hostnames, screenshots, tokens, cookies, signed URLs, or private asset data.

## Configuration Backup

Use `attackiq backup configs` for repeatable redacted configuration capture. The default domains
are `integrations,source-types,detection-rules`. The command fetches raw responses in memory,
redacts secret-like fields before writing, creates JSON artifacts plus `manifest.json`, and refuses
repo-local output directories when detectable.

Preflight:

```bash
attackiq --version
attackiq config validate
attackiq spec list --limit 3 --fields operation_id,method,path
BACKUP_DIR="/tmp/aiq-config-backup-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -m 700 "$BACKUP_DIR"
```

Run:

```bash
attackiq backup configs \
  --output-dir "$BACKUP_DIR" \
  --tenant-alias <alias> \
  --page-size 200 \
  --max-pages <N>
```

Optional endpoint-catalog coverage:

```bash
attackiq backup configs \
  --include observable-field-mappings \
  --endpoint-catalog docs/CONFIGURATION_BACKUP_ENDPOINT_CATALOG.example.json \
  --output-dir /tmp/aiq-observable-field-mappings-backup
```

`observable-field-mappings` is endpoint-catalog only, remains classified as `needs-redaction`, and
is not part of default coverage.

Current coverage:

- integrations through `v1_company_connectors_list`
- source types through `v1_source_types_list`, with company and connector IDs derived from
  integrations or supplied with `--company-id`
- detection/alert-rule candidates through `v1_unified_mitigations_with_relations_list`

Excluded from this workflow: MSSP SSO/global-property endpoints, raw connector configuration via
`attackiq call`, browser cookies/tokens/HAR files, raw response bodies, screenshots with tenant
data, and restore/apply flows.

Use the full runbook for endpoint-discovery intake and retention rules:
`docs/CONFIGURATION_BACKUP_RUNBOOK.md`.

## Dry-Run Mutation Planning

Mutation commands are dry-run by default. Operators may generate and review call plans without
additional approval when the IDs and names are non-sensitive:

```bash
attackiq assessments create \
  --name "Production Dry Run" \
  --scenario-id <known-safe-scenario-id>

attackiq tests create \
  --assessment-id <known-noncritical-assessment-id> \
  --name "Production Dry Run"

attackiq tests add-scenarios \
  <known-noncritical-test-id> \
  --scenario-id <known-safe-scenario-id>

attackiq assessments run <known-noncritical-assessment-id>
```

Inspect the call plan before any production write. Confirm operation ID, target IDs, body fields,
and expected blast radius with the tenant owner.

`assessments create` uses the synthetic scenario-driven `POST /v1/assessments` operation, which is
not part of the bundled OpenAPI contract and can return `403` in tenants that do not permit that
route. For those tenants, use the OpenAPI-backed `assessments create-from-template` command with an
approved empty template, then create and populate tests explicitly. The complete workflow is in
the [bank baseline production deployment playbook](playbooks/bank-baselines-production.md).

## Approval Boundary

Require workflow-specific approval before any of the following:

- Adding `--apply` to any mutation command.
- Running an assessment in production.
- Uploading scenarios or packaging/running custom Scenario Wizard work.
- Running high-volume exports or broad unbounded inventory collection.
- Using `--insecure`.
- Changing shared production tenant configuration.
- Running any lab-only workflow outside the approved production roster.

Before approved apply-mode production work, capture:

- named operator and approver
- UTC date and maintenance window
- exact CLI version
- redacted dry-run call plan
- target tenant alias and target IDs
- rollback or stop criteria

## Rollback

### Gate 5 Rollback Rehearsal

Before rollout-start authorization, the rollback owner must rehearse a constrained installation of
the approved rollback release in a fresh environment without configuring or contacting a tenant:

```bash
git fetch --tags origin
git checkout v0.1.27
test "$(git rev-parse HEAD)" = "6c26c502bfa16000fcb6bf8c4482b414f9bf8963"
python -m venv .venv-rollback-rehearsal
source .venv-rollback-rehearsal/bin/activate
python -m pip install -c constraints.txt --upgrade pip
python -m pip install -c constraints.txt .
python -m pip check
test "$(attackiq --version)" = "attackiq-cli version 0.1.27"
```

Every command must pass. Record only the version, public commit, aggregate rehearsal result, UTC
timestamp, and rollback status in public-safe evidence. Keep environment paths, package repository
coordinates, operator identity, and detailed errors in the approved external record. This
rehearsal proves installation and version selection only; it does not authorize live tenant use.

If a CLI release is suspected to be faulty:

1. Stop using the affected virtual environment.
2. Preserve only redacted command summaries and errors.
3. Reinstall the previous approved release from a release checkout:

```bash
git fetch --tags origin
git checkout v0.1.27
python -m venv .venv-rollback
source .venv-rollback/bin/activate
python -m pip install -c constraints.txt --upgrade pip
python -m pip install -c constraints.txt .
python -m pip check
attackiq --version
```

Expected version output:

```text
attackiq-cli version 0.1.27
```

Stop and escalate if the constrained install, dependency check, or version verification fails.

4. Clear local saved credentials if workstation trust is in question:

```bash
attackiq auth clear
unset ATTACKIQ_ACCOUNT_TOKEN
unset ATTACKIQ_JWT
```

5. Record the incident, release version, command category, and redacted error summary in the
   operational evidence log.

## Evidence

For each production use, record a concise entry in the approved external enterprise system:

- operator and observer, if any
- UTC timestamp
- CLI version from `attackiq --version`
- tenant alias, not raw private host data when policy requires redaction
- command category, not raw secrets or full API payloads
- dry-run/apply status
- output location and retention decision
- pass/fail result and follow-up owner

Keep operator identities, tenant aliases, output paths, approval evidence, and raw tenant outputs
outside git. For Gate 5, the public evidence fields are limited to version, public commit, UTC
checkpoint timestamps, command categories, aggregate results, incidents, and rollback status as
defined in `docs/GA_GATE_5_READINESS_CHECKLIST.md`.
