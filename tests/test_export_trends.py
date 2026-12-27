import unittest

from src.collectors.base import MarketObservation
from src.export_trends import build_payload


class TestExportTrends(unittest.TestCase):

    def test_payload_joins_rank_and_searches(self):
        common = ("google_trends_rss",)
        observations = [
            MarketObservation("A", *common, "trending_rank", 1.0, "rank", "US", "2026-12-26T12:00:00+00:00"),
            MarketObservation("A", *common, "approx_traffic", 500.0, "searches", "US", "2026-12-26T12:00:00+00:00"),
        ]

        self.assertEqual(
            build_payload(observations)["trends"],
            [{"rank": 1, "title": "A", "searches": 500.0}],
        )


if __name__ == "__main__":
    unittest.main()
