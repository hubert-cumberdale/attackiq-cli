"""Prepare bounded synthetic SaaS seed data and an unconfigured tenant inventory.

This creates local files only. It never signs up for accounts, sends mail, accepts
vendor terms, creates OAuth grants or handles passwords.
"""

import argparse
import csv
from pathlib import Path

from content import write_json


def prepare(directory):
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    seeds = directory / "saas-seeds"
    seeds.mkdir(mode=0o700, exist_ok=True)
    marker = "AttackIQ disposable lab; synthetic records only.\n"
    for name in ["sharepoint-canary.txt", "docusign-canary.txt", "slack-canary.txt"]:
        (seeds / name).write_text(marker, encoding="utf-8")
    with (seeds / "salesforce-canary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["Synthetic_ID__c", "Name", "Classification__c"])
        for number in range(1, 11):
            writer.writerow([f"AIQ-SYNTHETIC-{number:03d}", f"Canary {number}", "Synthetic"])
    (seeds / "security-method-enrolled.eml").write_text(
        "From: security@aiq.invalid\nTo: aiq-canary-user@aiq.invalid\n"
        "Subject: SYNTHETIC MFA notification fixture\n\n" + marker,
        encoding="utf-8",
    )
    (seeds / "it-runbook-canary.txt").write_text(
        marker + "Decoy PAM reference: fixture:aiq-canary-pam (no real credentials).\n",
        encoding="utf-8",
    )
    write_json(
        directory / "saas-onboarding.json",
        {
            "status": "requires owner signup and verified vendor eligibility",
            "owner_email": None,
            "test_identity_prefix": "aiq-canary-",
            "production_data_allowed": False,
            "tenant_created": False,
            "tenants": {
                "microsoft": {
                    "signup": "https://developer.microsoft.com/microsoft-365/dev-program",
                    "tenant_id": None,
                    "canary_username": None,
                    "sharepoint_test_site": None,
                    "credential_reference": None,
                    "required_telemetry": "Entra sign-in/audit; SharePoint access/download; "
                    "Exchange message deletion",
                    "eligibility": "Verify Developer Program qualification and billing "
                    "verification; otherwise approve a separate trial/subscription",
                },
                "salesforce": {
                    "signup": "https://developer.salesforce.com/signup",
                    "org_id": None,
                    "instance_url": None,
                    "credential_reference": None,
                    "required_telemetry": "Login history and available API/download events",
                    "eligibility": "Developer org is distinct from a paid sandbox; verify "
                    "Event Monitoring entitlement before scoring coverage",
                },
                "docusign": {
                    "signup": "https://developers.docusign.com/platform/account/",
                    "demo_account_id": None,
                    "credential_reference": None,
                    "required_telemetry": "Available demo account API/envelope audit events",
                },
                "slack": {
                    "signup": "https://slack.com/get-started",
                    "workspace_id": None,
                    "credential_reference": None,
                    "required_telemetry": "Available workspace access/download evidence",
                    "eligibility": "Enterprise audit logs are not a Free workspace feature",
                },
            },
            "seed_directory": str(seeds),
            "cleanup": [
                "Remove canary documents, messages, envelopes and custom records",
                "Revoke test OAuth grants and test app tokens",
                "Remove test MFA methods and dedicated canary identities",
                "Delete disposable tenants or cancel trials before renewal",
            ],
        },
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    if (args.directory / "saas-onboarding.json").exists():
        raise SystemExit("Existing onboarding inventory is preserved; choose a new directory")
    prepare(args.directory.resolve())
    print("Synthetic SaaS seed files and unconfigured onboarding inventory prepared")


if __name__ == "__main__":
    main()
