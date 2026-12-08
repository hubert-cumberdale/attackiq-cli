# AttackIQ Assessment Workflows

This page tracks the operator path for common AttackIQ assessment tasks.

## Discover Content

```bash
attackiq scenarios list --search "credential"
attackiq scenarios show <scenario-id>
attackiq export scenarios --output scenarios.csv
```

## Build A Payload

```bash
attackiq build assessment from-template \
  --template-id <template-id> \
  --name "Validation Assessment" \
  --blueprint-id <blueprint-id> \
  --output create_assessment.json
```

## Preview A Mutation

Most mutation commands are dry-run by default:

```bash
attackiq assessments create-from-template \
  --template-id <template-id> \
  --name "Validation Assessment"
```

## Apply A Mutation

```bash
attackiq assessments create-from-template \
  --template-id <template-id> \
  --name "Validation Assessment" \
  --apply
```

## Export Results

```bash
attackiq export assessments --output assessments.csv
attackiq export tests --output tests.csv
```

## Scenario-Driven Creation Compatibility

`attackiq assessments create` uses the synthetic `POST /v1/assessments` route outside
the bundled OpenAPI contract. Some tenants or roles reject this route with `403`, even
when the operator can create tests and add scenarios. A successful dry-run renders a
local request plan; it does not verify tenant access. On `403`, the CLI exits with
guidance and makes no automatic fallback requests.

Use the OpenAPI-backed template route instead. Discover an approved template in the
selected tenant and verify its identity and empty test inventory. Inspect every page
of template tests if needed; template IDs are not portable across tenants.

```bash
attackiq templates list --template-name "Custom"
attackiq templates tests --template-id <empty-template-id>
```

Preview assessment creation, inspect the plan, then apply that same request:

```bash
attackiq assessments create-from-template \
  --template-id <empty-template-id> --name "Validation Assessment"
attackiq assessments create-from-template \
  --template-id <empty-template-id> --name "Validation Assessment" --apply
```

Record the returned `project_id`. The command preserves this field in stdout JSON
or the file selected by `--output`; use it as the assessment ID for test creation.
Preview, review, and apply the test request:

```bash
attackiq tests create --assessment-id <project-id> --name "API Test"
attackiq tests create --assessment-id <project-id> --name "API Test" --apply
```

Record the created test's `id`, then preview, review, and apply scenario assignment:

```bash
attackiq tests add-scenarios <test-id> --scenario-id <scenario-id>
attackiq tests add-scenarios <test-id> --scenario-id <scenario-id> --apply
```

These steps are non-atomic. Record every created ID and stop on partial failure;
inspect the recorded objects before resuming instead of repeating successful creates.
If `create-from-template` also returns `403`, investigate role or template access
separately. This workaround does not bypass tenant permissions.

## Related Docs

- [Scenario upload playbook](../playbooks/scenario-upload.md)
- [Export flow](../EXPORT_FLOW.md)
- [Joiner flow](../JOINER_FLOW.md)
