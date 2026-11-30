# Results CSV Export Contract Discovery

Status: discovery started on 2026-11-13; API-generated export behavior is unverified.
This is implementation planning, not a supported command reference.

## Verified Repository Evidence

| Surface | Observed contract | Source |
| --- | --- | --- |
| Results endpoint | `GET /v1/results`, operation `v1_results_list` | `src/attackiq_cli/openapi.yaml` |
| Output selector | Optional `output` string; no enum, description, or default | Bundled operation parameters |
| Supported results format | Required `assessment_results=true`; legacy format is deprecated | Bundled operation description |
| Filters | `run_id`, `tag_id`, comma-separated UUID `project_tags`, and `annotate_tag_set` string | Bundled operation parameters |
| History | Latest assessment run per project by default; `all_results=true` returns up to 5,000 historical results | Bundled operation description |
| Pagination | `cursor` is declared; description discusses automatic cursor pagination for large time-based queries | Bundled operation parameters and description |
| Response | Only a JSON paginated assessment-results response is declared | Bundled operation responses |
| Existing CLI | `results list` exposes summaries/phases/logs, local JSON/CSV output, page options, and a summary tag filter | `src/attackiq_cli/cli_results.py`; local `results list --help` |
| Existing service | Calls `.json()` on the response before returning records; summary queries set `assessment_results=true` | `src/attackiq_cli/services_results.py` |
| HTTP transport | Returns an `httpx.Response`, raises for error statuses, and uses retries for safe methods | `src/attackiq_cli/client.py` |

The endpoint description mentions `project_id`, `modified_after`, and `created_after`, but they
are not declared query parameters on this bundled operation. Existing service code sends `page`
and `page_size`, which are also absent from that operation's parameter list. Neither discrepancy
establishes export support for those parameters.

The JSON history limit and pagination description must not be assumed to apply to CSV exports.
The user reported CSV export options; their exact values have not yet been established.

## Evidence Needed Before Implementation

| Question | Required evidence |
| --- | --- |
| Which export modes exist? | Exact supported `output` values and their meanings from provider documentation or reviewed sanitized observations |
| How is CSV delivered? | Direct body versus asynchronous job/download, success status, content type, encoding, and filename headers |
| What does each CSV contain? | Column names, quoting, nested-value handling, empty-result behavior, and any spreadsheet formula handling |
| Which filters apply? | Export-specific behavior for assessment format, run, tags, annotations, history, and time/project filters |
| How complete is an export? | Page/cursor interaction, historical caps, truncation indicators, and any snapshot consistency guarantees |
| How do failures appear? | Authentication, authorization, invalid mode, rate limit, timeout, and partial-download behavior |
| Are separate downloads needed? | Allowed origins, credential scope, redirect behavior, URL expiry, and polling bounds if applicable |

Retain only contract facts and synthetic examples in Git. Keep tenant exports, identifiers,
URLs, credentials, and raw response captures in approved private storage. A public documentation
search did not establish the contract; the provider help category was inaccessible during this
discovery. Lack of public evidence does not establish lack of API support.

## Implementation Decisions Pending Evidence

- Choose a dedicated results export command or an explicit API-export option after the supported
  modes are known. Distinguish the API selector from the existing local destination `--output`.
- Reuse shared authentication and request configuration, with explicit timeouts and verified TLS.
  Do not add automatic download or redirect handling before its origin and credential rules are
  known.
- Save CSV bytes without JSON conversion. Use bounded streaming if exports can be large; the
  existing client request method buffers responses and needs review for that use.
- Use an explicit destination and publish the artifact only after a complete, validated response.
  Define overwrite behavior and remove temporary partial files after failures.
- Add synthetic contract fixtures and focused tests once response shapes are verified. Do not
  label guessed CSV modes, column sets, or headers as provider evidence.
- Assess central cross-tool playbook impact when the command and artifact contract are defined.
  This discovery document changes no commands, artifacts, schemas, or workflow behavior.

Next dependency: obtain the exact export-option documentation or a sanitized description of the
options observed in the API interface. No tenant requests were made during discovery.

See [Results CSV Export roadmap](ROADMAP.md#results-csv-export).
