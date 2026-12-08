# EASM initial-access scenarios

This workspace contains 15 fail-closed, non-exploitative custom scenarios that turn
EASM product and version observations into AttackIQ assessment coverage. The six
original scenarios were replaced by 2.0.0 packages; nine new Cisco, Exchange, and
FortiGate scenarios were added as 1.0.0 packages. Legacy tenant uploads are retained.

`profiles.json` is the single source of truth for product aliases, immutable advisory
matrices, prerequisites, request shapes, advisory URLs, tags, and package versions.
`profile_tools.py` generates the displayed affected/fixed text from those same
matrices, while [easm_safe_probe.py](easm_safe_probe.py) enforces them at runtime.
Operators cannot supply or broaden an affected range.

## Runtime safety contract

Every scenario defaults to `approved=false`. Transport is never invoked unless all
applicable gates pass:

- the target is an HTTP(S) origin, or exactly TCP/4786 for Smart Install;
- the EASM-observed product exactly matches an embedded alias;
- the observed vendor version is well formed and affected by the embedded matrix;
- required feature prerequisites are confirmed;
- the trusted-provider scenario also has an approved source zone/path.

Missing, malformed, unknown, fixed, or nonaffected versions skip without network
traffic. HTTP probes are bounded, follow no redirects, and never consume response
bodies. TCP/4786 is connect-only and sends no application bytes. The request shapes
contain no overflow material, working credentials, administrative changes, VPN
session establishment, mailbox access, or sensitive-file retrieval. A response is an
exposure signal only and does not prove exploitability.

## Coverage

- Existing, corrected: Adobe AEM hardening; Check Point CVE-2024-24919; Cisco
  ASA/FTD CVE-2025-20362 and CVE-2025-20363; Cisco Secure Email CVE-2025-20393;
  Citrix NetScaler CVE-2023-4966; Palo Alto CVE-2026-0257.
- Cisco: IOS XE CVE-2023-20198/CVE-2023-20273, Smart Install CVE-2018-0171,
  invalid-authentication management-plane exposure, and approved trusted/provider
  path reachability.
- Exchange: a safe ProxyLogon CVE-2021-26855 applicability canary, plus the
  tenant-native `GhostEmperor: From ProxyLogon to kernel mode` scenario in the Web
  Server assessment.
- FortiGate: CVE-2018-13379, CVE-2023-27997 (including FortiOS-6K7K exceptions),
  CVE-2024-21762, and CVE-2024-55591/CVE-2025-24472.

Salt Typhoon is used as threat-informed prioritization on the applicable Cisco and
Exchange custom scenarios. Descriptions explicitly avoid asserting actor use against
a tested server. FortiGate scenarios do not carry that tag.

## Reproducible generation and validation

```console
python custom-scenarios/easm-initial-access/generate_configs.py
pytest -q custom-scenarios/easm-initial-access/tests
ruff check custom-scenarios/easm-initial-access tests/test_services_tag_mutations.py
```

Scenario Wizard output and redacted API responses are intentionally ignored under
`generated/` and `responses/`. `patch_generated.py` embeds the shared runtime and the
selected immutable profile in each Wizard tree before packaging.

The idempotent tag interfaces are:

```console
attackiq tags create CVE-2024-21762 --tag-set CVE --apply
attackiq scenarios tag SCENARIO_UUID --tag CVE-2024-21762 --apply
```

## Local deployment evidence

`build_deployment_evidence.py` can regenerate a local `deployment.json` from the
redacted response files. The evidence records package checksums and versions,
template and executable scenario IDs, complete version policies, advisory URLs, tag
and tag-set IDs, final assessment memberships, and retained legacy uploads.
`deployment.json` is tenant-specific, is ignored by git, and must never be committed.

The local evidence verifies these deployment invariants:

- Edge Appliance: 13 revised/new custom scenarios, with no duplicate legacy members.
- Web Server: 10 scenarios, including revised AEM, safe Exchange ProxyLogon, and
  tenant-native GhostEmperor.
- Edge Email: unchanged at 6 scenarios.
- WAF/CDN: unchanged at 5 tests.

No assessment was executed, scheduled, or assigned an EASM target.
