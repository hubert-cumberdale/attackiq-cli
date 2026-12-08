# API Pagination Compatibility

Updated: 2026-12-05. Status: T3 client behavior implemented in unreleased development and validated
with synthetic offline responses. The provider schema was subsequently adopted with explicit
unsupported-workflow limits; see [Provider Schema Adoption](API_SCHEMA_ADOPTION.md). Open provider
questions remain capability limits. This does not establish deployed behavior or implement
API-generated CSV exports.

## Shared JSON Iterator

`src/attackiq_cli/client.py` retains the `paginate_results` interface and delegates traversal state
to `src/attackiq_cli/pagination.py`. Requests still go through the configured client, operation,
path parameters, authentication, TLS verification, and timeout settings. A response's `next` URL
never becomes the request destination.

| Concern | Implemented policy |
| --- | --- |
| Numbered start | Start at query `page` when supplied, otherwise 1; require a positive integer |
| Page size | Preserve existing initial query-parameter precedence over the helper argument; require a positive integer. A continuation may reduce the size but cannot exceed the initial requested size |
| Server cap / total count | Follow paging state from `next`, even when a page is shorter than requested. Do not stop at `count`, require count in cursor responses, or infer a snapshot from it |
| URL continuation | Accept an absolute or relative URL only for the configured origin (scheme, hostname, effective port) and exact rendered endpoint path, including a configured base-path prefix |
| Untrusted URL components | Reject credentials, fragments, raw whitespace/control characters, backslashes, invalid ports, and oversized continuations; errors exclude raw URLs, cursors, and filter values |
| Query preservation | Preserve original non-paging filters when the URL omits them. If present in the URL, they must match their original on-wire values, including repeated values. Reject introduced or changed filters |
| Paging parameters | Only `page`, `page_size`, `cursor`, and `pagination` can supply new paging state. Reject repeated paging keys, missing state, invalid page numbers/sizes, and unsupported pagination modes |
| Legacy markers | A true Boolean or simple marker such as `next-page` or `page=2` still advances a numbered walk by one. These markers do not supply an opaque cursor and are rejected in cursor mode |
| Cursor start / switch | An explicit cursor or `pagination=cursor` starts without page numbers. A valid next URL can switch an initially numbered walk to cursor mode; follow the opaque cursor without decoding it a second time |
| Results format / ordering | Results cursor mode requires `assessment_results=true` and rejects `ordering` and page-number combinations before the relevant request |
| Duplicate rows | Preserve rows returned under different cursors, including updated repeats. Do not silently deduplicate by ID or claim point-in-time consistency |
| Loop bounds | Reject repeated page/cursor positions even if page size changes. A hard limit of 10,000 requests per traversal raises an incomplete-traversal error instead of returning success |
| Explicit scope | `max_pages` limits the number of requests from the chosen start, including cursor requests; it is not an absolute page-number ceiling. Reaching this operator-requested limit returns the bounded subset and does not certify completeness |
| Payload failures | Require valid JSON with a `results` list of objects. An empty final page terminates; an empty page with a continuation fails instead of silently reporting completion |
| Export separation | Require GET for this JSON iterator. Reject CSV, observable-export, and async-export selectors before requesting, including any repeated value selecting an export; JSON pagination is not a CSV delivery implementation |

Continuation strings, including legacy numbered-page markers, are limited to 8,192 characters
when traversal needs to advance. Query parsing is limited to 1,000 fields. The state
stores hashes of visited positions rather than retaining raw cursor strings for cycle detection.
It does not retain a dataset for deduplication. Export callers that collect records in memory keep
their existing memory characteristics; large-file streaming remains separate work.

A successful traversal describes the records returned within the requested scope. It cannot prove
that server-side history limits, omitted filters, changing records, or source data are complete.
The candidate's 5,000-result history statement and cursor no-skip prose are not CSV guarantees.

## Results Views and Other Consumers

| Consumer | Scope and behavior |
| --- | --- |
| Native auto-paginated list services, `export assessments/scenarios/templates/tests`, export scripts, and reconciliation membership reads using `paginate_results` | Inherit the shared numbered/cursor safety rules; collection into output remains owned by their callers |
| `results list` summaries and TUI summary pages | Remain single numbered-page views. If `next` describes cursor pagination, fail with a static unsupported-view message before publishing output or caching the response; do not guess the next page number |
| Result phases/logs and validation-result views | Keep their existing bounded request surfaces; this change adds no cursor flags or cursor-aware UI navigation |
| Generic `call` | Still makes one request and returns one response; no automatic traversal. Schema-dependent query validation remains unchanged |
| Configuration backups | Keep their separate strict numbered-page loop in `backup_fetchers.py`, its catalog response checks, and requested pagination scope in manifests. No new cursor support or completeness guarantee is claimed for backup domains |
| Bounded tag lookups | Keep their own bounded numbered reads; no new provider cursor contract is inferred |
| Platform API adapter | Keeps its separate offset/limit traversal and backend selection rules |

The results guard reports the cursor-view limitation without exposing the continuation. A failed
CLI summary read preserves an existing destination file. This is a local interface limitation;
it does not prove that cursor access is unavailable at the provider.

## Heavy-Request Backoff and Retry Safety

Safe methods retain the three-attempt retry limit. For a 429 response, a valid `Retry-After`
nonnegative integer or timezone-aware HTTP date supplies the wait. Dates in the past mean zero.
Missing or malformed headers use the existing bounded exponential fallback (1 then 2 seconds for
an exhausted three-attempt call).

The client waits at most 30 seconds for one provider-specified delay. If the provider asks for
longer, it returns the original 429 without replaying early; it does not clamp a long delay and
retry before the provider's deadline. A delay that grows beyond the budget before sleeping also
fails without replay. Errors/logs do not add the raw header value.

GET requests with `async_export=true` (including supported true-like representations) receive no
automatic retries for timeouts, 429, transport errors, or other retryable statuses. Such a request
can enqueue a job, so method name alone does not establish replay safety. This guard does not
implement job initiation, polling, downloads, or idempotency; those remain T5 prerequisites.
Synchronous exports and other safe-method behavior otherwise keep their existing retry policy.

Export checks inspect the values that HTTPX serializes, including repeated query values supplied
as lists or tuples. Any true-like `async_export` value disables replay even when another value is
false. JSON iteration similarly rejects any repeated CSV, observable-export, or async-export opt-in.
This handles ambiguous inputs conservatively; it does not assert provider semantics or support for
duplicate selectors. False-only async-export values retain the existing safe-method retry policy.

These are per-request client bounds, not a tenant-wide scheduler or evidence of a provider's
concurrency allowance. Actual heavy-request thresholds, Retry-After behavior, cursor semantics,
and export idempotency still need provider evidence before schema adoption/export implementation.

## Regression Evidence and Remaining Gates

- `tests/test_pagination.py`: capped/short pages, absent count, explicit/implicit opaque cursors,
  filter preservation, duplicate updated rows, URL/query rejection and private error handling,
  repeated positions, explicit/hard limits, invalid modes, malformed payloads, and termination.
- `tests/test_client_retry_after.py`: seconds/date/fallback waits, exhausted attempts, over-budget
  delays, clock changes, scalar/repeated async-export GET replay prevention for timeouts, transport
  failures, 429, and 5xx, and preserved retries for false-only values without actual sleeps.
- `tests/test_results_pagination.py`: service, CLI, and TUI numbered-page behavior versus cursor
  responses, including preservation of an existing output file on a cursor-view error.
- Existing client/export/service tests preserve the normal numbered-page paths and public command
  and output contracts.

No tenant requests, jobs, downloads, or provider outreach are part of this implementation or its
mock tests. The [provider intake](API_SPEC_PROVIDER_INTAKE.md) and
[CSV evidence checklist](RESULTS_CSV_EXPORT_CONTRACT.md#evidence-needed-before-implementation)
remain open. The candidate's JSON count/envelope contradiction remains unresolved.

Cross-tool playbook impact: workflows that require complete scenario/assessment exports need to
record bounded scope, handle a pagination error as an incomplete capture, and avoid assuming unique
rows or snapshot consistency. Record the corresponding central-playbook review before release or
claiming the new behavior as a governed end-to-end contract. The operator confirmed that review on 2026-12-08; see the
[candidate acceptance record](RELEASE_V0_2_0.md#qualification-and-remaining-gates). Validated
workflow pins remain unchanged. This does not publish or promote a release.
