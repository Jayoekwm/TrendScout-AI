import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src import cli, database
from src.collectors import run_google_trends
from src.collectors.google_trends import GoogleTrendsRSSProvider

SAMPLE_RSS = b"""<?xml version="1.0"?>
<rss version="2.0"><channel>
<item><title>Trend One</title><link>https://example.com/1</link>
<pubDate>Sun, 27 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Trend Two</title><link>https://example.com/2</link>
<pubDate>Sun, 27 Dec 2026 10:00:00 GMT</pubDate></item>
</channel></rss>"""


class TempDBMixin:
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(
            database, "DATABASE_PATH", Path(self.tmp.name) / "t.db"
        )
        self.patch.start()
        database.initialize_database()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()


class TestPipeline(TempDBMixin, unittest.TestCase):
    def test_trends_pipeline_saves_observations(self):
        response = mock.Mock(content=SAMPLE_RSS)
        response.raise_for_status = mock.Mock()
        with mock.patch(
            "src.collectors.google_trends.requests.get", return_value=response
        ):
            run_google_trends.main()

        rows = database.get_market_observations(metric="trending_rank")
        self.assertEqual(len(rows), 2)
        self.assertEqual({r["product_name"] for r in rows}, {"Trend One", "Trend Two"})


class TestCLI(TempDBMixin, unittest.TestCase):
    def test_add_list_score_delete(self):
        self.assertEqual(cli.main(["add", "Headphones", "85", "40", "70"]), 0)
        results = cli.score_stored_products()
        self.assertEqual(results[0]["product"], "Headphones")
        self.assertEqual(results[0]["score"], 73.0)
        self.assertEqual(cli.main(["delete", str(results[0]["id"])]), 0)
        self.assertEqual(cli.score_stored_products(), [])

    def test_score_orders_highest_first(self):
        cli.main(["add", "Weak", "10", "90", "10"])
        cli.main(["add", "Strong", "90", "10", "90"])
        names = [r["product"] for r in cli.score_stored_products()]
        self.assertEqual(names, ["Strong", "Weak"])

    def test_invalid_metric_returns_error_code(self):
        self.assertEqual(cli.main(["add", "Bad", "150", "10", "10"]), 1)

    def test_delete_missing_returns_error_code(self):
        self.assertEqual(cli.main(["delete", "999"]), 1)

    def test_score_missing_id_returns_error_code(self):
        self.assertEqual(cli.main(["score", "--id", "999"]), 1)

    def test_score_without_products_still_succeeds(self):
        self.assertEqual(cli.main(["score"]), 0)


if __name__ == "__main__":
    unittest.main()


class TestSite(TempDBMixin, unittest.TestCase):
    def test_build_site_writes_trends_and_products(self):
        from src import site

        response = mock.Mock(content=SAMPLE_RSS)
        response.raise_for_status = mock.Mock()
        with mock.patch(
            "src.collectors.google_trends.requests.get", return_value=response
        ):
            run_google_trends.main()
        cli.main(["add", "<Headphones>", "85", "40", "70"])

        out = Path(self.tmp.name) / "site"
        page = site.build_site(out).read_text(encoding="utf-8")
        self.assertIn("Trend One", page)
        self.assertIn("Trend Two", page)
        self.assertIn("73.0", page)
        self.assertIn("&lt;Headphones&gt;", page)
        self.assertNotIn("<Headphones>", page)
        self.assertIn("<main", page)
        self.assertIn('href="#content"', page)
        self.assertEqual(page.count('scope="col"'), 11)
        self.assertEqual(page.count("<caption>"), 2)
        self.assertIn("prefers-color-scheme: dark", page)
        self.assertIn("prefers-reduced-motion: reduce", page)
        self.assertIn("focus-visible", page)


class TestSearch(TempDBMixin, unittest.TestCase):
    def test_search_form_and_script_present(self):
        from src import site

        cli.main(["add", "Desk Lamp", "50", "60", "45"])
        page = site.build_site(Path(self.tmp.name) / "s").read_text(encoding="utf-8")
        self.assertIn('<label for="search-input">', page)
        self.assertIn('type="search"', page)
        self.assertIn('aria-live="polite"', page)
        self.assertIn('data-search="desk lamp"', page)
        self.assertIn("form.hidden = false", page)
