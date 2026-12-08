# Results CSV Export Contract Discovery

Status: deferred on 2026-12-07 by operator direction. The unresolved API-generated CSV contract
is documented as a vendor feature request below; submission is not recorded. Other development
can proceed without these answers. Reopen this track when reviewed provider evidence resolves
the relevant gaps. This is planning, not a supported command reference.

Discovery started on 2026-11-13; candidate-schema review was updated on 2026-12-01 and client
pagination/backoff status on 2026-12-03. The provider schema has since been adopted with explicit
unsupported-workflow limits. Existing local CSV formatting remains available where supported;
API-generated CSV orchestration and automatic downloads remain unimplemented.

## Vendor Feature Request Draft

Submission status: prepared for submission; no vendor ticket or delivery is recorded.

**Title:** Publish a complete, consistent v1 results CSV export contract.

**Problem:** The supplied OpenAPI document describes CSV selectors and export-job routes, but
its response declarations conflict with the descriptions and omit CSV delivery details. These
gaps prevent a CLI from reliably initiating, polling, and downloading an export or explaining
its coverage. Please document existing behavior and identify any functionality requiring a
provider change.

**Requested contract:**

- Correct the `/v1/results` 202 accepted-job envelope and the nested
  `/v1/assessment-csv-exports` list envelope. Include synchronous, accepted, completed, failed,
  empty, and expired examples for each applicable route and export mode.
- Declare synchronous CSV success statuses, media types, encoding, columns, filename headers,
  quoting, and spreadsheet-formula handling for assessment and observable exports.
- Define selector combinations, supported filters, async size thresholds, historical/paging
  limits, truncation signals, and what constitutes a complete export.
- Specify requester ownership and authorization failures, job transitions, polling guidance,
  retention, expiry, rate limits, and whether initiation can be safely retried.
- Document trusted HTTPS download origins, authentication, redirects, signed-URL lifetime and
  revocation, and reliable detection of incomplete downloads.

**Requested deliverable:** Versioned provider documentation and corrected OpenAPI declarations
with sanitized examples covering the success and failure cases in the evidence checklist below.
No tenant exports or credentials are needed for this request.

Until that evidence is available, this track stays deferred. The adopted schema and current
unsupported-workflow errors remain in place; no guessed contract or alternative API version is
introduced to implement CSV delivery.

## Evidence Boundary

The current bundle and the separately supplied candidate are identified by SHA-256 in the
[API Spec Compatibility Review](API_SPEC_COMPATIBILITY_REVIEW.md#evidence-and-method).
Candidate statements below come from its operation descriptions, parameter declarations, and
component schemas. They are provider-document evidence, not observations of a deployed service.
The provider source has replaced `src/attackiq_cli/openapi.yaml` in unreleased development under
the [conditional adoption policy](API_SCHEMA_ADOPTION.md). No tenant requests, export jobs,
downloads, or provider outreach occurred during this review.

| Surface | Current repository behavior | Candidate evidence |
| --- | --- | --- |
| Endpoint | `GET /v1/results`, `v1_results_list` | Same method/path/ID |
| Assessment format | Required `assessment_results=true`; legacy format deprecated | Same required flag and recommendation |
| API output selector | Optional `output` string, without enum/default/description | Still an unconstrained string; descriptions of new parameters explicitly identify `output=csv` |
| Existing CLI | `results list` modes summaries/phases/logs and local JSON/CSV formatting; local destination `--output` | No API export workflow is implemented |
| Result service | `.json()` decoding; summary requests set `assessment_results=true` | Cannot treat CSV bytes or job status as ordinary result records |
| Transport | Buffered `httpx.Response`; verified TLS/timeouts; safe-method retries | Needs separate bounded streaming/polling and export-initiation retry review |

## Documented Selectors

These combinations describe the candidate, not new CLI flags. `assessment_results=true` remains
the required supported-format selector. The numeric CSV size threshold is unspecified.

| Query selection | Candidate description | Unresolved contract |
| --- | --- | --- |
| `output=csv`, no async opt-in | CSV remains synchronous without opt-in | Success status, CSV media/headers/encoding, limits, and completeness |
| `output=csv&async_export=true` | Above the CSV size threshold, return 202 and a pollable job ID | Threshold value, measurement, below-threshold response, and actual 202 envelope |
| `export_observables=true`, omit `output=csv` | Export observable details as CSV; without opt-in, exports remain synchronous | Observable columns and sync response contract |
| `export_observables=true&async_export=true`, omit `output=csv` | Always queue observable CSV | Actual accepted-job envelope and job identity/idempotency |
| No export selectors | Existing supported JSON assessment results | Does not establish CSV limits or completeness |

The observable description tells callers to omit `output=csv`; do not guess precedence or error
behavior if both are supplied. `async_export` and `export_observables` are optional booleans without
declared defaults. Other `output` strings remain undocumented. The list-item field
`include_scenario_activity` is not a declared results query selector and must not be invented as
an option.

`annotate_tag_set` now describes comma-separated or repeated tag-set IDs. Generic `call` currently
stores parameters in a dictionary, so repeated keys collapse; comma-separated and repeated forms
must not be claimed as equivalent CLI syntax without a separate change. The candidate adds
`alerted` (boolean), but omits previously declared `tag_id` and `project_tags`. The existing summary
service still sends `tag_id`; provider confirmation is needed before removing or relying on those
filters. `run_id` remains a UUID query filter. `project_id`, `created_after`, and `modified_after`
are still mentioned in results prose without matching query declarations.

## Export Jobs, Ownership, and Expiry

| Candidate operation | Documented behavior | Declared response |
| --- | --- | --- |
| `v1_results_list` export initiation | Async selectors above describe 202 with a pollable job ID | 202 JSON `PaginatedAssessmentCSVExportAcceptedList` |
| `GET /v1/assessment-csv-exports`, `v1_assessment_csv_exports_list` | Up to ten recent exports owned by the requester in this API version; omit exports after assessment access is revoked; obtain URLs through individual status | 200 JSON `PaginatedAssessmentCSVExportListList`; optional ordering, page, page_size, project_id UUID, search |
| `GET /v1/assessment-csv-exports/{id}`, `v1_assessment_csv_exports_retrieve` | Only requester can poll; recheck current assessment access; completed jobs return a fresh download URL; expired or missing files return 410 | 200 and 410 JSON `AssessmentCSVExportStatus`; required UUID-pattern string path ID |

Both job endpoints declare the existing Account Token or JWT alternatives. This does not establish
how requester ownership maps to account tokens versus users, which status is returned for another
owner/revoked access, or whether a retrieved signed URL remains usable after access revocation.
The requester/API-version scope must be preserved; do not construct other version routes from the
prose placeholder. Only these v1 job routes are present in the candidate.

`AssessmentCSVExportAccepted` requires `job_id` (UUID string), `status` (string), and `api_version`
(string). `AssessmentCSVExportStatus` requires those fields plus `filename`, `download_url`
(nullable string), and `error_message`. Its `status` is not enumerated. List-item status separately
enumerates `pending`, `processing`, `completed`, `failed`, and `expired`; do not assume that enum
fully specifies polling transitions or unknown-state handling. List items also describe filename,
error, created/finished/expiry times, API version, `include_scenario_activity`, and
`export_observables`; only `created`, `export_observables`, and `job_id` are required there.

HTTP 410 for expired/missing files and fresh URLs on completed polls are documented; job/file
retention duration, URL lifetime, polling interval/deadline, cancellation, and retry/idempotency
rules are not. Download URLs have no URI format or allowed-origin constraint in the status schema.

## Blocking Response Contradictions

1. **Accepted job versus paginated jobs:** initiation prose describes a job ID, and a standalone
   `AssessmentCSVExportAccepted` object exists. The bound 202 schema instead requires
   `count` and `results`, with accepted-job objects in `results[]`. Do not choose one shape by
   guessing from the standalone component name.
2. **Recent jobs versus doubly nested list:** list prose describes up to ten recent exports. The
   bound schema is `PaginatedAssessmentCSVExportListList`, with outer `count`, `next`, `previous`,
   and `results[]`; each outer result is an `AssessmentCSVExportList` containing its own
   `results[]` of `AssessmentCSVExportListItem`. Pagination parameters do not resolve whether this
   nesting or the ten-job limit is intentional.
3. **CSV delivery absent from results responses:** `/v1/results` declares JSON for 200 and 202;
   it declares no `text/csv`, binary body, attachment headers, encoding, or direct download
   response. CSV media/examples on asset CSV routes belong to a different operation and cannot
   fill this gap.
4. **JSON cursor contract versus envelope:** results prose says explicit cursor mode has no
   count, while the JSON paginated schema now requires `count` and `results`. JSON paging details
   cannot establish the CSV response shape or completeness.

## Paging and Completeness Limits

Results prose now documents numbered pages with default size 10 and a v1 cap of 1000, preserving
total `count` and instructing callers to follow `next`. `pagination=cursor` with
`assessment_results=true` orders by `modified, id`, has no page numbers/count, and conflicts with
`ordering`. The cursor is opaque; updated rows may repeat. The description says no rows are skipped
in that walk, but does not promise an immutable snapshot. Large unscoped time-window queries also
use cursors automatically, as already described in the bundled document.

Latest run per project remains the default; `all_results=true` describes up to 5,000 historical
results. None of these JSON statements proves that either CSV mode covers all matches, ignores
paging, shares a historical cap, provides a stable snapshot, or signals truncation. Unreleased
`paginate_results` now supports validated JSON cursor continuations and explicit traversal bounds;
it preserves repeated updated rows rather than asserting a snapshot. Numbered result summary
CLI/TUI views reject cursor responses. This T3 hardening does not establish CSV completeness;
see [pagination compatibility](API_PAGINATION_COMPATIBILITY.md).

The candidate describes per-company limits for heavy results requests (CSV/observable exports,
`asset_dashboard`, `all_results`, `compare_to`, and large legacy pages without `fields`), returning
429 with `Retry-After`. Some names occur only in prose. Unreleased safe-method retries honor valid
seconds/date waits within 30 seconds and fail without replay when the provider requests longer;
malformed/missing headers retain exponential fallback. Async-export opt-in disables automatic GET
retries. Job idempotency and safe initiation still require provider evidence before implementation.

## Evidence Needed Before Implementation

| Question | Required evidence / acceptance |
| --- | --- |
| Which envelope is canonical? | Corrected provider documentation or reviewed sanitized examples for initiation, below-threshold sync response, recent-job list, status, and 410; resolve both paginated mismatches |
| What CSV bytes are delivered? | Success status, media type, encoding/BOM, filename headers, columns/quoting/nesting, empty results, and spreadsheet-formula policy for each mode |
| Which filters apply? | Export-specific run/assessment/tag/annotation/alert/history/time/project semantics; settle omitted and prose-only filters and selector conflicts |
| How complete is an export? | Paging/cursor interaction, thresholds, caps, truncation indicators, snapshot guarantees, observable scope, and reliable complete-download detection |
| How do job identity and access work? | Requester identity for each auth mode, API-version binding, revoked/other-owner responses, transitions, unknown states, polling bounds, and initiation retry/idempotency |
| How do failures appear? | Auth/authorization, bad selectors, 429/Retry-After, timeout, job failure, malformed responses, missing/expired files, and interrupted download behavior |
| Which download origins are trusted? | Explicit HTTPS origins, credentials required at each origin, signed-URL lifetime, redirects, expiry/revocation behavior, size limits, and credential-forwarding prohibition outside approved scope |

Retain only contract facts and synthetic examples in Git. Keep tenant exports, identifiers, URLs,
credentials, and raw captures in approved private storage. Earlier unsuccessful public discovery
was not evidence of missing support; the candidate now supplies additional offline evidence without
settling the contradictions above.

## Implementation Decisions Pending Evidence

- Complete compatibility T1-T3 and schema adoption T4 before implementation T5; see the
  [ordered audit tasks](API_SPEC_COMPATIBILITY_REVIEW.md#ordered-implementation-tasks-and-acceptance-criteria).
- Choose a dedicated export command or explicit API-export option after the response contract is
  resolved. Distinguish API `output` from the existing local destination `--output` and local CSV
  formatting. Do not pass CSV through the results service's JSON conversion.
- Reuse authentication/TLS/timeouts with bounded polling and streaming. Set origin/redirect and
  credential rules before any automatic download. Treat signed URLs and job errors as private
  data and redact them from normal logs/errors.
- Use an explicit destination, private temporary output, atomic complete-file publication,
  deliberate overwrite behavior, and cleanup on failures. Document observed limits without
  asserting completeness from a successful status or nonempty file alone.
- Add synthetic selector, response, ownership, expiry, retry, timeout, partial-download, origin,
  redirect, and redaction fixtures/tests once canonical shapes are established.
- Assess central cross-tool playbook impact with the implemented command/artifact contract.
  No cross-tool playbook impact for this discovery update: no command, artifact, runtime schema,
  safety gate, or workflow state changes.

Reopening prerequisite: reviewed provider evidence resolves the documented
envelope/media/completeness/download ambiguities. Vendor submission and a response are not
prerequisites for unrelated development. See [Results CSV Export roadmap](ROADMAP.md#results-csv-export).
