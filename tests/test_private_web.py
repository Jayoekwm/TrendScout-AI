import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from src import cli, database, web


class Base(unittest.TestCase):
    passcode = ""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(database, "DATABASE_PATH", Path(self.tmp.name) / "t.db")
        self.patch.start()
        database.initialize_database()
        cli.main(["add", "Desk Lamp", "50", "60", "45"])
        self.server = web.make_server(port=0, api_key="KEY", host="127.0.0.1", passcode=self.passcode)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.patch.stop()
        self.tmp.cleanup()

    def request(self, method, path, body=None, headers=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                     data=body, method=method)
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()


class TestNoPasscodeLocal(Base):
    def test_page_and_chat_work_without_passcode(self):
        status, page = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b'id="chat-log"', page)
        self.assertIn(b"var NEEDS_PASSCODE = false;", page)

    def test_chat_answers(self):
        with mock.patch("src.web.chat.ask", return_value="Hi."):
            status, body = self.request("POST", "/api/chat", json.dumps({"question": "Hi"}).encode(),
                                        {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"answer": "Hi."})


class TestWithPasscode(Base):
    passcode = "long-secret-phrase"

    def test_page_asks_for_passcode(self):
        status, page = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"var NEEDS_PASSCODE = true;", page)

    def test_chat_rejects_missing_or_wrong_passcode(self):
        for headers in ({"Content-Type": "application/json"},
                        {"Content-Type": "application/json", "X-Passcode": "nope"}):
            status, _ = self.request("POST", "/api/chat", b'{"question":"Hi"}', headers)
            self.assertEqual(status, 401)

    def test_chat_accepts_correct_passcode(self):
        with mock.patch("src.web.chat.ask", return_value="Yes."):
            status, body = self.request("POST", "/api/chat", b'{"question":"Hi"}',
                                        {"Content-Type": "application/json",
                                         "X-Passcode": "long-secret-phrase"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["answer"], "Yes.")

    def test_passcode_is_not_in_the_page(self):
        _, page = self.request("GET", "/")
        self.assertNotIn(b"long-secret-phrase", page)


class TestStartupSafety(unittest.TestCase):
    def test_refuses_non_local_address_without_passcode(self):
        with self.assertRaises(ValueError):
            web.make_server(port=0, api_key="KEY", host="0.0.0.0", passcode="")

    def test_allows_non_local_address_with_passcode(self):
        server = web.make_server(port=0, api_key="KEY", host="127.0.0.1", passcode="x")
        server.server_close()

    def test_local_only_needs_no_passcode(self):
        server = web.make_server(port=0, api_key="KEY", host="127.0.0.1", passcode="")
        server.server_close()


class TestPhoneAssets(Base):
    def test_manifest_and_icons_are_served(self):
        status, body = self.request("GET", "/manifest.webmanifest")
        self.assertEqual(status, 200)
        self.assertIn(b"TrendScout", body)
        for size in (180, 192, 512):
            status, png = self.request("GET", f"/icon-{size}.png")
            self.assertEqual(status, 200)
            self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")

    def test_unknown_path_is_404(self):
        status, _ = self.request("GET", "/nope")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
