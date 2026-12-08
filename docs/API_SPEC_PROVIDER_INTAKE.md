# API Spec Provider Evidence Intake

Updated: 2026-12-05. Status: the supplied attackiq-api.yaml is the available provider reference,
and its content hash was rechecked against the compatibility review. Its declared contracts are
provider evidence. The remaining T2 questions concern declarations it omits or contradicts.
Those questions now limit supported workflows in the adopted bundle; they no longer block schema
installation. See the [adoption record](API_SCHEMA_ADOPTION.md) for the authorized conditional
adoption and explicit local failures. This document prepares the evidence request; it does not
send one.

The [compatibility review](API_SPEC_COMPATIBILITY_REVIEW.md#evidence-and-method) identifies both
source hashes and inventories every omission. The adopted provider source is the runtime contract. The prior bundled declarations remain
regression evidence for compatible overrides. No omitted
filter is restored by guesswork, deprecated, or treated as proven unsupported by the server.

## Offline Evidence Completed

| Surface | Regression evidence | Practical limit |
| --- | --- | --- |
| All 91 omitted queries across 11 GET operations | `tests/test_api_spec_omitted_queries.py` exercises bundled type coercion, old-contract CLI dry runs, and candidate CLI rejection before HTTP for every name | A client rejection proves a declaration mismatch, not server removal or changed filter semantics |
| Frozen query contracts | `tests/fixtures/api_spec_omitted_queries.json` retains sanitized query-only structural subsets and both source hashes; tests check bundled source identity and declarations | Candidate subsets are reviewed offline evidence, not a replacement schema or a deployment assertion |
| Query allowlist edge case | Separate tests cover no declared query names, where generic `call` forwards unlisted values without schema coercion | None of the actual 91 omissions has an empty candidate query-name set; stripping declarations is not an approved workaround |
| Scenario exports and summaries | `tests/test_api_spec_payload_contracts.py` checks present/omitted type, tags, and platforms plus object, encoded-object, null, and non-object descriptions | Empty export cells do not certify complete data or coverage |
| Reconciliation | Synthetic structured technique/platform metadata produces an exact match; absent tags/platforms produce gaps and fail strict reconciliation | A name containing a technique/platform cannot replace structured metadata; scenario type alone is not a matching prerequisite |
| Template creation | CLI builder with strict local validation, shared plan, TUI preview, and mocked service request agree with and without blueprint under both schema fragments | The candidate permits extra properties, so strict local validation accepting blueprint does not prove server acceptance |
| Request validation | 146 cases compare the bundle with a sanitized structural extract of nine operations from the supplied provider file; a separate checker verifies its source hash and exact projection | Declared constraints establish local validation effects, not acceptance by a deployed service; response and omitted-filter questions remain separate |

Payloads in `tests/fixtures/api_spec_payloads.json` are handwritten synthetic examples. The request
schema fragments contain structural constraints only. No tenant requests, export jobs, provider
outreach, or downloads are needed to run these regressions. Query CLI success cases are dry runs;
service POST coverage uses `httpx.MockTransport` and performs no external write.

These tests record current behavior and expose future drift. They do not widen accepted query
names or prove server behavior. The later adoption uses explicit unsupported-workflow errors;
see the adoption record for its runtime changes.

## Omitted Query Evidence Ledger

Every query name listed in the audit's [direct operation inventory](API_SPEC_COMPATIBILITY_REVIEW.md#direct-operation-change-inventory)
and the fixture's `omitted_queries` entries inherits its operation row's pending status below.
This avoids duplicating the 91-name inventory. Each individual name needs an explicit provider
answer; a route-wide answer is sufficient only if it enumerates every affected name and its policy.
The supplied schema does not declare these omitted names. Their server-side behavior remains
unconfirmed. Their adopted disposition is **unsupported locally**: calls requiring any of these
names fail before HTTP; a compatible override must explicitly declare its supported inputs. The counts sum to 91.

| Question ID | GET path | Omitted queries | Existing use to preserve pending evidence | Required provider answer |
| --- | --- | --- | --- | --- |
| Q01 | `/v1/assessments` | 11 | Assessment CLI/export/TUI filters, including blueprint, asset-group, tag, and scheduling-related selectors | Supported names, types, comma/list serialization, enum/boolean behavior, and any documented replacement |
| Q02 | `/v1/assets` | 21 | Asset CLI/service/TUI filters and paging; T1 already rejects the candidate's incompatible binding | JSON envelope, retained selectors, paging/search/ordering support, and version policy; the collection/detail IDs themselves are declared in the supplied file |
| Q03 | `/v1/emm/edr_scan_schedules` | 2 | `enabled` and `schedule_type` from the schedule wrapper | Whether both still filter results, including false and all currently declared schedule types |
| Q04 | `/v1/mssp/public/partner/key` | 1 | Generic `call` filter `redeemed_by` | Supported identity type and filter semantics or explicit deprecation |
| Q05 | `/v1/phase_results` | 12 | Generic filters for identity, timestamps, outcome, phase, and result relations | Status and semantics of every omitted selector; distinguish `result_summary` from retained `result_summary_id` |
| Q06 | `/v1/results` | 2 | Existing summary `tag_id` query and generic `project_tags` query | Supported tag selectors, combining/serialization behavior, and relationship to export filters |
| Q07 | `/v1/scenarios` | 6 | Scenario CLI/service filters, including incremental timestamp selection | Supported selectors, timestamp/timezone behavior, platform/hierarchy semantics, and any version differences |
| Q08 | `/v1/tagged_items` | 2 | Generic `tag_id` and `tagset`; tag attachment currently uses retained `tag` | Exact relationship and support for each name; do not silently substitute `tag` for a different selector |
| Q09 | `/v1/test_scenarios` | 13 | Reconciliation apply reads use `scenario_master_job_id`; generic calls expose the other omitted filters | Confirm all names, especially test membership scoping, without silently broadening reads |
| Q10 | `/v1/tests` | 3 | Generic template-test and hosted-agent selectors | Support for template-test filtering and both hosted-agent booleans, including false |
| Q11 | `/v1/unified_mitigations` | 18 | Generic calls; the summary wrapper uses the separate relations endpoint | Per-name support and semantics; do not apply this omission to the relations wrapper's retained filters |

The asset query regression deliberately uses the operation IDs actually bound to the collection
in each source, so I1 does not mask I3. T1 continues to reject that candidate binding in asset
wrappers. Candidate rejection tests run without `--dry-run` and prohibit constructing a client;
rejection itself must stop the request. Bundled dry runs verify that valid typed values remain
accepted. Malformed integer/number/boolean/array inputs retain their existing local validation.
String formats and enums are not promoted to new validation guarantees by these tests.

## Route, Input, and Projection Questions

| Question ID | Missing or conflicting evidence | Required resolution before capability restoration |
| --- | --- | --- |
| R01 | Blueprint collection and its serializer/envelope disappear | Explicit supported method/path/ID and response contract, or documented removal/version availability with a reviewed unavailable-command policy; T1 already supplies a local unsupported outcome |
| R02 | Template-creation `blueprint` input disappears from prose/example/schema | Confirm acceptance, rejection, ignoring, or replacement, its type and compatibility/version policy, and payloads with/without it; permissive additional properties do not settle this |
| R03 | Asset collection declares no body while consumers require JSON `results` and pagination | Correct bound response media/schema and complete paging/filter declarations; `/v2/assets` repeats the incomplete collection declaration and is not an established replacement |
| R04 | Scenario read schema omits 17 properties | Resolve every property in the audit's `ScenarioSerializerRead` row, especially type, tags, platforms, model, and timestamps; define null/absent/encoded description behavior and v1/v3 differences |
| R05 | Reporting timelines disappear from v1 and appear in v3 | Explicit migration/deprecation and version/filter/response equivalence evidence for both timeline routes; no automatic version substitution |
| R06 | Partner SSO descriptions and request schemas change | Confirm immutable signing-policy behavior, create/update defaults, null certificate/metadata behavior, and whether company/body omissions are intentional |
| R07 | Partner customer activation success/error statuses change | Confirm 200 versus 201 and 400 versus 404 behavior, with no guessed body contract |

R04 covers all omitted scenario fields in the canonical audit row; each needs a keep/adapt/deprecate
decision supported by evidence. The synthetic regressions cover known consumers, not all possible
provider payloads. Other component relaxations remain part of T4's validation review.

Paging/cursor/count/load-control questions remain in compatibility task T3. Results export
selectors, accepted-job/list envelope contradictions, CSV media/completeness, ownership, expiry,
and download origins remain in the [CSV contract evidence checklist](RESULTS_CSV_EXPORT_CONTRACT.md#evidence-needed-before-implementation).
They are not resolved by this intake or the synchronous JSON regressions.

## Accepting a Provider Answer

For each question and affected query/property, record:

1. The authoritative artifact/reference, API version and applicability, source date, reviewer,
   and a content hash for a corrected local schema. Keep private identities and source locations
   outside Git; retain a sanitized reference and structural facts here.
2. The exact method/path, operation ID, parameter location/type/requiredness/serialization, request
   input or response status/media/shape being established. Explicitly distinguish supported,
   removed, replaced, undocumented, and unknown behavior.
3. A per-item keep/adapt/deprecate decision and the focused fixture/test updates needed. For
   silent-ignore behavior, state how the CLI will avoid reporting a filtered result as trustworthy.
4. A reviewed synthetic example or minimal structural fixture for each accepted shape, including
   missing/null/error outcomes and filter false/empty/multiple values where relevant. Do not retain
   raw tenant responses, downloads, signed URLs, credentials, or observed identifiers in Git.
5. Any public command/output/retention or cross-tool sequencing impact, plus its documentation and
   review dependency. Do not mark T2 complete until every P1-P3/I3 item has an explicit resolution;
   resolve the additional T2 questions above before treating their candidate changes as supported.

A newer filename, a permissive schema validator, a passing mock test, or an absent declaration is
insufficient evidence on its own. If the answer remains ambiguous, keep that item pending and the
current unsupported-workflow outcome in place. Future source changes require a new review before
restoring a capability.

No cross-tool playbook impact for this offline increment: it adds regression evidence and an intake
checklist while preserving command syntax, runtime schemas, accepted queries, artifacts, and
workflow sequencing. Provider-driven changes still require their own impact assessment.
