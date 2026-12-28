import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src import cli, database, export_json, momentum
from src.collectors.base import MarketObservation


def add(name, rank, day, geo="US"):
    return database.add_market_observation(MarketObservation(
        product_name=name, source="google_trends_rss", metric="trending_rank",
        value=float(rank), unit="rank", geography=geo,
        observed_at=f"{day}T12:00:00+00:00",
    ))


class TestMomentum(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(database, "DATABASE_PATH", Path(self.tmp.name) / "t.db")
        self.patch.start()
        database.initialize_database()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_one_day_is_not_enough_history(self):
        add("A", 1, "2026-01-01")
        report = momentum.emerging_topics()
        self.assertFalse(report["enough_history"])
        self.assertEqual(report["topics"], [])

    def test_reports_climbers_then_new_topics_only(self):
        add("Climber", 9, "2026-01-01")
        add("Faller", 1, "2026-01-01")
        add("Gone", 2, "2026-01-01")
        add("Climber", 3, "2026-01-02")
        add("Faller", 5, "2026-01-02")
        add("Fresh", 1, "2026-01-02")
        topics = momentum.emerging_topics()["topics"]
        self.assertEqual([(t["topic"], t["status"], t["change"]) for t in topics],
                         [("Climber", "rising", 6), ("Fresh", "new", None)])
        self.assertEqual(cli.main(["emerging", "--limit", "1"]), 0)
        self.assertEqual(cli.main(["emerging", "--limit", "0"]), 1)

    def test_report_separates_entered_and_collected_data(self):
        pid = database.add_product("Desk Lamp", 80, 20, 70)
        add("desk lamp sale", 3, "2026-01-01")
        from src import report, snapshot
        text = report.build_report(pid)
        self.assertIn("entered by hand", text)
        self.assertIn("desk lamp sale: rank 3", text)
        self.assertIn("no supplier added", text)
        self.assertIsNone(report.build_report(999))
        self.assertEqual(cli.main(["report", str(pid)]), 0)
        self.assertEqual(cli.main(["report", "999"]), 1)
        add("Fresh", 1, "2026-01-02")
        self.assertIn("NEW OR CLIMBING", snapshot.build_context(snapshot.collect()))

    def test_identical_observation_is_stored_once(self):
        first = add("A", 1, "2026-01-01")
        self.assertEqual(add("A", 1, "2026-01-01"), first)
        self.assertEqual(len(database.get_market_observations()), 1)

    def test_export_trends_are_oldest_first_and_one_country(self):
        add("A", 2, "2026-01-02")
        add("A", 8, "2026-01-01")
        add("B", 1, "2025-12-31", geo="GB")
        trends = export_json.build_export()["trends"]
        self.assertEqual([(t["date"], t["rank"]) for t in trends],
                         [("2026-01-01", 8), ("2026-01-02", 2)])


if __name__ == "__main__":
    unittest.main()
