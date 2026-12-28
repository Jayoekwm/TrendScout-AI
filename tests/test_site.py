import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from src import database, site
from src.collectors.base import MarketObservation


def obs(name, rank, geo, when):
    return MarketObservation(
        product_name=name, source="google_trends_rss", metric="trending_rank",
        value=float(rank), unit="rank", geography=geo, observed_at=when,
    )


class TestLatestTrends(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(database, "DATABASE_PATH", Path(self.tmp.name) / "t.db")
        self.patch.start()
        database.initialize_database()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_only_one_country_is_ranked(self):
        now = datetime.now(timezone.utc).isoformat()
        database.add_market_observation(obs("Us Topic", 1, "US", now))
        database.add_market_observation(obs("Gb Topic", 2, "GB", now))
        names = [t["product_name"] for t in site.latest_trends(geography="US")]
        self.assertEqual(names, ["Us Topic"])

    def test_defaults_to_country_of_newest_observation(self):
        older = "2026-01-01T00:00:00+00:00"
        newer = "2026-02-01T00:00:00+00:00"
        database.add_market_observation(obs("Old US", 1, "US", older))
        database.add_market_observation(obs("New GB", 1, "GB", newer))
        names = [t["product_name"] for t in site.latest_trends()]
        self.assertEqual(names, ["New GB"])

    def test_empty_database_returns_empty_list(self):
        self.assertEqual(site.latest_trends(), [])


if __name__ == "__main__":
    unittest.main()
