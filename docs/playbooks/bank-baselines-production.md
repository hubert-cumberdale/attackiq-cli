# Bank Baselines Production Deployment Playbook

Use this playbook to create the reviewed `Windows Baseline` and `Linux Baseline`
assessments in an approved production AttackIQ deployment. The structure and scenario membership
were checked in one non-production deployment. That observation does not establish authorization,
catalog availability, agent compatibility, or detection coverage in another deployment. Review the
51 catalog IDs and the intended topology with the production owner before use.

The workflow creates configuration only. It does not assign assets or asset groups, create a
schedule, or run either assessment.

In the deployment used to develop this playbook, the synthetic scenario-driven
`attackiq assessments create` endpoint returned HTTP `403`. This is a deployment-specific
authorization observation, not a universal API restriction. The reviewed workflow uses the
OpenAPI-backed `attackiq assessments create-from-template` command with an approved empty `Custom`
template, then creates and populates all eight tests explicitly. Confirm that this template and
operation are available to the production operator; a prior successful check grants no permission.

## Expected Result

| Assessment | Tests | Scenario memberships | Duplicate scenario IDs |
| --- | ---: | ---: | ---: |
| Windows Baseline | 8 | 26 | 0 |
| Linux Baseline | 8 | 25 | 0 |
| Across both assessments | 16 | 51 | 0 |

The command-and-control tests use controlled PCAP replay scenarios for banking-relevant threats:
TrickBot, Emotet, Qakbot, and Dridex. Those scenarios require two network-reachable assets when
the assessments are eventually targeted and run.

## Production Safety Requirements

Before starting:

- Obtain the production tenant owner's approval for every `--apply` operation.
- Use an account with permission to create assessments and tests.
- Confirm that `Windows Baseline` and `Linux Baseline` do not already exist.
- Keep TLS verification enabled. Do not add `--insecure` to any command.
- Run the commands from Bash with `attackiq`, `python3`, and network access to the production
  tenant available.
- Treat the generated files as production tenant metadata. Keep them out of source control and
  retain or remove them according to the organization's evidence policy.
- Stop on any `403`, missing scenario, unexpected response, or failed verification. Do not blindly
  repeat a partially successful mutation.

The playbook is intentionally fail-closed and is not an idempotent reconciliation workflow. An
existing assessment with either target name causes the preflight check to fail.

## 1. Configure the Production Session

Set the production URL, read the token without echoing it, force TLS verification on, and create a
private evidence directory:

```bash
set -euo pipefail
umask 077

export ATTACKIQ_BASE_URL="https://production-tenant.example.attackiq.com"
read -r -s -p "Production AttackIQ account token: " ATTACKIQ_ACCOUNT_TOKEN
export ATTACKIQ_ACCOUNT_TOKEN
printf '\n'
trap 'unset ATTACKIQ_ACCOUNT_TOKEN ATTACKIQ_JWT' EXIT

attackiq config set --verify-tls --timeout 60
attackiq config validate
attackiq --version

AIQ_ARTIFACT_DIR="$(mktemp -d /tmp/attackiq-bank-baselines.XXXXXX)"
chmod 700 "$AIQ_ARTIFACT_DIR"
printf 'Evidence directory: %s\n' "$AIQ_ARTIFACT_DIR"
```

Do not put the token directly in a command argument, shell script, log, or evidence file.

## 2. Define Fail-Closed Helpers

These helpers display every dry-run plan and require the operator to type `APPLY` before the
corresponding production request is sent.

```bash
confirm_apply() {
  local plan_path="$1"
  python3 -m json.tool "$plan_path"
  local confirmation
  read -r -p "Type APPLY to send this production request: " confirmation
  if [ "$confirmation" != "APPLY" ]; then
    printf 'Stopped before apply.\n' >&2
    exit 1
  fi
}

json_id() {
  python3 - "$1" <<'PY'
import json
import sys
import uuid

with open(sys.argv[1], encoding="utf-8") as handle:
    payload = json.load(handle)

value = None
if isinstance(payload, dict):
    value = payload.get("id") or payload.get("project_id")
if not isinstance(value, str):
    raise SystemExit(f"No top-level id or project_id in {sys.argv[1]}")
uuid.UUID(value)
print(value)
PY
}

assert_empty_list() {
  python3 - "$1" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    payload = json.load(handle)

if isinstance(payload, list):
    rows = payload
elif isinstance(payload, dict) and isinstance(payload.get("results"), list):
    if payload.get("next"):
        raise SystemExit("Incomplete paginated inventory")
    rows = payload["results"]
else:
    raise SystemExit("Expected a list or a complete results envelope")
if rows:
    raise SystemExit(f"Expected no existing objects, found {len(rows)} in {sys.argv[1]}")
PY
}

create_test() {
  local assessment_id="$1"
  local artifact_slug="$2"
  local test_name="$3"
  shift 3

  local scenario_args=()
  local scenario_id
  for scenario_id in "$@"; do
    scenario_args+=(--scenario-id "$scenario_id")
  done

  local create_plan="$AIQ_ARTIFACT_DIR/${artifact_slug}-create-plan.json"
  local create_response="$AIQ_ARTIFACT_DIR/${artifact_slug}-create-response.json"
  local add_plan="$AIQ_ARTIFACT_DIR/${artifact_slug}-add-plan.json"
  local add_response="$AIQ_ARTIFACT_DIR/${artifact_slug}-add-response.json"

  attackiq tests create \
    --assessment-id "$assessment_id" \
    --name "$test_name" \
    --output "$create_plan" \
    --timeout 60
  confirm_apply "$create_plan"

  attackiq tests create \
    --assessment-id "$assessment_id" \
    --name "$test_name" \
    --apply \
    --output "$create_response" \
    --timeout 60

  local test_id
  test_id="$(json_id "$create_response")"

  attackiq tests add-scenarios "$test_id" \
    "${scenario_args[@]}" \
    --output "$add_plan" \
    --timeout 60
  confirm_apply "$add_plan"

  attackiq tests add-scenarios "$test_id" \
    "${scenario_args[@]}" \
    --apply \
    --output "$add_response" \
    --timeout 60

  printf '%s\t%s\t%s\n' "$assessment_id" "$test_id" "$test_name" \
    >> "$AIQ_ARTIFACT_DIR/created-tests.tsv"
}
```

## 3. Preflight Names and Scenario IDs

Fail if either assessment name already exists:

```bash
attackiq assessments list \
  --name "Windows Baseline" \
  --output "$AIQ_ARTIFACT_DIR/windows-name-check.json" \
  --timeout 60

attackiq assessments list \
  --name "Linux Baseline" \
  --output "$AIQ_ARTIFACT_DIR/linux-name-check.json" \
  --timeout 60

assert_empty_list "$AIQ_ARTIFACT_DIR/windows-name-check.json"
assert_empty_list "$AIQ_ARTIFACT_DIR/linux-name-check.json"
```

Resolve the approved empty `Custom` assessment template used by this workflow. Require exactly one
matching template and verify that it contains no predefined tests:

```bash
attackiq templates list \
  --template-name "Custom" \
  --page 1 \
  --page-size 200 \
  --output "$AIQ_ARTIFACT_DIR/custom-templates.json" \
  --timeout 60

CUSTOM_TEMPLATE_ID="$(
  python3 - "$AIQ_ARTIFACT_DIR/custom-templates.json" <<'PY'
import json
import sys
import uuid

with open(sys.argv[1], encoding="utf-8") as handle:
    payload = json.load(handle)

rows = payload if isinstance(payload, list) else payload.get("results", [])
matches = [
    row
    for row in rows
    if row.get("template_name") == "Custom"
    and row.get("project_name") == "Custom"
    and row.get("num_tests") == 0
]
if len(matches) != 1:
    raise SystemExit(f"Expected one empty Custom template, found {len(matches)}")

value = matches[0].get("id")
uuid.UUID(value)
print(value)
PY
)"

attackiq templates show "$CUSTOM_TEMPLATE_ID" \
  --output "$AIQ_ARTIFACT_DIR/custom-template-detail.json" \
  --timeout 60

attackiq templates tests \
  --template-id "$CUSTOM_TEMPLATE_ID" \
  --page 1 \
  --page-size 200 \
  --output "$AIQ_ARTIFACT_DIR/custom-template-tests.json" \
  --timeout 60

assert_empty_list "$AIQ_ARTIFACT_DIR/custom-template-tests.json"
printf 'Empty Custom template: %s\n' "$CUSTOM_TEMPLATE_ID"
```

Verify that all 51 reviewed scenario IDs exist in the production catalog. If any lookup fails,
stop and review the production catalog version; do not silently substitute another scenario.

```bash
SCENARIO_IDS=(
  # Windows core
  8ca3ca07-b52b-4ede-af05-ce1eb8834454
  c3e90b43-6468-4b18-87aa-f5a33f21efbb
  975ab11d-3b89-40e1-ae0c-0d8fd7a7cafe
  ffc854f4-3a08-47df-8ba7-969a9492dfe3
  ff7849eb-4845-4f3d-8657-2019a53b8095
  dbd52792-dd38-4ace-9124-dfb156b18932

  # Windows execution, discovery, defense evasion, collection, and staging
  5236708a-0137-4a42-b915-cc597fb8ba1e
  04ed47b9-145c-46f6-9434-f9f5af27a2d2
  d57336a2-6f58-443d-921b-908434912584
  fa953da8-43d9-4587-bd82-c0c03ec45cf1
  45887f21-38b8-418e-ae6b-b1e4b7316ad0
  0684d0ca-1e3f-4b17-82e9-b739f8bcd8dd
  d30be27c-0e4e-4653-a807-ba6372096331
  49ab8d00-6b5c-44dd-9d33-8222b9fc1886
  209cd89e-0d0a-4f07-841e-13b0850af6d3
  e74b708a-85de-4d1e-8b4a-32625abc21c0
  794a49c5-adf8-4fba-85b2-222bcae67ac9
  cc781e90-82d7-4ca4-85af-a02d57d9b214
  9ea215ee-07c1-4bd9-b704-800fdc9d4faa
  8344fde7-21ec-40e0-ae4f-88821eb3c4db

  # Windows persistence, privilege escalation, and banking-malware C2
  1e4cb984-0016-452b-8ca4-670708c511b5
  b4684338-1dfc-4863-b348-c5bcc12195f1
  95d3c426-b301-42d9-ad9b-010dad5ed659
  e3d94a1f-802b-4620-af53-b2eccd28428c
  519338c9-0e01-4f4b-9f96-0c1b734e35a7
  51754e3a-376d-47a7-a737-2196960ff606

  # Linux core and discovery
  9a82d3fb-d5b7-48b3-9f76-ced28f24e993
  f3f1a441-586f-4bb8-be16-d91620215470
  0974397e-a961-461b-8555-c30c1f83428f
  6a51e131-68d7-456c-b011-bb7b171f0568
  29ab11dd-a800-412b-86f1-40ebaa224ae8
  62a1b48e-7e84-4e67-94a3-bf9574b5e71e
  31e1cc4b-61ed-46fa-88d9-10de00c0b857
  2a08c4aa-11a7-4e49-b7ae-fa1192560603
  9fc82a3b-a49d-4cf8-a113-70860dffbed9
  6d43ab28-8b18-4e32-b7ea-27182b4d21d5
  260655fd-a83b-4f18-9a56-81b99693934f
  5fbb5e71-6e35-4e2c-8dc6-7ee55be563dd
  793fbe04-1846-4389-98dc-3b2d0b77b59e
  d4ab86ba-56fb-49c3-9de2-0a5a43a6a05f
  8f646da8-62a6-46c4-a320-3c2a86bbe161
  2c31b71f-02fb-46a1-ae0c-76b80f6e3453
  58061ae5-39e5-4286-ad05-6b27031a78b2

  # Linux defense evasion, collection, persistence, privilege escalation, and C2
  1902417e-d3cc-455d-8ade-beba52307c40
  6ceccec9-0aa3-4192-a5e3-e6cad8959868
  b70313c4-48f4-4320-be50-633684085925
  b8001a8e-cd5d-456c-a7da-0cf2702dcf06
  9b47c4c6-b70e-4cf6-ab2d-f210d1d1428c
  aa1003ae-eefc-40e2-a814-fb5d401a456f
  4d5d366b-158d-49dc-b8e8-f81c45ffcbc8
  a88a2ede-98bd-482b-9866-fe4fa3e8f565
)

for scenario_id in "${SCENARIO_IDS[@]}"; do
  attackiq call v1_scenarios_retrieve \
    --param "id=$scenario_id" \
    --output "$AIQ_ARTIFACT_DIR/scenario-$scenario_id.json" \
    --timeout 60
done

python3 - "$AIQ_ARTIFACT_DIR/reviewed-scenario-ids.json" "${SCENARIO_IDS[@]}" <<'PY'
import json
import sys

ids = sys.argv[2:]
if len(ids) != 51 or len(set(ids)) != 51:
    raise SystemExit("Reviewed inventory must contain 51 unique scenario IDs")
with open(sys.argv[1], "w", encoding="utf-8") as handle:
    json.dump({"windows": ids[:26], "linux": ids[26:]}, handle)
PY
```

## 4. Create the Windows Baseline

Create an empty assessment from the approved `Custom` template. This uses the supported
`POST /v1/assessments/project_from_template` operation. The command is a dry run until `--apply`
is added.

```bash
attackiq assessments create-from-template \
  --template-id "$CUSTOM_TEMPLATE_ID" \
  --name "Windows Baseline" \
  --output "$AIQ_ARTIFACT_DIR/windows-assessment-create-plan.json" \
  --timeout 60

confirm_apply "$AIQ_ARTIFACT_DIR/windows-assessment-create-plan.json"

attackiq assessments create-from-template \
  --template-id "$CUSTOM_TEMPLATE_ID" \
  --name "Windows Baseline" \
  --apply \
  --output "$AIQ_ARTIFACT_DIR/windows-assessment-create-response.json" \
  --timeout 60

WINDOWS_ASSESSMENT_ID="$(json_id "$AIQ_ARTIFACT_DIR/windows-assessment-create-response.json")"
printf 'Windows assessment: %s\n' "$WINDOWS_ASSESSMENT_ID"
```

Create and populate all eight Windows tests, beginning with the core test:

```bash
create_test "$WINDOWS_ASSESSMENT_ID" \
  windows-threat-informed-core \
  "Threat-Informed Windows Baseline" \
  8ca3ca07-b52b-4ede-af05-ce1eb8834454 \
  c3e90b43-6468-4b18-87aa-f5a33f21efbb \
  975ab11d-3b89-40e1-ae0c-0d8fd7a7cafe \
  ffc854f4-3a08-47df-8ba7-969a9492dfe3 \
  ff7849eb-4845-4f3d-8657-2019a53b8095 \
  dbd52792-dd38-4ace-9124-dfb156b18932

create_test "$WINDOWS_ASSESSMENT_ID" \
  windows-execution-obfuscation \
  "Windows Execution & Obfuscation" \
  5236708a-0137-4a42-b915-cc597fb8ba1e \
  04ed47b9-145c-46f6-9434-f9f5af27a2d2 \
  d57336a2-6f58-443d-921b-908434912584

create_test "$WINDOWS_ASSESSMENT_ID" \
  windows-host-security-discovery \
  "Windows Host & Security Discovery" \
  fa953da8-43d9-4587-bd82-c0c03ec45cf1 \
  45887f21-38b8-418e-ae6b-b1e4b7316ad0 \
  0684d0ca-1e3f-4b17-82e9-b739f8bcd8dd \
  d30be27c-0e4e-4653-a807-ba6372096331

create_test "$WINDOWS_ASSESSMENT_ID" \
  windows-network-discovery \
  "Windows Network Discovery" \
  49ab8d00-6b5c-44dd-9d33-8222b9fc1886 \
  209cd89e-0d0a-4f07-841e-13b0850af6d3 \
  e74b708a-85de-4d1e-8b4a-32625abc21c0 \
  794a49c5-adf8-4fba-85b2-222bcae67ac9

create_test "$WINDOWS_ASSESSMENT_ID" \
  windows-defense-evasion-collection \
  "Windows - Defense Evasion and Collection" \
  cc781e90-82d7-4ca4-85af-a02d57d9b214 \
  9ea215ee-07c1-4bd9-b704-800fdc9d4faa \
  8344fde7-21ec-40e0-ae4f-88821eb3c4db

create_test "$WINDOWS_ASSESSMENT_ID" \
  windows-persistence \
  "Windows - Persistence" \
  1e4cb984-0016-452b-8ca4-670708c511b5 \
  b4684338-1dfc-4863-b348-c5bcc12195f1

create_test "$WINDOWS_ASSESSMENT_ID" \
  windows-privilege-escalation \
  "Windows - Privilege Escalation" \
  95d3c426-b301-42d9-ad9b-010dad5ed659 \
  e3d94a1f-802b-4620-af53-b2eccd28428c

create_test "$WINDOWS_ASSESSMENT_ID" \
  windows-banking-malware-c2 \
  "Windows - Banking Malware Command and Control" \
  519338c9-0e01-4f4b-9f96-0c1b734e35a7 \
  51754e3a-376d-47a7-a737-2196960ff606
```

## 5. Create the Linux Baseline

Create an empty assessment from the same approved `Custom` template:

```bash
attackiq assessments create-from-template \
  --template-id "$CUSTOM_TEMPLATE_ID" \
  --name "Linux Baseline" \
  --output "$AIQ_ARTIFACT_DIR/linux-assessment-create-plan.json" \
  --timeout 60

confirm_apply "$AIQ_ARTIFACT_DIR/linux-assessment-create-plan.json"

attackiq assessments create-from-template \
  --template-id "$CUSTOM_TEMPLATE_ID" \
  --name "Linux Baseline" \
  --apply \
  --output "$AIQ_ARTIFACT_DIR/linux-assessment-create-response.json" \
  --timeout 60

LINUX_ASSESSMENT_ID="$(json_id "$AIQ_ARTIFACT_DIR/linux-assessment-create-response.json")"
printf 'Linux assessment: %s\n' "$LINUX_ASSESSMENT_ID"
```

Create and populate all eight Linux tests, beginning with the core test:

```bash
create_test "$LINUX_ASSESSMENT_ID" \
  linux-threat-informed-core \
  "Threat-Informed Linux Baseline" \
  9a82d3fb-d5b7-48b3-9f76-ced28f24e993 \
  f3f1a441-586f-4bb8-be16-d91620215470 \
  0974397e-a961-461b-8555-c30c1f83428f \
  6a51e131-68d7-456c-b011-bb7b171f0568 \
  29ab11dd-a800-412b-86f1-40ebaa224ae8 \
  62a1b48e-7e84-4e67-94a3-bf9574b5e71e

create_test "$LINUX_ASSESSMENT_ID" \
  linux-command-host-discovery \
  "Linux Command & Host Discovery" \
  31e1cc4b-61ed-46fa-88d9-10de00c0b857 \
  2a08c4aa-11a7-4e49-b7ae-fa1192560603 \
  9fc82a3b-a49d-4cf8-a113-70860dffbed9 \
  6d43ab28-8b18-4e32-b7ea-27182b4d21d5 \
  260655fd-a83b-4f18-9a56-81b99693934f \
  5fbb5e71-6e35-4e2c-8dc6-7ee55be563dd

create_test "$LINUX_ASSESSMENT_ID" \
  linux-process-security-discovery \
  "Linux Process & Security Discovery" \
  793fbe04-1846-4389-98dc-3b2d0b77b59e \
  d4ab86ba-56fb-49c3-9de2-0a5a43a6a05f

create_test "$LINUX_ASSESSMENT_ID" \
  linux-network-discovery \
  "Linux Network Discovery" \
  8f646da8-62a6-46c4-a320-3c2a86bbe161 \
  2c31b71f-02fb-46a1-ae0c-76b80f6e3453 \
  58061ae5-39e5-4286-ad05-6b27031a78b2

create_test "$LINUX_ASSESSMENT_ID" \
  linux-defense-evasion-collection \
  "Linux - Defense Evasion and Collection" \
  1902417e-d3cc-455d-8ade-beba52307c40 \
  6ceccec9-0aa3-4192-a5e3-e6cad8959868

create_test "$LINUX_ASSESSMENT_ID" \
  linux-persistence \
  "Linux - Persistence" \
  b70313c4-48f4-4320-be50-633684085925 \
  b8001a8e-cd5d-456c-a7da-0cf2702dcf06

create_test "$LINUX_ASSESSMENT_ID" \
  linux-privilege-escalation \
  "Linux - Privilege Escalation" \
  9b47c4c6-b70e-4cf6-ab2d-f210d1d1428c \
  aa1003ae-eefc-40e2-a814-fb5d401a456f

create_test "$LINUX_ASSESSMENT_ID" \
  linux-banking-malware-c2 \
  "Linux - Banking Malware Command and Control" \
  4d5d366b-158d-49dc-b8e8-f81c45ffcbc8 \
  a88a2ede-98bd-482b-9866-fe4fa3e8f565
```

## 6. Verify the Production Result

Fetch the final assessment objects and all scenario memberships:

```bash
attackiq assessments show "$WINDOWS_ASSESSMENT_ID" \
  --output "$AIQ_ARTIFACT_DIR/windows-assessment-final.json" \
  --timeout 60

attackiq assessments show "$LINUX_ASSESSMENT_ID" \
  --output "$AIQ_ARTIFACT_DIR/linux-assessment-final.json" \
  --timeout 60

attackiq call v1_test_scenarios_list \
  --param "project_id=$WINDOWS_ASSESSMENT_ID" \
  --param page_size=200 \
  --output "$AIQ_ARTIFACT_DIR/windows-memberships-final.json" \
  --timeout 60

attackiq call v1_test_scenarios_list \
  --param "project_id=$LINUX_ASSESSMENT_ID" \
  --param page_size=200 \
  --output "$AIQ_ARTIFACT_DIR/linux-memberships-final.json" \
  --timeout 60
```

Run the fail-closed topology and uniqueness audit:

```bash
python3 - "$AIQ_ARTIFACT_DIR" <<'PY'
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def load(name):
    with (root / name).open(encoding="utf-8") as handle:
        return json.load(handle)


def rows(name):
    payload = load(name)
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("results"), list):
        if payload.get("next"):
            raise SystemExit("Incomplete paginated membership inventory")
        return payload["results"]
    raise SystemExit("Expected a list or a complete results envelope")


def scenario_ids(name):
    values = []
    for item in rows(name):
        scenario = item.get("scenario")
        value = scenario.get("id") if isinstance(scenario, dict) else scenario
        value = value or item.get("scenario_id")
        if not isinstance(value, str) or not value:
            raise SystemExit("Scenario membership lacks an ID")
        values.append(value)
    return values


windows_assessment = load("windows-assessment-final.json")
linux_assessment = load("linux-assessment-final.json")
windows_ids = scenario_ids("windows-memberships-final.json")
linux_ids = scenario_ids("linux-memberships-final.json")
reviewed = load("reviewed-scenario-ids.json")

checks = {
    "Windows assessment name": windows_assessment.get("name") == "Windows Baseline",
    "Linux assessment name": linux_assessment.get("name") == "Linux Baseline",
    "Windows test count": windows_assessment.get("master_job_count") == 8,
    "Linux test count": linux_assessment.get("master_job_count") == 8,
    "Windows membership count": len(windows_ids) == 26,
    "Linux membership count": len(linux_ids) == 25,
    "Windows reviewed membership": set(windows_ids) == set(reviewed["windows"]),
    "Linux reviewed membership": set(linux_ids) == set(reviewed["linux"]),
    "Windows membership uniqueness": len(windows_ids) == len(set(windows_ids)),
    "Linux membership uniqueness": len(linux_ids) == len(set(linux_ids)),
    "Cross-assessment uniqueness": not (set(windows_ids) & set(linux_ids)),
    "Windows has no schedule": "default_schedule" in windows_assessment
    and not windows_assessment["default_schedule"],
    "Linux has no schedule": "default_schedule" in linux_assessment
    and not linux_assessment["default_schedule"],
    "Windows has no assets": windows_assessment.get("default_asset_count") == 0,
    "Linux has no assets": linux_assessment.get("default_asset_count") == 0,
    "Windows has no asset groups": windows_assessment.get("default_asset_group_count") == 0,
    "Linux has no asset groups": linux_assessment.get("default_asset_group_count") == 0,
}

failed = [name for name, passed in checks.items() if not passed]
for name, passed in checks.items():
    print(f"{'PASS' if passed else 'FAIL'}: {name}")

if failed:
    raise SystemExit("Production verification failed: " + ", ".join(failed))

print("PASS: production baseline topology and uniqueness match the reviewed design")
PY
```

Review the final artifacts with the approver. Do not assign production assets, schedule, or run
the assessments as part of this playbook.

## Stop and Recovery Guidance

- If `create-from-template` returns `403`, stop. Confirm the operator role, access to the selected
  template, and production approval; do not switch endpoints to bypass an authorization failure or
  disable TLS.
- If a test was created but scenario assignment failed, preserve the response files and the test ID
  in `created-tests.tsv`. Determine the tenant state with `attackiq tests show <test-id>` before any
  retry.
- The CLI does not expose assessment or test deletion as a first-class command. Remove a partial,
  unrun assessment only through the production tenant's approved administrative process, using the
  recorded assessment and test IDs.
- Do not use `attackiq assessments run` in this workflow.

For general production controls and approval boundaries, see the
[Production operator runbook](../PRODUCTION_OPERATOR_RUNBOOK.md).
