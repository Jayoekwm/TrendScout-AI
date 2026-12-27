import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from src import database
from src.collectors.base import MarketObservation


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.db"
        self.patch = mock.patch.object(database, "DATABASE_PATH", self.path)
        self.patch.start()
        database.initialize_database()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_add_and_list_products(self):
        pid = database.add_product("Headphones", 80, 40, 70)
        products = database.get_products()
        self.assertEqual(products[0]["id"], pid)
        self.assertEqual(products[0]["name"], "Headphones")

    def test_update_and_delete_product(self):
        pid = database.add_product("Mug", 10, 10, 10)
        self.assertTrue(database.update_product(pid, "Mug XL", 20, 20, 20))
        self.assertEqual(database.get_products()[0]["name"], "Mug XL")
        self.assertTrue(database.delete_product(pid))
        self.assertEqual(database.get_products(), [])

    def test_rejects_out_of_range_metric(self):
        with self.assertRaises(ValueError):
            database.add_product("Bad", 101, 10, 10)

    def test_store_and_filter_observations(self):
        obs = MarketObservation(
            product_name="Test Trend",
            source="google_trends_rss",
            metric="trending_rank",
            value=1.0,
            unit="rank",
            geography="US",
            observed_at=datetime.now(timezone.utc).isoformat(),
        )
        database.add_market_observation(obs)
        rows = database.get_market_observations(product_name="Test Trend")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["geography"], "US")
        with self.assertRaises(ValueError):
            database.get_market_observations(limit=0)


if __name__ == "__main__":
    unittest.main()
