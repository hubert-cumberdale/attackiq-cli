import inspect
import json
import unittest
from pathlib import Path

from custom_scenarios_import import load_probe_module

probe = load_probe_module()
ROOT = Path(__file__).resolve().parents[1]
PROFILES = json.loads((ROOT / "profiles.json").read_text(encoding="utf-8"))


def invoke(
    profile,
    *,
    product=None,
    version="1.5",
    target="https://edge.example.invalid",
    approved=True,
    prerequisites=True,
    source_zone="approved-provider",
    source_zone_approved=True,
    transport=None,
):
    kwargs = {}
    if transport is not None:
        kwargs["transport"] = transport
    return probe.execute_probe(
        target,
        product or profile["product_aliases"][0],
        version,
        approved,
        prerequisites,
        source_zone,
        source_zone_approved,
        5,
        True,
        profile,
        **kwargs,
    )


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.profile = {
            "product_aliases": ["Example Edge"],
            "version_policy": {
                "mode": "ranges",
                "scheme": "numeric",
                "rules": [
                    {
                        "family": "Example 1.x",
                        "min": "1.0",
                        "max": "1.9.9",
                        "affected": "Example 1.0-1.9.9",
                        "fixed": "2.0",
                    }
                ],
            },
            "prerequisites": ["feature enabled"],
            "requests": [{"method": "HEAD", "path": "/probe?canary={canary}"}],
        }

    def _run_with_outcome(self, status_code, outcome):
        def transport(*_args):
            return probe.Observation(status_code, 12, 42, outcome)

        return invoke(self.profile, product="Example Edge", transport=transport)

    def test_positive_response_is_only_possible_exposure(self):
        result = self._run_with_outcome(200, "possible_exposure")
        self.assertTrue(result.phase_success)
        self.assertEqual("possible_exposure", result.outcome)

    def test_block_redirect_and_timeout_are_not_success(self):
        self.assertEqual("blocked", self._run_with_outcome(404, "blocked").outcome)
        self.assertEqual("redirected", self._run_with_outcome(302, "redirected").outcome)

        def timeout(*_args):
            raise probe.ProbeTransportError("timeout")

        result = invoke(self.profile, product="Example Edge", transport=timeout)
        self.assertEqual("timeout", result.outcome)
        self.assertEqual("network", result.observations[0].status_class)

    def test_runtime_cannot_supply_or_broaden_version_range(self):
        parameters = inspect.signature(probe.execute_probe).parameters
        self.assertNotIn("expected_version_range", parameters)
        self.assertNotIn("version_range", parameters)

    def test_all_gate_mismatches_prevent_transport(self):
        cases = (
            ({"approved": False}, "approval_required"),
            ({"product": "Other Product"}, "product_mismatch"),
            ({"version": ""}, "missing_version"),
            ({"version": "definitely not a version"}, "malformed_version"),
            ({"version": "2.0"}, "version_mismatch"),
            ({"prerequisites": False}, "prerequisites_unconfirmed"),
        )
        for arguments, expected_reason in cases:
            with self.subTest(reason=expected_reason):
                calls = []

                def record_transport(*args, recorded=calls):
                    recorded.append(args)

                result = invoke(
                    self.profile,
                    product=arguments.pop("product", "Example Edge"),
                    transport=record_transport,
                    **arguments,
                )
                self.assertEqual(expected_reason, result.gate_reason)
                self.assertEqual([], calls)

    def test_source_zone_gate_prevents_transport(self):
        profile = dict(self.profile, requires_source_zone=True)
        calls = []
        result = invoke(
            profile,
            product="Example Edge",
            source_zone_approved=False,
            transport=lambda *args: calls.append(args),
        )
        self.assertEqual("source_zone_not_approved", result.gate_reason)
        self.assertEqual([], calls)

    def test_vendor_suffix_and_hotfix_formats(self):
        self.assertLess(
            probe._compare_versions(
                probe.parse_vendor_version("PAN-OS 11.1.4-h32").release,
                probe.parse_vendor_version("11.1.4-h33").release,
            ),
            0,
        )
        self.assertLess(
            probe._compare_versions(
                probe.parse_vendor_version("Cisco IOS XE 17.9.4").release,
                probe.parse_vendor_version("17.9.4a").release,
            ),
            0,
        )
        parsed = probe.parse_vendor_version(
            "Check Point R81.20 Jumbo Hotfix Accumulator Take 65",
            "checkpoint",
        )
        self.assertEqual(65, parsed.hotfix_take)
        self.assertEqual(
            (15, 2, 5, 5, 10),
            probe.parse_vendor_version("Cisco IOS 15.2(5)E10", "cisco_ios").release,
        )
        self.assertEqual(
            (15, 2, 792, 10),
            probe.parse_vendor_version("Exchange Server 2019 15.2.792.10").release,
        )

    def test_smart_install_is_connect_only_and_sends_no_bytes(self):
        profile = PROFILES["cisco_smart_install_cve_2018_0171"]
        calls = []

        def transport(*args):
            calls.append(args)
            return probe.Observation(None, 1, None, "possible_exposure")

        result = invoke(
            profile,
            product="Cisco IOS XE",
            version="16.6.1",
            target="tcp://switch.example.invalid:4786",
            transport=transport,
        )
        self.assertEqual("executed", result.decision)
        self.assertEqual("CONNECT", calls[0][0])
        self.assertIsNone(calls[0][3])

    def test_smart_install_requires_explicit_port_4786(self):
        profile = PROFILES["cisco_smart_install_cve_2018_0171"]
        with self.assertRaises(probe.ProbeConfigurationError):
            invoke(
                profile,
                product="Cisco IOS XE",
                version="16.6.1",
                target="tcp://switch.example.invalid:443",
            )

    def test_profile_headers_reject_control_characters_before_transport(self):
        profile = dict(
            self.profile,
            requests=[
                {
                    "method": "HEAD",
                    "path": "/probe?canary={canary}",
                    "headers": {"X-Probe": "safe\r\nX-Injected: value"},
                }
            ],
        )
        calls = []

        with self.assertRaises(probe.ProbeConfigurationError):
            invoke(profile, product="Example Edge", transport=lambda *args: calls.append(args))

        self.assertEqual([], calls)


class AdvisoryBoundaryTests(unittest.TestCase):
    def assertAffected(self, profile_id, product, version):
        self.assertTrue(
            probe.version_is_affected(product, version, PROFILES[profile_id]),
            f"expected {profile_id} {product} {version} to be affected",
        )

    def assertFixed(self, profile_id, product, version):
        self.assertFalse(
            probe.version_is_affected(product, version, PROFILES[profile_id]),
            f"expected {profile_id} {product} {version} to be fixed/nonaffected",
        )

    def test_fortigate_boundaries(self):
        cases = (
            ("fortigate_cve_2018_13379", "FortiOS", "5.4.6", "5.4.12", "5.4.13"),
            ("fortigate_cve_2018_13379", "FortiOS", "5.6.3", "5.6.7", "5.6.8"),
            ("fortigate_cve_2018_13379", "FortiOS", "6.0.0", "6.0.4", "6.0.5"),
            ("fortigate_cve_2023_27997", "FortiOS", "7.2.0", "7.2.4", "7.2.5"),
            ("fortigate_cve_2023_27997", "FortiOS", "7.0.0", "7.0.11", "7.0.12"),
            ("fortigate_cve_2024_21762", "FortiOS", "7.4.0", "7.4.2", "7.4.3"),
            ("fortigate_cve_2024_21762", "FortiOS", "7.2.0", "7.2.6", "7.2.7"),
            ("fortigate_cve_2024_21762", "FortiOS", "7.0.0", "7.0.13", "7.0.14"),
            ("fortigate_cve_2024_21762", "FortiOS", "6.4.0", "6.4.14", "6.4.15"),
            ("fortigate_cve_2024_21762", "FortiOS", "6.2.0", "6.2.15", "6.2.16"),
            ("fortigate_cve_2024_55591_2025_24472", "FortiOS", "7.0.0", "7.0.16", "7.0.17"),
        )
        for profile_id, product, lower, upper, fixed in cases:
            with self.subTest(profile=profile_id, lower=lower):
                self.assertAffected(profile_id, product, lower)
                self.assertAffected(profile_id, product, upper)
                self.assertFixed(profile_id, product, fixed)
        self.assertAffected("fortigate_cve_2024_21762", "FortiOS", "6.0.99")

    def test_fortios_6k7k_exceptions(self):
        profile_id = "fortigate_cve_2023_27997"
        self.assertAffected(profile_id, "FortiOS-6K7K", "6.2.7")
        self.assertFixed(profile_id, "FortiOS-6K7K", "6.2.8")
        self.assertAffected(profile_id, "FortiOS-6K7K", "6.2.9")
        self.assertAffected(profile_id, "FortiOS-6K7K", "7.0.10")
        self.assertFixed(profile_id, "FortiOS-6K7K", "7.0.11")
        self.assertFixed(profile_id, "FortiOS-6K7K", "7.0.12")

    def test_cisco_ios_xe_build_suffix_boundaries(self):
        profile_id = "cisco_ios_xe_cve_2023_20198_20273"
        self.assertAffected(profile_id, "Cisco IOS XE", "17.9.4")
        self.assertFixed(profile_id, "Cisco IOS XE", "17.9.4a")
        self.assertAffected(profile_id, "Cisco IOS XE", "17.6.6")
        self.assertFixed(profile_id, "Cisco IOS XE", "17.6.6a")
        self.assertFixed(profile_id, "Cisco IOS XE", "16.12.9")
        self.assertAffected(profile_id, "Cisco Catalyst 3650 IOS XE", "16.12.9")
        self.assertFixed(profile_id, "Cisco Catalyst 3650 IOS XE", "16.12.10a")

    def test_exchange_build_boundaries(self):
        profile_id = "exchange_proxylogon_cve_2021_26855"
        self.assertAffected(profile_id, "Exchange 2013", "15.0.1497.11")
        self.assertFixed(profile_id, "Exchange 2013", "15.0.1497.12")
        self.assertAffected(profile_id, "Exchange 2016", "15.1.2176.8")
        self.assertFixed(profile_id, "Exchange 2016", "15.1.2176.9")
        self.assertAffected(profile_id, "Exchange 2019", "15.2.792.9")
        self.assertFixed(profile_id, "Exchange 2019", "15.2.792.10")

    def test_existing_vendor_boundaries(self):
        self.assertAffected("citrix_netscaler_cve_2023_4966", "NetScaler ADC", "14.1-8.49")
        self.assertFixed("citrix_netscaler_cve_2023_4966", "NetScaler ADC", "14.1-8.50")
        self.assertAffected("citrix_netscaler_cve_2023_4966", "NetScaler ADC FIPS", "13.1-37.163")
        self.assertFixed("citrix_netscaler_cve_2023_4966", "NetScaler ADC FIPS", "13.1-37.164")
        self.assertAffected("palo_alto_globalprotect_cve_2026_0257", "GlobalProtect", "11.1.4-h32")
        self.assertFixed("palo_alto_globalprotect_cve_2026_0257", "GlobalProtect", "11.1.4-h33")
        self.assertAffected("cisco_secure_email_cve_2025_20393", "Cisco ESA", "16.0.4-015")
        self.assertFixed("cisco_secure_email_cve_2025_20393", "Cisco ESA", "16.0.4-016")
        self.assertAffected("cisco_asa_cve_2025_20362_20363", "Cisco ASA", "9.16.4.84")
        self.assertFixed("cisco_asa_cve_2025_20362_20363", "Cisco ASA", "9.16.4.85")

    def test_checkpoint_hotfix_marker_is_fixed(self):
        profile_id = "check_point_vpn_cve_2024_24919"
        self.assertAffected(profile_id, "Check Point Security Gateway", "R81.20 Take 65")
        self.assertFixed(
            profile_id,
            "Check Point Security Gateway",
            "R81.20 Take 65 Hotfix CVE-2024-24919",
        )


if __name__ == "__main__":
    unittest.main()
