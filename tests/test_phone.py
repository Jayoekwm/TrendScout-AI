import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src import cli, database, icons, publish, site, snapshot

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("api_chat", ROOT / "api" / "chat.py")
api_chat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api_chat)

ENV = {"APP_PASSCODE": "secret-1", "GEMINI_API_KEY": "KEY"}
SAMPLE = {
    "generated_at": "2026-12-27 12:00 UTC",
    "trends": [{"rank": 1, "topic": "Desk Lamp deals", "geo": "US", "observed_at": "x"}],
    "products": [{"product": "Desk Lamp", "score": 60.0, "rating": "Moderate Potential",
                  "best_supplier": "Shop A", "profit": {"profit_per_unit": 10.0, "margin_pct": 25.0},
                  "trending": True}],
    "suppliers": {"Desk Lamp": [{"supplier_name": "Shop A", "source": "manual", "unit_price": 14,
                                 "min_order": 5, "shipping_days": 12, "rating": 4.0}]},
}


class TestSnapshot(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(database, "DATABASE_PATH", Path(self.tmp.name) / "t.db")
        self.patch.start()
        database.initialize_database()
        cli.main(["add", "Desk Lamp", "50", "60", "45"])
        cli.main(["supplier-add", "1", "Shop A", "manual", "14", "5", "12", "4.0"])

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_collect_includes_products_and_suppliers(self):
        data = snapshot.collect()
        self.assertEqual(data["products"][0]["product"], "Desk Lamp")
        self.assertEqual(data["suppliers"]["Desk Lamp"][0]["supplier_name"], "Shop A")

    def test_export_writes_json_and_load_reads_it(self):
        path = Path(self.tmp.name) / "snap.json"
        snapshot.export(path)
        self.assertEqual(snapshot.load(path)["products"][0]["product"], "Desk Lamp")
        self.assertIsNone(snapshot.load(Path(self.tmp.name) / "missing.json"))

    def test_context_text_mentions_products_and_trends(self):
        text = snapshot.build_context(SAMPLE)
        self.assertIn("Desk Lamp: score 60.0", text)
        self.assertIn("Shop A", text)
        self.assertIn("#1 Desk Lamp deals", text)


class TestCloudEndpoint(unittest.TestCase):
    def fake_ask(self, question, history, api_key, context=None):
        self.seen = (question, history, api_key, context)
        return "Answer."

    def test_missing_config_refuses(self):
        self.assertEqual(api_chat.handle_chat(b"{}", "x", {})[0], 503)
        self.assertEqual(api_chat.handle_chat(b"{}", "x", {"APP_PASSCODE": "p"})[0], 503)

    def test_wrong_or_missing_passcode_is_401(self):
        self.assertEqual(api_chat.handle_chat(b"{}", "nope", ENV)[0], 401)
        self.assertEqual(api_chat.handle_chat(b"{}", None, ENV)[0], 401)

    def test_correct_passcode_answers_with_snapshot_context(self):
        body = json.dumps({"question": "Which is best?", "history": [["Hi", "Hello"]]}).encode()
        status, payload = api_chat.handle_chat(body, "secret-1", ENV,
                                               ask=self.fake_ask, load=lambda: SAMPLE)
        self.assertEqual(status, 200)
        self.assertEqual(payload, {"answer": "Answer."})
        question, history, key, context = self.seen
        self.assertEqual(question, "Which is best?")
        self.assertEqual(history, [("Hi", "Hello")])
        self.assertEqual(key, "KEY")
        self.assertIn("Desk Lamp", context)

    def test_bad_input_is_rejected(self):
        self.assertEqual(api_chat.handle_chat(b"{nope", "secret-1", ENV)[0], 400)
        self.assertEqual(api_chat.handle_chat(b'{"question": " "}', "secret-1", ENV)[0], 400)
        big = b"x" * (api_chat.MAX_BODY_BYTES + 1)
        self.assertEqual(api_chat.handle_chat(big, "secret-1", ENV)[0], 413)

    def test_upstream_error_is_502(self):
        def boom(*a, **k):
            raise RuntimeError("Gemini returned HTTP 429.")
        status, payload = api_chat.handle_chat(b'{"question": "Hi"}', "secret-1", ENV,
                                               ask=boom, load=lambda: SAMPLE)
        self.assertEqual(status, 502)
        self.assertIn("429", payload["error"])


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
