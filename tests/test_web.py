import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from src import cli, database, site, web


class WebTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(database, "DATABASE_PATH", Path(self.tmp.name) / "t.db")
        self.patch.start()
        database.initialize_database()
        cli.main(["add", "Desk Lamp", "50", "60", "45"])
        self.server = web.make_server(port=0, api_key="KEY")
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.patch.stop()
        self.tmp.cleanup()

    def request(self, method, path, body=None, content_type="application/json"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=data, method=method,
        )
        if content_type:
            req.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8")


class TestLocalWeb(WebTestBase):
    def test_home_page_includes_chat_room(self):
        status, page = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn('id="chat-log"', page)
        self.assertIn('role="log"', page)
        self.assertIn("Desk Lamp", page)

    def test_chat_api_returns_answer(self):
        with mock.patch("src.web.chat.ask", return_value="Looks good.") as ask:
            status, body = self.request("POST", "/api/chat", json.dumps({"question": "Hi", "history": []}))
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"answer": "Looks good."})
        self.assertEqual(ask.call_args[0][2], "KEY")

    def test_rejects_non_json_post(self):
        status, _ = self.request("POST", "/api/chat", "question=Hi", content_type="text/plain")
        self.assertEqual(status, 415)

    def test_rejects_empty_question(self):
        status, _ = self.request("POST", "/api/chat", json.dumps({"question": "  "}))
        self.assertEqual(status, 400)

    def test_rejects_bad_json(self):
        status, _ = self.request("POST", "/api/chat", "{nope")
        self.assertEqual(status, 400)

    def test_rejects_oversized_body(self):
        status, _ = self.request("POST", "/api/chat", "x" * (web.MAX_BODY_BYTES + 1))
        self.assertEqual(status, 413)

    def test_gemini_error_becomes_502(self):
        with mock.patch("src.web.chat.ask", side_effect=RuntimeError("Gemini returned HTTP 429.")):
            status, body = self.request("POST", "/api/chat", json.dumps({"question": "Hi"}))
        self.assertEqual(status, 502)
        self.assertIn("429", json.loads(body)["error"])

    def test_unexpected_error_becomes_json_500_without_details(self):
        with mock.patch("src.web.chat.ask", side_effect=KeyError("secret internal detail")):
            status, body = self.request("POST", "/api/chat", json.dumps({"question": "Hi"}))
        self.assertEqual(status, 500)
        self.assertNotIn("secret internal detail", body)

    def test_home_page_ignores_query_string(self):
        status, _ = self.request("GET", "/?v=2", content_type=None)
        self.assertEqual(status, 200)

    def test_unknown_path_is_404(self):
        status, _ = self.request("GET", "/nope")
        self.assertEqual(status, 404)


class TestPublicBuildHasNoChat(unittest.TestCase):
    def test_static_build_excludes_chat(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            with mock.patch.object(database, "DATABASE_PATH", Path(tmp.name) / "t.db"):
                page = site.build_page(include_chat=False)
            self.assertNotIn("chat-log", page)
            self.assertNotIn("/api/chat", page)
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
