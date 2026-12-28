import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src import cli, database, suppliers


class TestRanking(unittest.TestCase):
    def sample(self):
        return [
            {"id": 1, "supplier_name": "A", "source": "manual", "unit_price": 10.0,
             "min_order": 10, "shipping_days": 20, "rating": 4.0, "url": None},
            {"id": 2, "supplier_name": "B", "source": "manual", "unit_price": 12.0,
             "min_order": 1, "shipping_days": 5, "rating": 5.0, "url": None},
        ]

    def test_equal_weights_rank_balanced_supplier_first(self):
        ranked = suppliers.rank_suppliers(self.sample())
        # A: price 100, rating 80, shipping 25, moq 10 -> 53.75
        # B: price 83.3, rating 100, shipping 100, moq 100 -> 95.8
        self.assertEqual(ranked[0]["supplier_name"], "B")
        self.assertEqual(ranked[0]["score"], 95.8)
        self.assertEqual(ranked[1]["score"], 53.8)

    def test_custom_weights_must_sum_to_one(self):
        with self.assertRaises(ValueError):
            suppliers.rank_suppliers(self.sample(), {"price": 0.5, "rating": 0.1, "shipping": 0.1, "min_order": 0.1})

    def test_empty_list(self):
        self.assertEqual(suppliers.rank_suppliers([]), [])

    def test_profit_estimate(self):
        result = suppliers.estimate_profit(
            retail_price=50, unit_cost=20, shipping_cost=5,
            platform_fee_pct=10, ad_cost_per_sale=5,
        )
        # fees 5; profit 50-20-5-5-5 = 15; margin 30%
        self.assertEqual(result, {"profit_per_unit": 15.0, "margin_pct": 30.0})

    def test_profit_rejects_bad_inputs(self):
        with self.assertRaises(ValueError):
            suppliers.estimate_profit(retail_price=0, unit_cost=1)
        with self.assertRaises(ValueError):
            suppliers.estimate_profit(retail_price=10, unit_cost=-1)

    def test_trending_match(self):
        self.assertTrue(suppliers.is_trending("Wireless Headphones", ["best wireless headphones deals"]))
        self.assertFalse(suppliers.is_trending("Desk Lamp", ["Taylor Swift"]))


class TestSupplierCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(database, "DATABASE_PATH", Path(self.tmp.name) / "t.db")
        self.patch.start()
        database.initialize_database()
        cli.main(["add", "Desk Lamp", "50", "60", "45"])

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_add_rank_and_profit_flow(self):
        self.assertEqual(cli.main(["supplier-add", "1", "Shop A", "alibaba", "10", "5", "20", "4.2"]), 0)
        self.assertEqual(cli.main(["supplier-add", "1", "Shop B", "aliexpress", "12", "1", "5", "4.8"]), 0)
        self.assertEqual(cli.main(["set-retail", "1", "40"]), 0)
        self.assertEqual(cli.main(["profit", "1", "--fee", "10"]), 0)
        ranked = suppliers.rank_suppliers(database.get_suppliers(1))
        self.assertEqual(ranked[0]["supplier_name"], "Shop B")

    def test_profit_requires_price_and_supplier(self):
        self.assertEqual(cli.main(["profit", "1"]), 1)

    def test_invalid_supplier_rejected(self):
        self.assertEqual(cli.main(["supplier-add", "1", "Bad", "manual", "10", "1", "5", "9"]), 1)


if __name__ == "__main__":
    unittest.main()


class TestIsTrending(unittest.TestCase):
    def test_matches_whole_phrase_case_insensitively(self):
        from src.suppliers import is_trending
        self.assertTrue(is_trending("Desk Lamp", ["best DESK LAMP deals"]))

    def test_does_not_match_partial_words(self):
        from src.suppliers import is_trending
        self.assertFalse(is_trending("Lamp", ["Lampshade sale", "Lamps"]))

    def test_empty_name_never_matches(self):
        from src.suppliers import is_trending
        self.assertFalse(is_trending("  ", ["anything"]))
