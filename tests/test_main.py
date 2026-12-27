import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from src import database
from src.collectors.google_trends import GoogleTrendsRSSProvider
from src.main import build_report, matching_products, save_new


FEED = b"""
<rss xmlns:ht="https://trends.google.com/trending/rss"><channel><item>
  <title>best phone stands</title>
  <ht:approx_traffic>2,000+</ht:approx_traffic>
  <pubDate>Sat, 26 Dec 2026 12:00:00 GMT</pubDate>
</item></channel></rss>
"""


class TestPipeline(unittest.TestCase):

    @patch("src.collectors.google_trends.requests.get")
    def test_collect_save_and_report(self, mock_get):
        mock_get.return_value = Mock(content=FEED)
        observations = GoogleTrendsRSSProvider().collect("US")

        self.assertEqual(
            [item.value for item in observations], [1.0, 2000.0]
        )

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.db"

            with patch.object(database, "DATABASE_PATH", path):
                database.initialize_database()
                self.assertEqual(save_new(observations), 2)
                self.assertEqual(save_new(observations), 0)

        report = build_report(observations, [{"name": "EXAMPLE Phone Stand"}])
        self.assertIn("2,000+ searches", report)
        self.assertIn('Phone Stand: trend "best phone stands"', report)

    def test_no_partial_word_matches(self):
        self.assertEqual(matching_products("carpet sale", ["Pet"]), [])


if __name__ == "__main__":
    unittest.main()
