# Authentication

The CLI supports AttackIQ Account Token and JSON Web Token (JWT) authentication. Prefer
[environment overrides](#environment-overrides) or an approved secret manager for temporary
credentials. The `auth set` examples below persist credentials locally; use them only when
workstation policy permits and avoid recording real tokens in shell history or shared output.

## Configure Base URL

```bash
attackiq config set --base-url https://example.attackiq.com
```

## Configure Account Token

```bash
attackiq auth set --account-token "<account-token>"
```

## Configure JWT

```bash
attackiq auth set --jwt "<jwt>"
```

## Check Configuration

```bash
attackiq config show
```

Secrets are masked in config output.

## Environment Overrides

Use environment variables for temporary credentials:

```bash
export ATTACKIQ_ACCOUNT_TOKEN="<account-token>"
# Alternatively, use JWT authentication:
export ATTACKIQ_JWT="<jwt>"
```

## Safety Notes

- Do not commit tokens, browser cookies, captured netlogs, or exported session data.
- Prefer environment variables for short-lived work.
- Keep TLS verification enabled unless explicitly testing a lab endpoint.
- Use dry-run mode before applying write operations.
- Require explicit workflow approval before tenant writes or execution.
- For saved settings and credential clearing, see
  [operator configuration](operator-guide.md#configuration).
