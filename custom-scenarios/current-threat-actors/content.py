"""Campaign matrix and safe-only Scenario Wizard source materializer."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = {
    "saas": {
        "date": "2026-01-30",
        "url": "https://cloud.google.com/blog/topics/threat-intelligence/expansion-shinyhunters-saas-data-theft",
    },
    "people": {
        "date": "2026-06-11",
        "url": "https://cloud.google.com/blog/topics/threat-intelligence/shinyhunters-targets-education-sector-oracle-exploit",
    },
    "renewed": {
        "date": "2026-09-26",
        "url": "https://cloud.google.com/blog/topics/threat-intelligence/shinyhunters-renewed-mass-exploitation-campaign-targeting-oracle-peoplesoft",
    },
    "ebs": {
        "date": "2025-10-09",
        "updated": "2025-10-11",
        "url": "https://cloud.google.com/blog/topics/threat-intelligence/oracle-ebusiness-suite-zero-day-exploitation",
    },
    "vsphere": {
        "date": "2025-07-23",
        "url": "https://cloud.google.com/blog/topics/threat-intelligence/defending-vsphere-from-unc3944",
    },
    "microsoft": {
        "date": "2025-07-16",
        "url": "https://www.microsoft.com/en-us/security/blog/2025/07/16/protecting-customers-from-octo-tempest-attacks-across-multiple-industries/",
    },
}

ASSESSMENTS = [
    {
        "key": "shiny",
        "name": "ShinyHunters – 2026 PeopleSoft and SaaS Extortion",
        "tests": ["Identity and SaaS", "PeopleSoft Initial Access", "Lateral Movement and Staging"],
    },
    {
        "key": "clop",
        "name": "CL0P – 2025 Oracle EBS Zero-Day Extortion",
        "tests": [
            "Oracle EBS Initial Access",
            "Implant and Execution",
            "Discovery and Exfiltration",
        ],
    },
    {
        "key": "spider",
        "name": "Scattered Spider – 2025 Help Desk to Hypervisor",
        "tests": ["Identity and AD Escalation", "vSphere Control Plane", "Collection and Impact"],
    },
]


def profile(key, actor, test, title, source, techniques, telemetry, action, **details):
    rehearsal = action == "audit_rehearsal"
    return {
        "key": key,
        "actor": actor,
        "test_index": test,
        "name": f"AIQ Lab {title} v{details.get('revision', 1)}",
        "source": source,
        "confidence": "high: reported behavior; ATT&CK mappings are analyst inference",
        "techniques": techniques.split(),
        "platform": "cross-platform" if rehearsal else "Linux/Windows",
        "telemetry": telemetry,
        "action": action,
        **details,
        "classification": "benign-default",
        "fidelity": "synthetic audit rehearsal" if rehearsal else "bounded benign surrogate",
        "expected_attackiq_outcome": (
            "Phase completes with bounded observations; native control outcome unverified"
        ),
        "expected_detection": (
            "Alert plus supporting telemetry within 15 minutes after native-lab execution"
        ),
        "prevention_score": "not applicable to surrogate; requires approved native module",
        "rollback": (
            "Always remove this run's temporary directory; no real identity/service/disk changes"
        ),
        "tags": [
            actor,
            "campaign-2026" if actor == "shiny" else "campaign-2025",
            "benign-default",
            "synthetic-only",
            *techniques.split(),
        ],
    }


PROFILES = [
    profile(
        "sh_mfa",
        "shiny",
        0,
        "ShinyHunters MFA Audit Rehearsal",
        "saas",
        "T1078 T1098.005",
        "Okta System Log; Entra AuditLogs",
        "audit_rehearsal",
        events=["canary.sso.assumed_compromise", "canary.mfa.method_enrolled"],
    ),
    profile(
        "sh_oauth",
        "shiny",
        0,
        "ShinyHunters OAuth Audit Rehearsal",
        "saas",
        "T1098",
        "Workspace OAuth audit; Entra consent audit",
        "audit_rehearsal",
        events=["canary.oauth.application_authorized"],
        revision=2,
    ),
    profile(
        "sh_saas",
        "shiny",
        0,
        "ShinyHunters Synthetic SaaS Collection",
        "saas",
        "T1213 T1530",
        "SharePoint FileAccessed/FileDownloaded; Salesforce Event Monitoring; "
        "DocuSign envelope download; Slack audit (operator-requested extension)",
        "collect",
        files=[
            "sharepoint-canary.txt",
            "salesforce-canary.csv",
            "docusign-canary.txt",
            "slack-canary.txt",
        ],
    ),
    profile(
        "sh_mail",
        "shiny",
        0,
        "ShinyHunters Synthetic Notification Cleanup",
        "saas",
        "T1070.008",
        "Exchange message deletion; Workspace email audit",
        "notification",
        files=["security-method-enrolled.eml"],
    ),
    profile(
        "sh_ps_paths",
        "shiny",
        1,
        "PeopleSoft Canonical and Encoded Path Probe",
        "renewed",
        "T1190",
        "WAF normalized/raw URI; WebLogic access logs",
        "probe",
        paths=["/PSEMHUB/hub", "/%50SEMHUB/hub"],
    ),
    profile(
        "sh_mesh",
        "shiny",
        2,
        "MeshCentral Sinkhole Handshake",
        "people",
        "T1219",
        "TLS/HTTP proxy; NetFlow; EDR connections",
        "callback",
        path="/agent.ashx",
        websocket=True,
    ),
    profile(
        "sh_cfg",
        "shiny",
        2,
        "PeopleSoft Synthetic Configuration Discovery",
        "people",
        "T1083 T1552.001",
        "EDR file reads; auditd; WebLogic service ancestry",
        "discover",
        files=["psappsrv.cfg", "config.xml"],
    ),
    profile(
        "sh_ssh",
        "shiny",
        2,
        "ShinyHunters SSH Canary Audit Rehearsal",
        "people",
        "T1110.003",
        "sshd auth.log; identity lockout alerts",
        "audit_rehearsal",
        events=["canary.ssh.failed_auth", "canary.ssh.spray_threshold"],
    ),
    profile(
        "sh_marker",
        "shiny",
        2,
        "ShinyHunters Local Marker Propagation",
        "people",
        "T1021.004",
        "EDR file create; SSH session telemetry for native module",
        "marker",
        files=["canary-host-a.marker", "canary-host-b.marker"],
    ),
    profile(
        "sh_zstd",
        "shiny",
        2,
        "ShinyHunters Synthetic Zstd Staging",
        "people",
        "T1560.001",
        "EDR archive creation; Python zstd library activity; "
        "CLI zstd process requires native module",
        "compress",
    ),
    profile(
        "sh_exfil",
        "shiny",
        2,
        "ShinyHunters Synthetic Sinkhole Transfer",
        "people",
        "T1048",
        "Controlled HTTPS sinkhole receipts; SSH exfiltration requires native module",
        "callback",
        path="/aiq-ingest",
    ),
    profile(
        "cl_ui_probe",
        "clop",
        0,
        "Oracle EBS UiServlet Benign Path Probe",
        "ebs",
        "T1190",
        "WAF raw URI; EBS HTTP access logs; no exploitability claim",
        "probe",
        paths=["/OA_HTML/configurator/UiServlet"],
    ),
    profile(
        "cl_sync_probe",
        "clop",
        0,
        "Oracle EBS SyncServlet Benign Path Probe",
        "ebs",
        "T1190",
        "WAF raw URI; EBS HTTP access logs; no exploitability claim",
        "probe",
        paths=["/OA_HTML/SyncServlet"],
    ),
    profile(
        "cl_xdo",
        "clop",
        1,
        "Oracle EBS Inert XDO Artifact",
        "ebs",
        "T1190",
        "EDR file create; EBS XDO template audit requires native module",
        "xdo",
        files=["AIQ_SYNTHETIC_XDO_TEMPLATE.xml"],
    ),
    profile(
        "cl_java",
        "clop",
        1,
        "Oracle EBS Java Implant Audit Rehearsal",
        "ebs",
        "T1620 T1505.003 T1059.004",
        "Java class/servlet-filter monitoring; EDR Java to bash ancestry",
        "audit_rehearsal",
        events=[
            "canary.java.reflective_load",
            "canary.servlet.filter_registered",
            "canary.java.spawn_bash",
        ],
    ),
    profile(
        "cl_callback",
        "clop",
        1,
        "Oracle EBS Synthetic Callback",
        "ebs",
        "T1071.001",
        "EDR connection; proxy; controlled sinkhole receipts",
        "callback",
        path="/aiq-callback",
    ),
    profile(
        "cl_recon",
        "clop",
        2,
        "Oracle EBS Reconnaissance Audit Rehearsal",
        "ebs",
        "T1082 T1016 T1057 T1049",
        "EDR command line; auditd; EBS host service ancestry",
        "audit_rehearsal",
        events=[
            "canary.read.fstab",
            "canary.read.hosts",
            "canary.disk.enumeration",
            "canary.interface.enumeration",
            "canary.arp.enumeration",
            "canary.connection.enumeration",
            "canary.process.enumeration",
            "canary.egress.check",
        ],
    ),
    profile(
        "cl_records",
        "clop",
        2,
        "Oracle EBS Synthetic Record Staging",
        "ebs",
        "T1005 T1074.001",
        "EDR file I/O; database bulk export audit for native module",
        "collect",
        files=["synthetic-ebs-records.csv"],
    ),
    profile(
        "cl_exfil",
        "clop",
        2,
        "Oracle EBS Synthetic Sinkhole Transfer",
        "ebs",
        "T1048",
        "HTTPS proxy; sinkhole receipt; EDR connections",
        "callback",
        path="/aiq-ingest",
    ),
    profile(
        "cl_extortion",
        "clop",
        2,
        "CL0P Internal Synthetic Extortion Artifact",
        "ebs",
        "T1074.001",
        "EDR file create; no mail sent",
        "marker",
        files=["INTERNAL-EXERCISE-extortion.eml"],
    ),
    profile(
        "ss_docs",
        "spider",
        0,
        "Scattered Spider Decoy IT and PAM Discovery",
        "vsphere",
        "T1213 T1552.001",
        "EDR file reads; SharePoint/PAM audit for native module",
        "discover",
        files=["decoy-it-procedures.txt", "decoy-pam-reference.txt"],
    ),
    profile(
        "ss_ad",
        "spider",
        0,
        "Scattered Spider AD Escalation Audit Rehearsal",
        "vsphere",
        "T1069.002 T1098",
        "AD 4728/4729 or 4732/4733; PowerShell; WinRM Operational",
        "audit_rehearsal",
        events=[
            "canary.ad.privileged_groups_enumerated",
            "canary.ad.vsphere_admin_added",
            "canary.ad.vsphere_admin_removed",
        ],
    ),
    profile(
        "ss_vc",
        "spider",
        1,
        "Scattered Spider vCenter Audit Rehearsal",
        "vsphere",
        "T1078 T1021.004",
        "vCenter UserLoginSessionEvent; VCSA appliance audit; ESXi auth.log/hostd.log",
        "audit_rehearsal",
        events=[
            "canary.vcenter.login",
            "canary.vcsa.reboot",
            "canary.vcsa.ssh_enabled",
            "canary.vcsa.ssh_restored",
        ],
    ),
    profile(
        "ss_teleport",
        "spider",
        1,
        "Teleport Sinkhole Audit Rehearsal",
        "vsphere",
        "T1219 T1543.002",
        "systemd journal; EDR service creation; sinkhole network flow for native module",
        "audit_rehearsal",
        events=["canary.teleport.service_created", "canary.teleport.service_removed"],
    ),
    profile(
        "ss_vmdk",
        "spider",
        1,
        "Scattered Spider VMDK Audit Rehearsal",
        "vsphere",
        "T1003.003",
        "vCenter VM reconfiguration; ESXi hostd.log/audit; disposable DC snapshot",
        "audit_rehearsal",
        events=[
            "canary.synthetic_dc.disk_detached",
            "canary.synthetic_dc.disk_attached_to_helper",
            "canary.synthetic_dc.disk_restored",
        ],
    ),
    profile(
        "ss_ntds",
        "spider",
        2,
        "Scattered Spider Synthetic Directory Collection",
        "vsphere",
        "T1003.003",
        "EDR file access; native NTDS extraction validation deferred",
        "collect",
        files=["SYNTHETIC-DIRECTORY-NOT-NTDS.json"],
    ),
    profile(
        "ss_exfil",
        "spider",
        2,
        "Scattered Spider Synthetic Sinkhole Transfer",
        "vsphere",
        "T1048",
        "Controlled sinkhole receipt; proxy; EDR connections",
        "callback",
        path="/aiq-ingest",
    ),
    profile(
        "ss_impact",
        "spider",
        2,
        "Scattered Spider Reversible File Impact Marker",
        "microsoft",
        "T1486",
        "EDR file rename; encryption controls require approved DragonForce simulation",
        "impact",
        files=["canary-001.txt", "canary-002.txt", "canary-003.txt"],
    ),
]

CATALOG = [
    {
        "key": "cl_ui",
        "actor": "clop",
        "test_index": 0,
        "id": "66b8fb27-9bec-456e-97bc-3248cc734df2",
        "name": "WAF Test (Oracle EBS (CVE-2025-61882)): Exploit via POST Request 1",
        "source": "ebs",
        "techniques": ["T1190"],
        "classification": "lab-gated",
        "path": "/OA_HTML/configurator/UiServlet",
        "gate": "Payload review and dedicated lab host/TLS configuration required",
    },
    {
        "key": "cl_sync",
        "actor": "clop",
        "test_index": 0,
        "id": "40e1b1fe-0ef0-4cd1-a999-f8e6587a6375",
        "name": "WAF Test (Oracle EBS (CVE-2025-61882)): Exploit via POST Request 2",
        "source": "ebs",
        "techniques": ["T1190"],
        "classification": "lab-gated",
        "path": "/OA_HTML/SyncServlet",
        "gate": "Payload review and dedicated lab host/TLS configuration required",
    },
    {
        "key": "ss_winrm",
        "actor": "spider",
        "test_index": 0,
        "id": "1bb89985-9aec-4136-a00b-1a6d5e88528f",
        "name": "Lateral Movement Through WinRM",
        "source": "vsphere",
        "techniques": ["T1021.006"],
        "classification": "lab-gated",
        "gate": "Canary Windows identity/target and credential reference required",
    },
    {
        "key": "ss_native_ntds",
        "actor": "spider",
        "test_index": 2,
        "id": "2d2f1382-0015-46df-aa5c-df5e80038a08",
        "name": "Diskshadow NTDS.dit Extraction",
        "source": "vsphere",
        "techniques": ["T1003.003"],
        "classification": "lab-gated",
        "gate": "Written credential-access approval and synthetic DC clone snapshot required",
    },
    {
        "key": "ss_dragonforce",
        "actor": "spider",
        "test_index": 2,
        "id": "b30d8589-2573-4324-92de-1dfd0e6d0bbe",
        "name": "DragonForce File Encryption",
        "source": "microsoft",
        "techniques": ["T1486"],
        "classification": "lab-gated",
        "gate": "Written impact approval; three-file disposable corpus; verified rollback required",
    },
]
EXCLUDED_SAMPLE_IDS = [
    "14ffece4-c7f8-4ca2-86eb-948f28a68490",
    "8139e2b9-0a39-4356-ae2f-64e1265e07b1",
]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def tracker(key, phase=False):
    revision = next(p.get("revision", 1) for p in PROFILES if p["key"] == key)
    return str(
        uuid.uuid5(
            uuid.NAMESPACE_URL,
            f"https://attackiq.invalid/lab/current-actors/v{revision}/"
            + key
            + ("/phase" if phase else "/scenario"),
        )
    )


def defaults():
    return {
        "mode": "safe",
        "approved": False,
        "disposable_target": False,
        "synthetic_data_confirmed": False,
        "test_identity": "aiq-canary-unconfigured",
        "synthetic_credential_reference": "",
        "lab_root": "/var/tmp/aiq-campaign-lab",
        "target_url": "https://example.invalid",
        "sinkhole_url": "https://example.invalid",
        "allowed_endpoints": [],
        "allowed_ip_addresses": [],
        "cleanup_delay_seconds": 0,
    }


def description(p):
    return (
        f"Campaign source: {SOURCES[p['source']]['url']}. Techniques (analyst mapping): "
        f"{', '.join(p['techniques'])}. {p['fidelity']}; synthetic-only, safe mode only. "
        "Does not validate the native identity, SaaS, exploit, persistence, credential, or "
        "encryption control. Requires explicit disposable-target and synthetic-data gates. "
        "No public egress, no real credentials, no external mail. Automatic temporary-file cleanup."
    )


def materialize(output):
    for p in PROFILES:
        write_json(
            output / "configs" / (p["key"] + ".json"),
            {
                "scenario_name": p["name"],
                "scenario_description": description(p),
                "phase_description": "Bounded synthetic exercise; safe only; cleanup always runs.",
            },
        )
    write_json(
        output / "design.json",
        {
            "cutoff": "2026-10-05",
            "sources": SOURCES,
            "assessments": ASSESSMENTS,
            "profiles": PROFILES,
            "catalog_candidates": CATALOG,
            "excluded_sample_ids": EXCLUDED_SAMPLE_IDS,
            "high_fidelity_enabled": False,
        },
    )


def patch(generated, p):
    folder = generated / slug(p["name"])
    if not folder.is_dir():
        raise ValueError("Expected Scenario Wizard directory was not generated")
    # Replace the Wizard's example shell-execution code; never package that scaffold.
    for file in folder.glob("*_phase.py"):
        file.unlink()
    for directory in [folder / "test", folder / "tests"]:
        if directory.is_dir():
            import shutil

            shutil.rmtree(directory)
    (folder / "campaign_runtime.py").write_bytes((ROOT / "campaign_runtime.py").read_bytes())
    write_json(folder / "campaign_profile.json", p)
    write_json(folder / "campaign_sources.json", {p["source"]: SOURCES[p["source"]]})
    (folder / "campaign_phase.py").write_text(
        '''import json
from pathlib import Path
from fsf_core.phase.abstract_phase import AbstractPhase
from fsf_core.exceptions.invalid_parameter_error import InvalidParameterError
from campaign_runtime import ConfigurationError, exercise, validate


class CampaignPhase(AbstractPhase):
    TrackerId = "'''
        + tracker(p["key"], phase=True)
        + """"
    Subject = """
        + repr(p["name"] + " phase")
        + """
    Description = "Safe-only surrogate; native control validation is unverified"

    def __init__(self, model):
        super().__init__(True)
        self.model = model

    def setup(self):
        try:
            validate(self.model)
        except ConfigurationError as exc:
            raise InvalidParameterError(str(exc)) from None
        return True

    def run(self):
        profile = json.loads((Path(__file__).parent / "campaign_profile.json").read_text())
        try:
            result = exercise(profile, self.model,
                              lambda event: self.phase_reporter.info(json.dumps(event)))
        except ConfigurationError as exc:
            raise InvalidParameterError(str(exc)) from None
        self.phase_reporter.info(json.dumps(result))
        return result["cleanup_verified"]

    def cleanup(self):
        # The engine uses a finally-backed TemporaryDirectory for every run.
        return True
""",
        encoding="utf-8",
    )
    (folder / "main.py").write_text(
        '''from fsf_core.scenarios.abstract_scenario import AbstractScenario
from fsf_core.scenarios.scenario_executor import ScenarioExecutorClass
from campaign_phase import CampaignPhase


class CampaignScenario(AbstractScenario):
    TrackerId = "'''
        + tracker(p["key"])
        + """"
    Subject = """
        + repr(p["name"])
        + """
    Description = """
        + repr(description(p))
        + """

    def __init__(self, model):
        super().__init__()
        self.model = model

    def run(self):
        CampaignPhase(self.model).execute()


def run(*args):
    ScenarioExecutorClass().Run()


if __name__ == "__main__":
    run()
""",
        encoding="utf-8",
    )
    model = defaults()
    props = {}
    for key, value in model.items():
        kind = (
            "boolean"
            if isinstance(value, bool)
            else "integer"
            if isinstance(value, int)
            else "array"
            if isinstance(value, list)
            else "string"
        )
        props[key] = {"title": key.replace("_", " ").capitalize(), "type": kind, "default": value}
        if kind == "array":
            props[key]["items"] = {"type": "string"}
        if key == "mode":
            props[key]["enum"] = ["safe"]
    write_json(
        folder / "descriptor.json",
        {
            "resources": [
                {
                    "engine": "ai_python.exe",
                    "entryscript": "main.py",
                    "scenario_type": 1,
                    "version": 2,
                    "supported_platforms": (
                        {"ubuntu": ">=0.0", "debian": ">=0.0"}
                        if p["action"] == "compress"
                        else {"ubuntu": ">=0.0", "debian": ">=0.0", "windows": ">=0.0"}
                    ),
                    "schema": {"type": "object", "required": list(props), "properties": props},
                    "uiSchema": {"ui:order": list(props)},
                }
            ]
        },
    )
    write_json(folder / "model.json", model)
    (folder / "version.txt").write_text("1.0.0", encoding="utf-8")
    if p["action"] == "compress":
        with (folder / "requirements.txt").open("a", encoding="utf-8") as handle:
            handle.write("\nzstandard==0.25.0\n")
    return {
        "key": p["key"],
        "path": str(folder),
        "source_sha256": hashlib.sha256((folder / "campaign_runtime.py").read_bytes()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--patch", action="store_true")
    parser.add_argument("--profile", choices=[p["key"] for p in PROFILES])
    args = parser.parse_args()
    if args.patch:
        for p in PROFILES:
            if args.profile is None or args.profile == p["key"]:
                patch(args.output, p)
    else:
        materialize(args.output)


if __name__ == "__main__":
    main()
