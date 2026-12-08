import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("profile_tools", ROOT / "profile_tools.py")
profile_tools = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(profile_tools)


class ProfileSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles = json.loads((ROOT / "profiles.json").read_text(encoding="utf-8"))

    def test_all_fifteen_profiles_are_present(self):
        self.assertEqual(15, len(self.profiles))
        self.assertEqual(
            {
                "cisco_ios_xe_cve_2023_20198_20273",
                "cisco_smart_install_cve_2018_0171",
                "cisco_management_plane_exposure",
                "cisco_trusted_provider_path_reachability",
                "exchange_proxylogon_cve_2021_26855",
                "fortigate_cve_2018_13379",
                "fortigate_cve_2023_27997",
                "fortigate_cve_2024_21762",
                "fortigate_cve_2024_55591_2025_24472",
            },
            set(self.profiles) - {
                "adobe_aem_exposure_hardening",
                "check_point_vpn_cve_2024_24919",
                "cisco_asa_cve_2025_20362_20363",
                "cisco_secure_email_cve_2025_20393",
                "citrix_netscaler_cve_2023_4966",
                "palo_alto_globalprotect_cve_2026_0257",
            },
        )

    def test_descriptions_are_generated_from_runtime_matrix(self):
        for profile_id, profile in self.profiles.items():
            with self.subTest(profile=profile_id):
                config = json.loads((ROOT / "configs" / f"{profile_id}.json").read_text())
                self.assertEqual(
                    profile_tools.scenario_description(profile),
                    config["scenario_description"],
                )
                self.assertIn(
                    profile_tools.affected_release_text(profile),
                    config["scenario_description"],
                )
                self.assertIn(
                    profile_tools.fixed_release_text(profile),
                    config["scenario_description"],
                )
                self.assertIn("does not prove exploitability", config["scenario_description"])

    def test_request_shapes_are_fixed_bounded_and_non_state_changing(self):
        for profile_id, profile in self.profiles.items():
            with self.subTest(profile=profile_id):
                self.assertTrue(profile["product_aliases"])
                self.assertIn("version_policy", profile)
                self.assertLessEqual(len(profile["requests"]), 8)
                for request in profile["requests"]:
                    self.assertIn(request["method"], {"GET", "HEAD", "POST", "CONNECT"})
                    self.assertNotIn(request["method"], {"PUT", "PATCH", "DELETE"})
                    self.assertLessEqual(len(request.get("path", "")), 512)
                    if request["method"] != "CONNECT":
                        self.assertTrue(request["path"].startswith("/"))
                        self.assertIn("{canary}", request["path"] + request.get("body", ""))
                    self.assertLessEqual(len(request.get("body", "")), 1024)

    def test_profiles_contain_no_sensitive_paths_credentials_or_exploit_payloads(self):
        serialized = json.dumps(
            [request for profile in self.profiles.values() for request in profile["requests"]]
        ).lower()
        for forbidden in (
            "/etc/passwd",
            "/etc/shadow",
            "repair/sam",
            "winnt/sam",
            "cmd.exe",
            "powershell",
            "admin=",
            "authorization: basic",
            "transfer-encoding",
            "websocket",
        ):
            self.assertNotIn(forbidden, serialized)

    def test_prerequisite_and_actor_tag_rules(self):
        self.assertIn(
            "SSL-VPN web-mode or tunnel-mode is enabled",
            self.profiles["fortigate_cve_2018_13379"]["prerequisites"],
        )
        self.assertTrue(
            self.profiles["cisco_trusted_provider_path_reachability"]["requires_source_zone"]
        )
        for profile_id, profile in self.profiles.items():
            if profile_id.startswith("fortigate_"):
                self.assertNotIn("Salt Typhoon", profile["tags"])

    def test_tag_contracts(self):
        for profile_id, profile in self.profiles.items():
            tags = set(profile["tags"])
            self.assertTrue({"Initial Access", "Config Safe"}.issubset(tags))
            self.assertTrue(tags & {"Network", "Web App"})
            cves = {tag for tag in tags if tag.startswith("CVE-")}
            if cves:
                self.assertTrue({"T1190", "Vulnerability Exploitation"}.issubset(tags))
            if profile_id == "cisco_management_plane_exposure":
                self.assertTrue({"T1078", "T1133", "Cisco", "Network"}.issubset(tags))
            if profile_id == "cisco_trusted_provider_path_reachability":
                self.assertIn("T1199", tags)

    def test_aem_is_all_supported_exposure_control(self):
        profile = self.profiles["adobe_aem_exposure_hardening"]
        self.assertEqual("all_supported", profile["version_policy"]["mode"])
        self.assertNotIn("T1190", profile["tags"])
        self.assertTrue(all(item["method"] == "HEAD" for item in profile["requests"]))


if __name__ == "__main__":
    unittest.main()
