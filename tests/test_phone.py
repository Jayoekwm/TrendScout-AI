import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src import database, icons, site

SAMPLE = {
    "generated_at": "2026-12-27 12:00 UTC",
    "trends": [{"rank": 1, "topic": "Desk Lamp deals", "geo": "US", "observed_at": "x"}],
    "products": [{"product": "Desk Lamp", "score": 60.0, "rating": "Moderate Potential",
                  "best_supplier": "Shop A", "profit": {"profit_per_unit": 10.0, "margin_pct": 25.0},
                  "trending": True}],
    "suppliers": {"Desk Lamp": [{"supplier_name": "Shop A", "source": "manual", "unit_price": 14,
                                 "min_order": 5, "shipping_days": 12, "rating": 4.0}]},
}


class TestPhonePage(unittest.TestCase):
    def test_passcode_page_sets_flag_and_links_manifest(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            with mock.patch.object(database, "DATABASE_PATH", Path(tmp.name) / "t.db"):
                page = site.build_page(include_chat=True, require_passcode=True)
            self.assertIn("var NEEDS_PASSCODE = true;", page)
            self.assertIn('rel="manifest"', page)
            self.assertIn('name="apple-mobile-web-app-capable"', page)
            self.assertNotIn("__NEEDS_PASSCODE__", page)
        finally:
            tmp.cleanup()

    def test_local_page_has_no_passcode_prompt(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            with mock.patch.object(database, "DATABASE_PATH", Path(tmp.name) / "t.db"):
                page = site.build_page(include_chat=True, require_passcode=False)
            self.assertIn("var NEEDS_PASSCODE = false;", page)
        finally:
            tmp.cleanup()

    def test_icons_are_valid_png(self):
        png = icons.make_png(64)
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        self.assertIn(b"IEND", png)


if __name__ == "__main__":
    unittest.main()
