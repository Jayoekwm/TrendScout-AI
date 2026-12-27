import unittest

from src.profit import calculate_profit, rank_file


class TestProfit(unittest.TestCase):

    def test_profit_and_margin(self):
        result = calculate_profit(20, 4, 3, 10, 5)

        self.assertEqual(result["profit"], 6.0)
        self.assertEqual(result["margin_percent"], 30.0)

    def test_rejects_zero_price(self):
        with self.assertRaises(ValueError):
            calculate_profit(0, 1, 1, 5, 1)

    def test_ranked_best_first(self):
        profits = [result["profit"] for result in rank_file()]

        self.assertEqual(profits, sorted(profits, reverse=True))


if __name__ == "__main__":
    unittest.main()
