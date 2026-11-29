"""Unit tests for oversharding rule."""

import unittest

from elastro.health.rules.engine import RuleContext
from elastro.health.rules.oversharding import oversharding_findings


class TestOvershardingRule(unittest.TestCase):
    def test_emits_findings_for_mis_sized_shards(self):
        ctx = RuleContext(
            collector_data={
                "shards": {
                    "analysis": {
                        "oversharded_count": 12,
                        "undersharded_count": 2,
                        "avg_bytes": 1024 * 1024,
                        "overshard_threshold_bytes": 1024 * 1024,
                        "undershard_threshold_bytes": 50 * 1024**3,
                    }
                }
            }
        )
        findings = oversharding_findings(ctx)
        ids = {finding.id for finding in findings}
        self.assertIn("shards.oversharded", ids)
        self.assertIn("shards.undersharded", ids)

    def test_no_findings_without_analysis(self):
        self.assertEqual(oversharding_findings(RuleContext()), [])

    def test_skips_system_index_overshards(self):
        ctx = RuleContext(
            collector_data={
                "shards": {
                    "analysis": {
                        "oversharded_count": 4,
                        "undersharded_count": 0,
                        "overshard_threshold_bytes": 1024 * 1024,
                        "oversharded": [
                            {"index": ".async-search", "store_bytes": 100},
                            {"index": ".apm-source-map", "store_bytes": 200},
                            {
                                "index": ".ds-.kibana-event-log-ds-000007",
                                "store_bytes": 300,
                            },
                        ],
                    }
                }
            }
        )
        ids = {finding.id for finding in oversharding_findings(ctx)}
        self.assertNotIn("shards.oversharded", ids)

    def test_skips_elastro_health_overshards_keeps_user_indices(self):
        ctx = RuleContext(
            collector_data={
                "shards": {
                    "analysis": {
                        "oversharded_count": 3,
                        "undersharded_count": 0,
                        "overshard_threshold_bytes": 1024 * 1024,
                        "oversharded": [
                            {"index": "elastro-health-audit", "store_bytes": 100},
                            {
                                "index": "elastro-health-assessments",
                                "store_bytes": 200,
                            },
                            {"index": "gold-device-latest", "store_bytes": 300},
                        ],
                    }
                }
            }
        )
        findings = oversharding_findings(ctx)
        oversharded = next(item for item in findings if item.id == "shards.oversharded")
        self.assertEqual(oversharded.metadata["oversharded_count"], 1)
        self.assertEqual(oversharded.affected_resources, ["gold-device-latest"])

    def test_skips_elastro_health_overshards_when_only_managed_indices(self):
        ctx = RuleContext(
            collector_data={
                "shards": {
                    "analysis": {
                        "oversharded_count": 1,
                        "undersharded_count": 0,
                        "overshard_threshold_bytes": 1024 * 1024,
                        "oversharded": [
                            {"index": "elastro-health-audit", "store_bytes": 100},
                        ],
                    }
                }
            }
        )
        ids = {finding.id for finding in oversharding_findings(ctx)}
        self.assertNotIn("shards.oversharded", ids)


if __name__ == "__main__":
    unittest.main()
