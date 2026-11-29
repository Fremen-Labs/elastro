"""Unit tests for shards collector."""

import json
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from elastro.core.client import ElasticsearchClient
from elastro.health.collectors.base import CollectContext
from elastro.health.collectors.shards import ShardsCollector

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "health"


class TestShardsCollector(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads((FIXTURES / "cat_shards_mixed.json").read_text())
        self.mock_es = MagicMock()
        self.mock_es.cat.shards.return_value = self.rows
        self.mock_client = MagicMock(spec=ElasticsearchClient)
        self.mock_client.client = self.mock_es
        self.ctx = CollectContext(client=self.mock_client)

    def test_collect_returns_analysis(self):
        result = ShardsCollector().collect(self.ctx)
        self.assertEqual(result.status, "ok")
        analysis = result.data["analysis"]
        self.assertEqual(analysis["total_shards"], 6)
        self.assertEqual(analysis["oversharded_count"], 4)
        self.mock_es.cat.shards.assert_called_once()
        headers = self.mock_es.cat.shards.call_args.kwargs["h"]
        self.assertIn("docs", headers)

    def test_collect_filters_system_overshards_before_truncation(self):
        rows = [
            {
                "index": f".sys-{i}",
                "shard": "0",
                "prirep": "p",
                "state": "STARTED",
                "store": "100b",
                "node": "n1",
            }
            for i in range(60)
        ]
        rows.extend(
            [
                {
                    "index": "elastro-health-audit",
                    "shard": "0",
                    "prirep": "p",
                    "state": "STARTED",
                    "store": "200b",
                    "node": "n1",
                },
                {
                    "index": "gold-user",
                    "shard": "0",
                    "prirep": "p",
                    "state": "STARTED",
                    "store": "300b",
                    "node": "n1",
                },
                {
                    "index": "gold-user",
                    "shard": "0",
                    "prirep": "r",
                    "state": "STARTED",
                    "store": "300b",
                    "node": "n2",
                },
            ]
        )
        self.mock_es.cat.shards.return_value = rows
        analysis = ShardsCollector().collect(self.ctx).data["analysis"]
        self.assertEqual(analysis["total_shards"], 63)
        self.assertEqual(analysis["oversharded_count"], 2)
        self.assertEqual(
            [row["index"] for row in analysis["oversharded"]],
            ["gold-user", "gold-user"],
        )

    @patch("elastro.health.collectors.shards.IndexManager")
    def test_explain_allocation_for_index(self, mock_index_manager_cls):
        from elastro.health.collectors.shards import explain_allocation

        mock_index_manager_cls.return_value.allocation_explain.return_value = {
            "allocate_explanation": "blocked",
        }
        payload = explain_allocation(self.ctx, index_name="logs-000001")
        self.assertEqual(payload["allocate_explanation"], "blocked")

    def test_explain_allocation_no_unassigned_shards(self):
        from elastro.health.collectors.shards import explain_allocation

        class BadRequest(Exception):
            status_code = 400

            def __str__(self) -> str:
                return "No shard was specified"

        self.mock_client.is_connected.return_value = True
        self.mock_client.get_client.return_value = self.mock_es
        self.mock_es.cluster.allocation_explain.side_effect = BadRequest()
        payload = explain_allocation(self.ctx)
        self.assertEqual(payload["message"], "no unassigned shards to explain")


if __name__ == "__main__":
    unittest.main()
