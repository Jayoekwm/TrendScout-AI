import os
import unittest
from unittest.mock import Mock, patch

from src.collectors.wikipedia import weekly_change
from src.export_trends import load_ai_summary, load_interest


class TestInterestAndAI(unittest.TestCase):

    def test_weekly_change(self):
        result = weekly_change([10] * 7 + [15] * 7)

        self.assertEqual(result, {"weekly_views": 105, "change_percent": 50.0})
        self.assertIsNone(weekly_change([1] * 5))

    @patch("src.export_trends.time.sleep")
    @patch("src.export_trends.fetch_interest")
    def test_interest_sorted_by_change(self, mock_fetch, _sleep):
        mock_fetch.side_effect = [
            {"weekly_views": 900, "change_percent": -5.0},
            {"weekly_views": 900, "change_percent": 9.0},
        ]

        names = [r["name"] for r in load_interest(["A|A", "B|B"])]

        self.assertEqual(names, ["B", "A"])

    @patch.dict(os.environ, {}, clear=True)
    def test_ai_skipped_without_key(self):
        self.assertIsNone(load_ai_summary([{"name": "A"}]))

    @patch.dict(os.environ, {"GEMINI_API_KEY": "k"})
    @patch("src.ai.requests.post")
    def test_ai_summary(self, mock_post):
        mock_post.return_value = Mock(json=lambda: {
            "candidates": [{"content": {"parts": [{"text": "Try A."}]}}]
        })
        interest = [{"name": "A", "weekly_views": 1, "change_percent": 2.0}]

        self.assertEqual(load_ai_summary(interest), "Try A.")


if __name__ == "__main__":
    unittest.main()
