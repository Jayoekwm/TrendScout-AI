import os
import unittest
from unittest.mock import Mock, patch

from src.export_trends import load_ebay


class TestEbay(unittest.TestCase):

    @patch.dict(os.environ, {}, clear=True)
    def test_skipped_without_keys(self):
        self.assertEqual(load_ebay(["phone stand"]), [])

    @patch.dict(os.environ, {"EBAY_CLIENT_ID": "a", "EBAY_CLIENT_SECRET": "b"})
    @patch("src.collectors.ebay.requests.get")
    @patch("src.collectors.ebay.requests.post")
    def test_returns_listings(self, mock_post, mock_get):
        mock_post.return_value = Mock(json=lambda: {"access_token": "t"})
        mock_get.return_value = Mock(json=lambda: {"itemSummaries": [{
            "title": "Stand",
            "price": {"value": "9.99", "currency": "USD"},
            "itemWebUrl": "https://www.ebay.com/itm/1",
        }]})

        result = load_ebay(["phone stand"])

        self.assertEqual(result[0]["listings"][0]["price"], "9.99")


if __name__ == "__main__":
    unittest.main()
