import unittest

from src.score_products import score_file


class TestScoreProducts(unittest.TestCase):

    def test_products_are_sorted_best_first(self):
        scores = [result["score"] for result in score_file()]

        self.assertTrue(scores)
        self.assertEqual(scores, sorted(scores, reverse=True))


if __name__ == "__main__":
    unittest.main()
