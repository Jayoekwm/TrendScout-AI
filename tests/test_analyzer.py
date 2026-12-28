
import unittest

from src.analyzer import Product, analyze_product, explain


class TestProductAnalyzer(unittest.TestCase):

    def test_valid_product(self):
        product = Product(
            name="Wireless Headphones",
            search_growth=85,
            competition=40,
            profit_margin=70,
        )

        result = analyze_product(product)

        self.assertEqual(result["product"], "Wireless Headphones")
        self.assertEqual(result["score"], 73.0)
        self.assertEqual(result["rating"], "Moderate Potential")

    def test_high_potential(self):
        product = Product("Product A", 100, 0, 100)

        result = analyze_product(product)

        self.assertEqual(result["rating"], "High Potential")

    def test_low_potential(self):
        product = Product("Product B", 10, 90, 10)

        result = analyze_product(product)

        self.assertEqual(result["rating"], "Low Potential")

    def test_invalid_metric(self):
        product = Product("Product C", 120, 40, 70)

        with self.assertRaises(ValueError):
            analyze_product(product)

    def test_empty_name(self):
        product = Product(" ", 80, 30, 70)

        with self.assertRaises(ValueError):
            analyze_product(product)

    def test_breakdown_sums_to_score(self):
        result = analyze_product(Product("Mug", 85, 40, 70))
        self.assertAlmostEqual(sum(result["breakdown"].values()), result["score"], places=1)
        self.assertEqual(result["breakdown"]["search_growth"], 34.0)

    def test_explanation_names_strengths_and_weaknesses(self):
        reasons = explain(Product("Mug", 85, 80, 20))
        self.assertTrue(any("Strong search growth" in r for r in reasons))
        self.assertTrue(any("Crowded market" in r for r in reasons))
        self.assertTrue(any("Thin profit margin" in r for r in reasons))

    def test_explanation_empty_for_middling_metrics(self):
        self.assertEqual(explain(Product("Mug", 50, 50, 50)), [])


if __name__ == "__main__":
    unittest.main()
