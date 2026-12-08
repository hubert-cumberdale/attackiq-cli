# Detection Rule Wrapper Review

Status: retained decision record. The observations and validation results below describe the
reviewed scope at publication; they are not a fresh audit. Check [current state](STATE.md) and
installed CLI help before applying the guidance to another version.

This review records the configuration-backup follow-up from issue #57: whether
detection/alert-rule candidates need a separate first-class read-only wrapper instead of remaining
available only through redacted backup capture.

The [2026-11-25 field-projection review](#field-projection-review-2026-11-25) below proposes a
narrow inventory shape for issue #60. The subsequent
[implementation follow-up](#implementation-follow-up-2026-11-25) selects and implements the
broader `unified-mitigations list` name in unreleased development. Earlier deferral decisions
and the initial proposal below are retained as historical context.

## Current Surface

`attackiq backup configs` includes `detection-rules` in its default domains. The backup flow fetches
the records through `v1_unified_mitigations_with_relations_list`, writes
`detection-rules.json`, redacts secret-like values before writing, records the source operation in
`manifest.json`, and keeps raw responses in memory only.

The bundled schema describes `v1_unified_mitigations_with_relations_list` as a read-only endpoint
for unified mitigations with related projects and detection results. The same schema family also
contains nearby retrieve, related-detail, and vendor-import operations, while the base
`v1_unified_mitigations` family contains create, update, and delete operations.

## Decision

Do not add a separate `attackiq detection-rules ...` wrapper in the current release-readiness
sequence.

Detection-rule candidates should remain backup-only until the wrapper shape is explicitly designed.
The existing backup capture already gives operators a redacted evidence artifact for recovery
planning. A first-class wrapper would expose an inspectable operator surface, so it needs a narrower
summary projection, command naming, and redaction contract before it is safe to publish as routine
CLI output.

## Rationale

- The endpoint name is mitigation-oriented while operator language in docs is
  detection/alert-rule-oriented; wrapper naming should avoid creating a misleading domain boundary.
- List responses include related project and detection-result context, so default output could carry
  tenant-sensitive operational details even when the endpoint itself is read-only.
- The backup path already redacts secret-like values and stores artifacts outside the repository;
  ordinary wrapper output would be easier to pipe, save, or paste.
- Nearby import and base mutation endpoints make service boundaries important. Any wrapper should
  bind only to the read-only list/retrieve operations and tests should prove no write operation is
  reachable.

## Future Wrapper Criteria

A future read-only wrapper issue is reasonable once these conditions are met:

- Define the command surface, likely `attackiq detection-rules list` and optionally
  `attackiq detection-rules show <id>`, with no import, create, update, delete, or apply mode.
- Specify a default summary projection before implementation. Candidate fields should be limited to
  stable identifiers, names, integration/source metadata, severity/stage/status, active state,
  modified timestamps, and bounded counts for related projects or detection results.
- Keep rule content, notes, related project details, detection-result detail payloads, signed URLs,
  and connector configuration fields out of default text, JSON, and CSV summaries unless a later
  redaction review approves them.
- Reuse existing service, pagination, timeout, TLS, auth, JSON, and CSV output patterns.
- Add service-boundary tests first, including a test that the wrapper never calls
  `v1_unified_mitigations_create`, `v1_unified_mitigations_partial_update`,
  `v1_unified_mitigations_destroy`, or
  `v1_unified_mitigations_with_relations_import_vendor_rules_create`.
- Add CLI tests for page controls, filters, summary output, CSV output, and redaction behavior.

## Out Of Scope

- Restore or apply automation.
- Vendor-rule import.
- Raw detection-rule payload export.
- Connector secret/configuration output.
- TUI preview or mutation planning for detection-rule changes.

## Field-Projection Review: 2026-11-25

### Workflow And Evidence

Proposed operator question: "Which detection rules are available, and what are their lifecycle
state and source category?" A summary inventory would avoid requiring operators to inspect a
configuration backup containing rule bodies and related tenant context.

Reviewed evidence is the bundled `openapi.yaml`, local `attackiq --help` and
`attackiq spec show v1_unified_mitigations_with_relations_list`, the existing backup fetcher,
shared HTTP client, and EDR schedule summary-wrapper patterns. No live tenant requests or
captured responses were used. The proposed command is absent from current help.

The candidate remains `attackiq detection-rules list`, bound only to
`v1_unified_mitigations_with_relations_list` (`GET /v1/unified_mitigations_with_relations`).
The endpoint inventories unified mitigations, not a proven detection-only subset. Before adopting
the command name, confirm whether its records need a mitigation-type filter or a broader name;
do not invent a type ID or silently classify all mitigations as detection rules.

### Proposed Shared JSON/CSV Projection

Construct new records from an allowlist; never remove a few keys from a raw record and return
the remainder. JSON and CSV must expose the same fields.

| Output field | Bundled response field | Proposed value contract |
| --- | --- | --- |
| `id` | `id` | UUID string when present; missing/null becomes null. Reject other values. |
| `name` | `name` | Required string, treated as private tenant text. Bound display/export length to 200 characters and define control-character and CSV formula handling before implementation. |
| `source_type` | `source_type` | `ava`, `custom`, `integration`, or `repository`; missing/null/blank becomes null. Reject other values. |
| `severity` | `severity` | `critical`, `high`, `medium`, or `low`; missing/null/blank becomes null. Reject other values. |
| `stage` | `stage` | `dev`, `prod`, `staging`, or `test`; missing/null/blank becomes null. Reject other values. |
| `is_active` | `is_active` | JSON boolean; missing/null becomes null. Reject strings and numbers rather than coercing truthiness. |
| `modified` | `modified` | Valid date-time string when present; missing/null becomes null. Reject objects, arrays, and invalid dates. |

These validation rules are a proposed wrapper contract, not existing runtime behavior. Unknown
fields are ignored; malformed included fields fail with a field label, without echoing their
values or a partial record. Do not serialize arbitrary objects into an allowed string field.

The earlier candidate descriptions need these corrections against `ExtendedUnifiedMitigation`:

- `detection_status` and `integration_name` are query parameters, not declared response fields.
  Do not invent output values or infer detection success from `is_active` or `stage`.
- `source` is free text describing a repository or integration origin. Exclude it, along with
  `reference_id`, `metadata`, and `vendor_alert_rule`; they do not establish a safe integration
  summary and may contain URLs or configuration.
- `projects` and `detection_results` are declared as strings even though the operation description
  discusses up to ten recent related records. Their shape and total-count semantics are not
  established. Do not parse strings as JSON, use string lengths as counts, claim completeness,
  or fetch related endpoints to fill gaps. Exclude related counts from this slice.
- Exclude `content`, `description`, notes and note counts, tags, company/user fields, parent-rule
  context, object fingerprints, and activity details. Omit all undeclared fields as well.

### Query, Boundary, And Retention Proposal

Start with `--source-type`, `--severity`, `--stage`, and `--is-active` mapped to the identically
named schema parameters (using underscores). Validate enums and explicit booleans before loading
configuration or creating a client. Proposed pagination defaults are page 1 and page size 50,
with page >= 1 and page size 1-200; fetch one explicit page, with no all-pages mode in this slice.
These are proposed CLI limits, not server limits.

The schema defaults `include_inactive` and `include_empty_content` to false. An inventory must
document those exclusions. A future design should expose explicit boolean options for both and
require `include_inactive=true` when requesting `is_active=false`, rejecting contradictions
before requests. A page is not evidence of the tenant's full rule inventory.

Do not add arbitrary query passthrough, relationship filters, detail retrieval, history, import,
mutation, apply, or raw-output modes. Tests must allow only the single list operation, excluding
base `v1_unified_mitigations` operations and every other relations-family operation. Use the
shared client with TLS verification and an explicit timeout. Errors must omit response bodies,
request URLs, filter values, and raw exception text.

Rule IDs and names remain tenant information even after projection. Treat stdout and JSON/CSV
files as private inventory, use an operator-selected location outside Git, and follow the
operator's retention policy. Do not persist raw responses, add a response cache, or claim that
the field allowlist makes arbitrary rule names secret-free. Reuse routine wrapper output
semantics rather than generating a backup manifest or automatic retention workflow.

### Remaining Evidence Before Implementation

The field review is complete; the selection gate remains open. Required follow-up evidence is:

1. Confirm endpoint/domain naming and any detection-only type constraint without guessing IDs.
2. Supply synthetic fixtures for populated and empty pages, absent optional values, nullable/blank
   enums, malformed envelopes, non-object rows, and wrong-type or invalid included fields.
3. Include sensitive markers in excluded fields and nested unknown fields; prove none reach
   stdout, JSON, CSV, errors, or logs. Include control characters, long names, and spreadsheet
   formula prefixes in allowed name fields, and settle their exact output policy.
4. Add service-boundary tests before CLI tests: one allowed operation, exact query mapping,
   bounded pagination, response validation, and identical JSON/CSV field sets. Cover inactive
   filtering conflicts, invalid options before client creation, and HTTP failures without payload
   disclosure.
5. Review the fixtures and name-handling policy against the
   [selection gate](READ_ONLY_WRAPPER_2026-07-17_SELECTION_REVIEW.md#re-entry-criteria) before
   selecting implementation. Until then, existing CLI and backup behavior remain unchanged.

No cross-tool playbook impact: this review proposes an offline CLI inventory shape and changes
no commands, artifacts, schemas, safety gates, or workflow states consumed by another tool.

## Implementation Follow-Up: 2026-11-25

After the field review, the continuation selected exactly one summary inventory workflow and
implemented `attackiq unified-mitigations list`. This name reflects the bundled API's domain;
the schema supplies no detection-only type mapping, so no type ID is guessed and no
`detection-rules` alias is introduced. Existing backup domain names remain unchanged.

The seven proposed fields, list-only operation boundary, single-page defaults/limits, enum
validation, and explicit inactive/empty-content controls are implemented in
`src/attackiq_cli/services_unified_mitigations.py`. The service returns projected records only;
it rejects malformed envelopes, non-object rows, oversized pages, and invalid included values
before CLI output writes. It rejects a custom spec that changes the selected operation's GET
method or path. No relationship endpoint, mutation, or pagination follow-up is reachable.

Name handling is now explicit and shared by JSON and CSV: require a nonblank string, reject
Unicode categories Cc/Cf/Cs, trim surrounding whitespace, prefix formula-like initial characters
(`=`, `+`, `-`, `@`) with an apostrophe, then truncate to 200 characters. This is display/export
handling, not arbitrary secret detection. IDs/names remain private inventory subject to the
operator's retention policy. See the [operator guide](wiki/operator-guide.md#unified-mitigation-commands)
for runnable examples, filter semantics, and output options.

Evidence is entirely synthetic:

- `tests/fixtures/unified_mitigations.json` supplies populated/minimal records and markers in
  excluded content, notes, source metadata, relationships, user context, and unknown fields.
- `tests/test_services_unified_mitigations.py` covers projection, null/blank values, malformed
  fields/envelopes/rows, name controls/formulas/length, filter mapping, page limits, and the
  exact read-only operation boundary. Service tests preceded CLI implementation.
- `tests/test_cli_unified_mitigations.py` covers JSON/CSV parity, empty output, early option
  rejection, sensitive marker exclusion, HTTP/JSON error handling, and preservation of existing
  output when a later row fails validation.

No live tenant response was used or validated. This additive command is outside the immutable
`v1.1.0` candidate, changes no release designation, and does not start Gate 5.

No cross-tool playbook impact: this is a standalone CLI inventory with a new summary shape; it
does not change reconciliation inputs, shared artifacts, apply gates, or cross-tool workflow states.

## Validation Commands

This decision record is documentation-only. Validate future wrapper implementation PRs with focused
service and CLI tests plus the standard docs checks. For this review, use:

```bash
python3 scripts/check_doc_links.py
python3 scripts/render_deep_dives.py --check
python3 scripts/verify_deep_dives.py
python -m mkdocs build
python3 scripts/quality_gate.py --no-mkdocs
```
