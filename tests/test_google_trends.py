import unittest
from unittest.mock import patch, Mock

from src.collectors.google_trends import GoogleTrendsRSSProvider


class TestGoogleTrendsProvider(unittest.TestCase):

    @patch("src.collectors.google_trends.requests.get")
    def test_fetch_returns_observations(self, mock_get):
        mock_response = Mock()
        mock_response.content = b"""
        <rss>
          <channel>
            <item>
              <title>Example Search Trend</title>
              <pubDate>Sat, 26 Dec 2026 12:00:00 GMT</pubDate>
              <link>https://example.com/trend</link>
            </item>
          </channel>
        </rss>
        """
        mock_get.return_value = mock_response

        provider = GoogleTrendsRSSProvider()
        results = provider.fetch("US")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].product_name, "Example Search Trend")
        self.assertEqual(results[0].metric, "trending_rank")
        self.assertEqual(results[0].value, 1.0)

    @patch("src.collectors.google_trends.requests.get")
    def test_ranks_are_contiguous_when_items_are_skipped(self, mock_get):
        mock_response = Mock()
        mock_response.content = b"""
        <rss><channel>
          <item><title>First</title><pubDate>Sat, 26 Dec 2026 12:00:00 GMT</pubDate></item>
          <item><title>   </title><pubDate>Sat, 26 Dec 2026 12:00:00 GMT</pubDate></item>
          <item><title>Second</title><pubDate>Sat, 26 Dec 2026 12:00:00 GMT</pubDate></item>
        </channel></rss>
        """
        mock_get.return_value = mock_response
        results = GoogleTrendsRSSProvider().fetch("US")
        self.assertEqual([r.value for r in results], [1.0, 2.0])

    def test_rejects_invalid_geography(self):
        provider = GoogleTrendsRSSProvider()

        with self.assertRaises(ValueError):
            provider.fetch("USA")


if __name__ == "__main__":
    unittest.main()
