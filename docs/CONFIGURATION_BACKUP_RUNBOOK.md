# Configuration Backup Runbook

Use this workflow to capture redacted tenant/customer configuration for incident recovery planning.
It is a backup capture workflow only; it does not restore, apply, or mutate configuration.

## Preflight

Run the checks from a release checkout or validated development checkout:

```bash
attackiq --version
attackiq config validate
attackiq spec list --limit 3 --fields operation_id,method,path
```

Create a clean output directory outside git with restrictive permissions:

```bash
BACKUP_DIR="/tmp/aiq-config-backup-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -m 700 "$BACKUP_DIR"
```

Do not use a repo-tracked directory. Do not collect or retain browser cookies, bearer tokens, HAR
files, raw screenshots with tenant data, or raw API response bodies.
The output directory must be new or empty. Existing files and non-empty directories are refused
without overwriting them. Unreleased development reports output-preparation filesystem failures
as backup errors with a path/permissions hint, without echoing filesystem exception details.
Unreleased backup CLI HTTP errors report the failure category and HTTP status when available,
without printing raw exception messages, request URLs, or response bodies. Connection and timeout
hints remain available.
Unreleased shared-client request logs also omit URLs and path/query/header values at debug level,
using operation IDs, counts, status, and timing metadata instead. Explicit dry-run output and
third-party logging have separate behavior.

## Command

Default safe coverage is `integrations,source-types,detection-rules`:

```bash
attackiq backup configs \
  --output-dir "$BACKUP_DIR" \
  --tenant-alias <operator-safe-alias> \
  --page-size 200 \
  --max-pages 5
```

Use `--include DOMAIN[,DOMAIN...]` to narrow coverage. Use `--company-id <uuid>` only when source
types cannot derive the company ID from the integration connector records.

Optional endpoint-catalog coverage can be requested explicitly after catalog review:

```bash
attackiq backup configs \
  --include observable-field-mappings \
  --endpoint-catalog docs/CONFIGURATION_BACKUP_ENDPOINT_CATALOG.example.json \
  --output-dir /tmp/aiq-observable-field-mappings-backup
```

This keeps `observable-field-mappings` endpoint-catalog only. It is not part of default coverage
and does not have a first-class CLI wrapper.

The command writes only redacted JSON artifacts plus `manifest.json`. There is no raw-response
option.
In unreleased development, every paginated response must explicitly contain a `results` array.
An empty array is valid; a missing or wrong-type field fails the backup instead of being treated
as empty data. A malformed later page prevents publication of that domain's artifact and the final
manifest. Artifacts already written for earlier domains may remain; a failed run is incomplete.
Unreleased development writes each artifact and the manifest through a private temporary file
in the destination directory, then renames it into place after serialization and close succeed.
POSIX files are created with mode `0600`. Write or rename failures produce a backup error and
attempt temporary-file cleanup; they do not publish a partial final file. This is per-file
publication, not an atomic transaction across the entire backup directory.

## Manifest Requirements

Every backup manifest records:

- command path
- UTC timestamp
- CLI version
- tenant alias
- operation/source for each artifact
- record counts
- redaction status and redacted field counts
- skipped domains and reasons

Unreleased manifests add `pagination: {"page_size": N, "max_pages": N_or_null}` to record the
requested limits. `max_pages: null` means no CLI page-count cap. A configured cap may produce a
partial capture; these settings alone do not prove truncation or completeness, and provider-side
limits can still apply. This additive development field does not change published release artifacts.

No cross-tool playbook impact: this metadata records the existing backup request limits and changes
no command sequence or external-tool handoff. Consumers of development manifests must accept the
additional `pagination` field.

Retain raw backup directories only for the approved evidence window. Commit only aggregate,
redacted summaries.

## Current Safe Coverage

- `integrations`: fetched through `v1_company_connectors_list`, aligned with
  `attackiq integrations list`; first-class backup artifacts redact connector configuration
  containers and secret-like fields before writing.
- `source-types`: fetched through `v1_source_types_list`; company and connector IDs are derived
  from integrations, or company ID may be supplied with `--company-id`.
- `detection-rules`: fetched through the read-only
  `v1_unified_mitigations_with_relations_list` endpoint as detection/alert-rule candidates.
  Unreleased `attackiq unified-mitigations list` offers a separate seven-field inventory without
  rule bodies or related context. Backup artifacts remain broader and keep redaction enabled.
- `observable-field-mappings`: optional endpoint-catalog coverage only, requested with
  `--include observable-field-mappings` plus the sanitized endpoint catalog example. It remains
  classified as `needs-redaction` and is not included in default coverage.

## Excluded For Now

- MSSP SSO and global-property endpoints, because the current workflow is not MSSP/customer mode.
- Raw integration connector configuration through `attackiq call`; generic call output does not
  redact before writing.
- Restore, apply, or other configuration-changing flows.
- Browser cookies, bearer tokens, raw HAR files, raw response bodies, or tenant-data screenshots.

## Endpoint Discovery Intake

For domains missing from the bundled OpenAPI schema, record sanitized endpoint metadata only:

- method
- relative path
- required parameters
- request and response field names
- pagination behavior
- suspected secret fields

Classify each endpoint as one of `backup-safe`, `needs-redaction`, `write-like`, or `unsupported`.
Only `GET` endpoints classified as `backup-safe` or `needs-redaction` can be used by
`attackiq backup configs`, and `needs-redaction` entries must declare `sensitive_fields`.

Unreleased development enforces these catalog rules before client or output creation:

| Input | Required behavior |
| --- | --- |
| JSON objects | No duplicate keys at any nesting level. |
| Numbers | Finite values only; reject `NaN`, `Infinity`, `-Infinity`, and overflowing exponents. |
| Version | Numeric `1`; Boolean `true` is not a version. |
| Domain | Normalize to lowercase and match `[a-z0-9][a-z0-9-]*`; reserve `manifest` to prevent artifact filename collisions. |
| Root and entry fields | Only declared schema fields; correct typos rather than relying on them being ignored. |
| Optional fields | Explicit `pagination` and `response_kind` must be non-empty strings, field lists must be arrays of strings, and `operation_id` must be a string. Omission retains defaults; null does not. |
| Query parameters | Endpoint-specific names remain supported; values must be strings, finite numbers, Booleans, or null, rather than objects or arrays. |
| Paths | Root-relative, without authority, query, fragment, whitespace, backslashes, or dot segments. Check percent-encoded forms and reject malformed escapes. Put filters in `query_params`. |

Validation errors for duplicate or undeclared fields, query values, and paths do not echo their
input names or values.

For paginated backups, the loop starts at page 1 and advances using the requested `--page-size`.
Unreleased behavior prevents catalog `query_params.page` and `query_params.page_size` from
overriding those controls; other filters remain in effect. `--max-pages` bounds the number of
page requests when supplied.
Valid domain names are preserved in artifact filenames, including trailing hyphens:
`example` and `example-` produce distinct files. The artifact writer also refuses any name that
would resolve to `manifest.json`, including when called directly.

Never commit cookies, bearer tokens, raw HAR files, screenshots with tenant data, or raw response
bodies. Treat discovered endpoints like the existing scenario-upload precedent: documented,
reviewed, fixture-backed, and explicitly opted in before a first-class wrapper is added.

Catalog reference files:

- Schema: [CONFIGURATION_BACKUP_ENDPOINT_CATALOG.schema.json](CONFIGURATION_BACKUP_ENDPOINT_CATALOG.schema.json)
- Sanitized example:
  [CONFIGURATION_BACKUP_ENDPOINT_CATALOG.example.json](CONFIGURATION_BACKUP_ENDPOINT_CATALOG.example.json)

Reviewed intake notes:

- [Observable field mappings](BACKUP_DOMAIN_INTAKE_OBSERVABLE_FIELD_MAPPINGS.md): optional
  `needs-redaction` endpoint-catalog backup domain with fixture-backed redaction, manifest, and
  retention guidance; not enabled in CLI defaults.
- [Detection rule wrapper review](DETECTION_RULE_WRAPPER_REVIEW.md#implementation-follow-up-2026-11-25):
  records the unreleased unified mitigation summary projection, read-only service boundary,
  synthetic fixtures, and private output contract.
