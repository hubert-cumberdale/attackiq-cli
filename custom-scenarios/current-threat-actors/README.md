# Current campaign assessments

This directory builds three isolated AttackIQ assessment definitions with three
tests each. Research was refreshed on October 5, 2026. The PeopleSoft probe includes
the September 2026 encoded `/%50SEMHUB/` variant. Source dates, citations, analyst
ATT&CK mappings, telemetry, limitations and cleanup are in [content.py](content.py),
with a reviewable [research matrix](research-matrix.csv).
Actor labels identify reported campaign behavior; ShinyHunters branding can span
different clusters and does not establish one stable organization's attribution.

The current content is 28 benign surrogates. Local smoke checks validate package
imports, bounded actions, HTTP probes, sinkhole requests, synthetic compression
and cleanup. They do not establish native prevention or detection coverage.
MFA/OAuth changes, SaaS downloads, SSH spraying, Java process ancestry, AD group
changes, Teleport installation, VMDK manipulation, NTDS extraction and ransomware
are represented by explicitly named rehearsals or synthetic artifacts. Native
modules require separately verified targets and supporting telemetry.

All uploaded models start with closed safety gates. Assessments have no default
targets or schedules. Existing catalog EBS exploit, WinRM, NTDS and DragonForce
modules are retained as gated candidates in the manifest, rather than attached to
an incomplete range. Actual DragonForce samples and the historical 48-scenario
template are excluded. Shared catalog models are never edited.

## Build and resume

Run from the repository root. Set `RUN_DIR` to a private directory outside Git and
`WIZARD_RUNTIME` to a validated Scenario Wizard runtime bundle. Keep packages,
wheelhouses, raw responses, credentials and evidence outside version control.

```sh
.venv/bin/python custom-scenarios/current-threat-actors/build.py \
  --cli .venv/bin/attackiq --runtime-bundle "$WIZARD_RUNTIME" \
  --output "$RUN_DIR"
```

The first pass records create previews. After inspecting those plans, use `--apply`
to generate and package source. The compression module requires a separately
verified, pinned `zstandard==0.25.0` wheel supplied using `--extra-wheelhouse`.
Dependency packaging must use the Wizard's offline `--no-index` path. Package
review checks closed defaults, tracker identity, source profile and unique phase
names before upload previews are saved.

```sh
.venv/bin/python custom-scenarios/current-threat-actors/tenant.py \
  --cli .venv/bin/attackiq --directory "$RUN_DIR" --template-id "$EMPTY_TEMPLATE_ID"
.venv/bin/python custom-scenarios/current-threat-actors/tenant.py \
  --cli .venv/bin/attackiq --directory "$RUN_DIR" --template-id "$EMPTY_TEMPLATE_ID" \
  --upload-content --apply
```

Tenant assembly previews and checks every mutation. It records owned assessment,
test, scenario and instance IDs atomically and refuses unowned name collisions.
Set `EMPTY_TEMPLATE_ID` to an approved empty template in the selected tenant;
assembly verifies its identity and zero-test inventory before previewing or applying changes.
Uploads are checked against exact name, tracker UUID and archive fingerprint.
An upload that times out is recovered only if the catalog matches all three;
the recovery is recorded separately from an HTTP success response. Upload response
timeouts use the CLI-supported 120-second limit.
Only instance `model_json` and ordering are patched. Final verification requires
exactly three tests per assessment, expected scenario counts and closed gates.
No execution, targeting or scheduling command is issued by this script.

[tagging.py](tagging.py) resolves all existing actor/year, platform, ATT&CK and
benign/synthetic tags from a complete current taxonomy export. Missing or ambiguous
tags stop recovery; create them separately with the existing reviewed tag workflow.
The helper verifies all 28 owned scenario identities against saved names, template
IDs, tracker UUIDs and archive fingerprints, then reads every relation page.
It previews each missing association with `attackiq scenarios tag` and validates
the operation, scenario ID, tag ID and request body before any apply.

```sh
.venv/bin/attackiq call v1_tags_list --param page_size=2000 --param page=1 \
  --timeout 120 --output "$RUN_DIR/taxonomy-page-1.json"
.venv/bin/python custom-scenarios/current-threat-actors/tagging.py \
  --cli .venv/bin/attackiq --directory "$RUN_DIR" --taxonomy "$RUN_DIR/taxonomy.json"
```

After collecting the complete taxonomy, run the helper to generate private
`tagging-recovery-preview.json` and individual CLI previews, then inspect them.
Collect every taxonomy page using the same filters and increasing `page`, then
combine its raw `results` into `taxonomy.json` with the matching total `count` and
`next: null`. Use the raw operation because `tags list` summarizes away tag-set
fields needed for identity resolution. A partial taxonomy stops recovery.
Add `--apply` to the same helper command only after review. Historical bulk
requests require terminal tenant audit or support evidence before new writes;
stable counts or a client timeout do not establish that the request has ended.
For each private `tag-bulk-*-body.json`, record an entry in the private
`tagging-bulk-status.json` object's `requests` array with `body_sha256`, terminal
`status` (`finished` or `failed`), `source` (`tenant-audit` or `support`), case/audit
`reference`, `evidence_file` and its `evidence_sha256`. The evidence must identify
the corresponding request and establish its terminal status. Hash the original
body bytes and retain the reviewed evidence file; progress snapshots are insufficient.

Apply uses one association at a time, HTTPS with TLS verification, a 120-second
request timeout and the CLI's existing no-POST-retry behavior. Before each write,
the helper atomically saves a pending operation in private
`tagging-recovery-ledger.json`; a kernel lock prevents overlapping drivers in the
same run directory. Keep one authoritative run directory per campaign. On an
uncertain outcome or restart it performs read-only checks at 30-second intervals
for up to 15 minutes. Only confirmed readback clears the pending operation.
An unresolved operation stops further writes and is never automatically retried.
Final verification requires all 236 expected pairs across all 28 scenarios and
preserves tags observed before recovery. The existing tagging state, verification
receipt and review checkpoint are updated privately. A preview is not a completion
receipt. This helper requires a Unix environment for its kernel file lock.

[tag_worker.py](tag_worker.py) is a read-only progress monitor. It checks all relation
pages every 30 seconds, stops after 15 minutes without progress or a four-hour
deadline, and writes private `tag-worker-status.json`. It cannot restart the
tagging driver or submit writes. Complete counts still require the driver's full
identity and association verification.

Use the generated compression scenario's `venv/bin/python` for [smoke.py](smoke.py)
because it contains the pinned compression library and FSF dependencies:

```sh
"$SCENARIO_PYTHON" custom-scenarios/current-threat-actors/smoke.py --directory "$RUN_DIR"
.venv/bin/python -m pytest custom-scenarios/current-threat-actors/tests -q
.venv/bin/ruff check custom-scenarios/current-threat-actors
```

## AWS and vendor prerequisites

[aws_foundation.py](aws_foundation.py) generates an isolated network template for
the selected personal AWS profile in `us-east-1`. It creates a VPC, private subnet,
local route table and restricted role security groups. It contains no compute,
NAT, internet gateway, public address or interface endpoint. This foundation is
not a working range: application deployment, agent installation, controlled
artifact transfer and management connectivity need a reviewed deployment stage.

Before deployment, validate the template and inspect a CloudFormation change set
for exactly its expected resources. Record the created stack ARN privately, verify
role-group egress and local-only routes, then delete that exact owned stack when
idle. Confirm `DELETE_COMPLETE` and no remaining tagged VPC. Stopping instances
does not remove storage charges; delete disposable stacks, volumes and snapshots
after preserving required evidence. Do not delete unrelated personal resources.

PeopleSoft PUM images require entitled My Oracle Support access. EBS media and
trial rights must be checked against the actual vendor download terms. Oracle
Database free editions alone do not supply PeopleSoft or EBS application images.
See [PeopleSoft image documentation](https://docs.oracle.com/en/applications/peoplesoft/peopletools/8.63/change-assistant-and-update-manager/understanding-update-tools.html)
and the [EBS installation guide](https://docs.oracle.com/cd/E79783_01/current/acrobat/122oaig.pdf).

[Workstation and Fusion are free](https://blogs.vmware.com/cloud-foundation/2024/11/11/vmware-fusion-and-workstation-are-now-free-for-all-users/).
[Free ESXi](https://knowledge.broadcom.com/external/article/399823/vmware-esxi-80-update-3e-now-has-a-Free-Hypervisor)
cannot supply the managed vCenter/API workflow in this campaign. Verify eligible
[VCP home-lab licensing](https://blogs.vmware.com/cloud-foundation/2025/04/14/free-home-lab-licenses-for-vmware-certified-professionals/)
or evaluation rights for the full stack. AWS documents nested virtualization
using [KVM or Hyper-V](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/amazon-ec2-nested-virtualization.html);
an ESXi-on-EC2 stack is not established by that documentation. A separately
approved physical/home-lab vSphere target may be needed.

No AWS credits have been established for the selected account. A resource's
Free Tier eligibility flag does not establish this account's remaining benefit.
Paid Oracle/Windows compute needs an explicit spending limit and a resource plan.

## New SaaS tenants

```sh
.venv/bin/python custom-scenarios/current-threat-actors/onboarding.py --directory "$RUN_DIR"
```

This prepares ten synthetic Salesforce records, synthetic documents and an email
fixture, plus an empty tenant inventory. It creates no accounts and sends no mail.
An owner must complete signup, identity verification and vendor terms, then record
tenant IDs, dedicated `aiq-canary-` identities and credential references privately.
Keep passwords and MFA challenges out of manifests and chat.

Use the inventory's official signup links for Microsoft 365, Salesforce, DocuSign
demo and a dedicated Slack workspace. Verify
[Microsoft developer eligibility and billing verification](https://learn.microsoft.com/en-us/office/developer-program/microsoft-365-developer-program)
before relying on an E5 sandbox. Salesforce Developer Edition is distinct from a
licensed sandbox. Verify each subscription's usable telemetry; Slack's
[audit logs require Enterprise](https://slack.com/help/articles/360000394286-Audit-logs-in-Slack).
Absence of a paid audit feature is a coverage limitation, not a successful
detection test. Seed only the generated fixtures, with no external recipients.

## Native execution and evidence gates

1. Provision licensed disposable targets, register active agents and collect
   explicit owned asset IDs. Verify snapshots, clock synchronization, synthetic
   data, private sinkholes, TLS and log forwarding. Capture current private
   evidence for every assertion passed to [preflight.py](preflight.py).
   Verify the agent's Python version and architecture against bundled native
   dependencies; the current compression wheel targets Linux x86_64 CPython 3.12.
2. Review each native module against its cited behavior. Validate cleanup and
   bounded outputs. Approve high-fidelity modules in writing with verified
   snapshots; do not enable actual malware or exploits through these surrogates.
3. Retrieve each test-scenario instance and preview its parameter changes using
   `attackiq call v1_test_scenarios_partial_update --dry-run`. Assign dedicated
   assets with `attackiq assessments update-defaults` only after reviewing its
   first-class mutation preview. Never change a shared catalog scenario.
4. Run benign native scenarios individually, then the complete assessment. Export
   definitions, tests, phase results and logs privately using the existing
   `attackiq export`, `attackiq results` and `attackiq validation-results` commands.
   Use CLI help for their required result IDs and filters.
5. Score prevention and detection separately. A completed detect-only scenario
   needs an actual alert and supporting native telemetry within 15 minutes.
   Every `Not Prevented` outcome needs an owner, remediation record or explicit
   accepted gap. Synthetic rehearsals are excluded from native scoring.
6. Verify cleanup of canary membership, MFA/OAuth grants, services, markers,
   archives, disks and test files. Tune detections, rerun and retain before/after
   evidence. Delete idle disposable infrastructure and cancel expiring trials.

The private build manifest tracks IDs, fingerprints and remaining gates. Baseline
and remediation runs remain pending until the native range and SaaS tenants exist.
Actor, year, ATT&CK, platform and safety metadata are retained in source and
package manifests; the private tagging verification records tenant association
completion separately.
