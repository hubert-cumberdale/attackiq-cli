# v1.1.0 GA Gate 5 Readiness Checklist

Status: historical. The rollout was deferred on 2026-09-02 before Gate 5 began. This checklist is
retained as readiness evidence only and is not an active authorization path.

The checklist below was written to prepare a separately authorized 14-day production rollout for the
immutable `v1.1.0` candidate. It is a public-safe readiness template, not a rollout execution
record. Completing this document, its pull request, a schedule, or an external readiness review
does not contact a tenant, authorize day 0, start the 14-day clock, or promote the candidate to GA.

Keep the completed operational record in the approved enterprise system. Do not add names,
tenant URLs or identifiers, credentials, raw responses, local paths, detailed escalation contacts,
or approval evidence to git.

## Status Boundary

Gate 5 has two distinct states:

1. **Ready to start:** every readiness item below is complete in the external record, the readiness
   change has review clearance and passing CI, and the candidate invariants still match.
2. **In progress:** after readiness is complete, the authorized release owner issues a separate,
   explicit rollout-start authorization and the production operator begins the day 0 roster. The
   day 0 UTC timestamp starts the consecutive 14-day clock.

Until both the complete external record and explicit rollout-start authorization exist, record
Gate 5 as **not begun**. Never infer authorization from candidate publication, this checklist, a
calendar entry, a pull-request approval, or a previously approved non-production soak.

## Current Public-Safe Disposition

On 2026-07-22, the approved external enterprise record was marked **ready to start**. The
public-safe aggregate evidence is recorded in `docs/MAINTENANCE.md`. Gate 5 remains **not begun**:
no rollout-start authorization has been issued, no actual day 0 timestamp exists, no tenant roster
has run, and `v1.1.0` remains an explicitly non-GA prerelease. The 2026-09-02 deferral supersedes
the ready-to-start disposition without changing that historical evidence.

The unchecked boxes below remain the reusable external-record review template; they do not
represent the completed record's private checkbox state. Identities, tenant details, schedules,
contacts, retention coordinates, and approval artifacts remain exclusively in the approved
enterprise system.

## Candidate And Change-Control Preconditions

Record the following checks in the external record without copying private coordination details
into git:

- [ ] Candidate version is exactly `v1.1.0`.
- [ ] Private annotated tag object is `9f1d8db307b8f694818d1a3c74c0782333be519e` and resolves
      to source commit `55f87cfae9996a55b940f02b39e905d56959a7b0`.
- [ ] Public lightweight tag and public `main` resolve to
      `f84bc8c9a61abcb8561bba30e8c3a33e87b42a91`.
- [ ] Private-source and public GitHub releases are both prereleases, are not drafts, and have no
      attached assets.
- [ ] Neither `v1.1.0` tag has moved or been replaced, and no release has been promoted to GA.
- [ ] The approved rollback release is `v0.1.27`; the rollback owner has completed the offline
      rehearsal in `docs/PRODUCTION_OPERATOR_RUNBOOK.md`.
- [ ] Readiness PR #170 has review clearance, no unresolved review threads, and passing Python
      3.10, 3.11, 3.12, and 3.13 CI; it merged as
      `ceb28cf6b1d5faa933f617519de8f58259c54971`.
- [ ] Post-merge CI run `29943924086` passes the same Python 3.10-3.13 matrix before
      rollout-start authorization.

Stop readiness or rollout if a reviewed candidate ref or release property changes, a required
check fails, or the roster no longer matches this checklist. Never move or replace either
`v1.1.0` tag to correct a finding.

## External Accountability And Authorization

The external record must assign all of the following before rollout-start authorization:

- [ ] Release owner.
- [ ] Production operator.
- [ ] Security reviewer.
- [ ] Rollback owner.
- [ ] Escalation path, including the approved coordination channel and response expectations.
- [ ] Stop authority, including who may stop the rollout immediately.
- [ ] Restart authority, including the approvals required to resume after an authorized stop.

The external record must also contain the approval evidence for those assignments and for the
later rollout start. Public evidence may state only that the assignments and authorization were
complete; it must not identify the people or expose detailed escalation contacts.

## Tenant, Schedule, Retention, And Incident Controls

- [ ] Exactly one production tenant is approved, and its URL and identifiers appear only in the
      external record and approved runtime configuration.
- [ ] A UTC schedule is approved for checkpoints on days 0, 7, and 14. The scheduled day 0 does
      not become the actual day 0 until explicit rollout-start authorization and the first roster
      execution.
- [ ] The retention policy defines the approved storage location, access controls, retention
      duration, and deletion date for raw tenant output and dry-run plans.
- [ ] The retention policy separately defines how long the redacted aggregate rollout record is
      retained.
- [ ] Incident thresholds and severity ownership are recorded. At minimum, stop immediately for
      any Critical or High incident, credential exposure, unintended write, `--apply` use, TLS
      verification failure, roster or page-size violation, release-integrity failure, or
      rollback failure.
- [ ] The stop-and-escalate procedure preserves only the evidence allowed below, leaves both
      releases as prereleases, and requires a new patch candidate plus a fresh 14-day clock when
      Gate 5 fails.

An authorized stop does not require consensus. A restart requires the approvals assigned in the
external record and is prohibited when the GA graduation policy requires a new patch candidate.

## Governed Rollout Roster

The Gate 5 roster is the exact 11-command plan generated by `scripts/live_smoke.py`. The broader
standard-workflow examples in the production operator runbook are not part of Gate 5.

| Category | Count | Governed commands |
| --- | ---: | --- |
| Configuration | 1 | `config validate` |
| Local spec | 1 | `spec list` with limit `3` and the bounded public fields |
| Read-only | 5 | Page 1 of `tags list`, `scenarios list`, `assets list`, `assessments list`, and `tests list` |
| Fake-ID dry-run | 4 | `assessments create`, `tests create`, `tests add-scenarios`, and `assessments run` call plans using only harness-owned fake UUIDs |

Before rollout-start authorization, run only the offline plan inspection:

```bash
.venv/bin/python scripts/live_smoke.py --dry-run
```

- [ ] The offline plan reports 11 commands in the categories and counts above.
- [ ] Every read-only list command uses page 1 and a page size no greater than 5.
- [ ] Mutation commands use only the harness-owned fake UUIDs and remain dry-run call-plan
      generation.
- [ ] The plan contains no `--apply`; `--apply` is absolutely prohibited throughout Gate 5.
- [ ] Live execution will use an effective `https://` base URL with TLS verification enabled.
- [ ] The live-smoke output directory is outside git and covered by the approved retention policy.
- [ ] No lab health gate, additional wrapper, detail lookup, export, backup, TUI workflow,
      high-volume activity, or tenant-specific mutation is added to the roster.

Do not set `ATTACKIQ_LIVE_SMOKE=1` or run the live roster while preparing readiness. Live execution
belongs to the later, explicitly authorized Gate 5 record.

## Public-Safe Evidence Fields

The tracked or public evidence boundary is limited to:

- version;
- public commit;
- UTC checkpoint timestamps;
- command categories;
- aggregate results;
- incidents; and
- rollback status.

Before sharing any evidence publicly, confirm it contains none of the following:

- [ ] Credentials, tokens, cookies, authorization headers, or signed URLs.
- [ ] Tenant URLs, tenant identifiers, operator identities, or target object identifiers.
- [ ] Raw responses, record-level results, request payloads, screenshots, or tenant data.
- [ ] Local paths, internal storage coordinates, detailed escalation contacts, or approval
      artifacts.

Use category-level pass/fail status and aggregate counts only. Keep raw live-smoke outputs and the
filled external authorization record outside git.

## Readiness Decision

The external record may mark **ready to start** only when every item above is complete and the
security reviewer confirms record completeness, evidence redaction, release invariants, rollback
results, roster scope, and the public evidence boundary. Record readiness approval separately from
these execution fields:

- explicit rollout-start authorization;
- actual day 0 UTC timestamp;
- day 7 and day 14 checkpoint results; and
- final Gate 5 outcome.

If any authorization field is incomplete, a reviewed ref moves, a required check fails, or the
roster exceeds the governed scope, the only allowed decision is **not ready**. Gate 5 remains
**not begun**, and `v1.1.0` remains explicitly non-GA.
