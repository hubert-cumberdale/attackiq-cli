# Provider Schema Adoption

Adopted in unreleased development on 2026-12-05 with an explicit unsupported-workflow policy.
The bundled OpenAPI file matches the supplied provider source byte for byte:
SHA-256 `853546633cd4f3a1f4df8efb1c211d027332908233707af22c38d161aca00e5d`.
It indexes 222 operations across 187 paths. This does not publish a release or change the
production-ready release or the immutable non-GA candidate.

The earlier [compatibility review](API_SPEC_COMPATIBILITY_REVIEW.md) remains the historical
comparison with the previous bundle. Unanswered questions in that review are handled by the
explicit limits below rather than by retaining the old runtime schema. An omitted declaration
does not prove server removal; the CLI declines workflows that depend on that declaration.

## Supported and Unavailable Workflows

| Surface | Adopted behavior |
| --- | --- |
| Operation discovery and generic calls | Use the supplied provider's IDs and declared inputs. The collection ID `v1_assets_retrieve` is distinct from detail ID `v1_assets_retrieve_2` |
| Asset detail CLI/service/TUI reads | Use `v1_assets_retrieve_2` only when bound to GET `/v1/assets/{id}` with the required path input. A compatible older schema can still use its reviewed detail ID at that same path |
| Asset lists, TUI inventory, and Platform API asset/parity paths | Fail locally with an unsupported-schema error. The old list ID is absent, and the new collection lacks the JSON/paging contract required by these wrappers |
| Blueprint lists | Fail locally because the blueprint collection binding is absent. No replacement route is invented |
| Omitted filters | All 91 omitted names across 11 GET operations fail before HTTP. Shared transport checks also cover handwritten service/export requests, including false-valued filters. Generic calls retain schema-based coercion and parameter errors |
| Template creation with a blueprint | Builders, shared plans, TUI previews, services, and generic calls reject the undeclared blueprint input, including form and file fields. Template creation without a blueprint remains available. Permissive additional properties do not bypass this workflow policy |
| Scenario/template metadata CSV exports | Fail before collection or output publication because the scenario type, technique tags, and platform fields are not declared. This applies to the CLI and the corresponding export scripts |
| Scenario/template JSON exports | Remain available with supported queries. Optional enrichment may leave undeclared metadata unset; returned data does not certify complete metadata or reconciliation coverage |
| Reconciliation planning | Remains offline. Missing structured tags/platforms remain gaps and fail strict coverage checks |
| Reconciliation apply | Fails during backend construction because test-membership filtering by `scenario_master_job_id` is undeclared. No assessment/test creation or membership mutation occurs first |
| Result summaries | Keep numbered CLI/TUI views and explicit cursor-view errors. The omitted summary tag filter is rejected before HTTP |
| API-generated CSV exports | No new export command, job orchestration, or automatic download is introduced. Low-level generic calls remain explicit API operations; their schema declarations do not certify an end-to-end CSV workflow |

Supported list/export requests retain validated JSON pagination, filter preservation, repeated-row
handling, request bounds, TLS verification, timeouts, and bounded Retry-After waits. An async-export
opt-in, including any repeated true-like value, prevents automatic replay. See
[pagination compatibility](API_PAGINATION_COMPATIBILITY.md).

Command paths and flags remain present. Compatibility depends on the selected schema. A retained
flag can therefore produce a local unsupported-contract error instead of making a request that
silently ignores it. Existing destination files are preserved on these preflight failures.

## Selecting a Different Contract

Use an independently verified compatible schema when an unavailable workflow is required:

```bash
attackiq --spec-path <compatible-schema-file> assets list --page 1 --page-size 5
```

The CLI does not merge contracts, silently restore omitted filters, substitute API versions, or
fall back to old routes. Asset detail selection checks the exact path for either reviewed ID.
Schema cache format version 3 invalidates old in-process identities; source-content hashes also
distinguish the adopted file from its predecessor.

Full OpenAPI sources with absent or opaque body/response declarations do not gain workflow
capabilities by omission. Metadata exports and blueprint plans require their declared fields;
removing a declaration cannot bypass those checks. Minimal internal operation fragments retain
their existing untyped behavior and do not establish provider support.

Generic-call form files close on dry-run completion, preflight failures, and normal request exits.
Partial form-file parsing closes files already opened before reporting the invalid argument.
Optional disk-cache read failures fall back to the readable schema source.

The supplied schema relaxes several request object constraints. The
[request-validation review](API_SPEC_COMPATIBILITY_REVIEW.md#request-validation-review) describes
the local consequences and existing tag/read-only validation limits. This adoption does not claim
full OpenAPI request/response validation or prove that a deployed server accepts every local dry run.

## Evidence and Remaining Work

Implementation review on 2026-12-06 closed four gaps: missing full-schema metadata could bypass
capability checks; generic-call form/file fields could bypass the blueprint policy; oversized
legacy continuation markers escaped the URL length bound; and an optional cache metadata-read
failure could abort a valid source load. Regression cases reproduce those failures and verify
controlled errors, unchanged destinations, no client construction for forbidden inputs, and file
closure on dry runs, rejected inputs, and partial parsing.

The follow-up full quality gate passed **2,672 tests and 47 subtests**, including Ruff, mypy,
dependency/release governance, public safety, secret scanning, public-mirror dry run, contracts,
architecture, source/rendered links, deep-dive checks, and strict MkDocs. The schema bytes and
documented unavailable-workflow policy are unchanged. Required cross-tool reviewer acceptance
remains separate from these local checks.

Local adoption validation on 2026-12-05 passed the full quality gate: **2,649 tests and 47
subtests**, Ruff, mypy, dependency/release governance, source/wheel public safety, secret scanning,
public-mirror dry run, MCP/CLI/GA contracts, architecture boundaries, source links, deep-dive
checks, strict MkDocs, and rendered links. Source auditing confirmed the exact provider hash,
222 unique indexed operations, and all 271 local reference targets resolving. Relevant CLI help
surfaces and the request-contract extract check also passed. No live provider call was made.

Request-schema extracts retain provenance hashes and structural constraints without provider
examples or prose. The old request extract and omitted-query fixtures preserve regression evidence
for compatible overrides; ordinary tests require no workstation copy of either full source.
`scripts/check_api_spec_request_contracts.py` verifies the adopted file against its reviewed extract.

The [provider intake](API_SPEC_PROVIDER_INTAKE.md) remains the question ledger for future restoration
of unsupported capabilities. The [CSV delivery review](RESULTS_CSV_EXPORT_CONTRACT.md) still records
conflicting job envelopes and absent CSV media/completeness/download-origin guarantees. Those gaps
do not prevent this conditional schema adoption, but they do prevent claiming an implemented CSV
delivery contract.

On 2026-12-07 the operator deferred API-generated CSV implementation and directed other
development to proceed without the missing provider answers. The
[vendor feature request draft](RESULTS_CSV_EXPORT_CONTRACT.md#vendor-feature-request-draft)
records the requested contract; submission is not recorded. This deferral preserves the adopted
schema and explicit unsupported-workflow policy.

Cross-tool playbook impact: callers must handle unsupported metadata exports, removed filters, and
unavailable reconciliation apply as local failures. The central playbook compatibility review was confirmed on
2026-12-08; see the [acceptance record](RELEASE_V0_2_0.md#qualification-and-remaining-gates).
Validated workflow pins remain unchanged. No publication is authorized by this adoption.
