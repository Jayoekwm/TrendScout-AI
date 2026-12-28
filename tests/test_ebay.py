import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import requests

from src import cli, database, report
from src.collectors.ebay import EbayBrowseProvider

KEYS = {"EBAY_CLIENT_ID": "id", "EBAY_CLIENT_SECRET": "secret"}


def reply(body, status=200):
    return mock.Mock(status_code=status, json=mock.Mock(return_value=body))


def session(items, total=1234, status=200):
    fake = mock.Mock()
    fake.post.return_value = reply({"access_token": "t"})
    fake.get.return_value = reply({"total": total, "itemSummaries": items}, status)
    return fake


def price(value, currency="USD"):
    return {"price": {"value": value, "currency": currency}}


@mock.patch.dict(os.environ, KEYS)
class TestEbay(unittest.TestCase):
    def test_counts_listings_and_takes_median_price(self):
        fake = session([price("10"), price("30"), price("20"), price("999", "GBP"), {}])
        results = EbayBrowseProvider(session=fake).collect("desk lamp")
        self.assertEqual([(r.metric, r.value) for r in results],
                         [("active_listings", 1234.0), ("median_asking_price", 20.0)])

    def test_token_is_requested_once(self):
        fake = session([])
        provider = EbayBrowseProvider(session=fake)
        provider.collect("a")
        provider.collect("b")
        self.assertEqual(fake.post.call_count, 1)

    def test_no_prices_means_no_price_observation(self):
        results = EbayBrowseProvider(session=session([], total=0)).collect("x")
        self.assertEqual([r.metric for r in results], ["active_listings"])

    def test_errors_are_readable(self):
        with self.assertRaises(ValueError):
            EbayBrowseProvider(session=session([], status=403)).collect("x")
        with mock.patch.dict(os.environ, {"EBAY_CLIENT_ID": ""}):
            with self.assertRaises(ValueError):
                EbayBrowseProvider(session=session([])).collect("x")
        with self.assertRaises(ValueError):
            EbayBrowseProvider("EBAY_XX")

    def test_cli_saves_data_for_stored_products_and_report_shows_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(database, "DATABASE_PATH", Path(tmp) / "t.db"):
                database.initialize_database()
                pid = database.add_product("Desk Lamp", 50, 50, 50)
                fake = session([price("25")])
                with mock.patch.object(requests, "post", fake.post), \
                        mock.patch.object(requests, "get", fake.get):
                    provider = EbayBrowseProvider(session=fake)
                    with mock.patch("src.cli.EbayBrowseProvider", return_value=provider):
                        self.assertEqual(cli.main(["ebay"]), 0)
                text = report.build_report(pid)
                self.assertIn("1234 live listings", text)
                self.assertIn("25 USD median asking price", text)


if __name__ == "__main__":
    unittest.main()
