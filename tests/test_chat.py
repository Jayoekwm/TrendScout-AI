import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src import chat, cli, database


class FakeResponse:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self._body = body or {}

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.sent = []

    def post(self, url, **kwargs):
        self.sent.append(kwargs["json"]["contents"])
        return self.responses.pop(0)


def answer(text):
    return FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": text}]}}]})


class TestChat(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(database, "DATABASE_PATH", Path(self.tmp.name) / "t.db")
        self.patch.start()
        database.initialize_database()
        cli.main(["add", "Desk Lamp", "50", "60", "45"])
        cli.main(["supplier-add", "1", "Shop A", "manual", "14", "5", "12", "4.0"])
        cli.main(["set-retail", "1", "30"])

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_context_includes_products_suppliers_and_trends(self):
        context = chat.build_context()
        self.assertIn("Desk Lamp", context)
        self.assertIn("Shop A", context)
        self.assertIn("TRENDING TOPICS", context)

    def test_first_question_carries_rules_and_context(self):
        session = FakeSession([answer("Looks fine.")])
        result = chat.ask("Is the lamp worth it?", [], "KEY", session=session)
        self.assertEqual(result, "Looks fine.")
        first_text = session.sent[0][0]["parts"][0]["text"]
        self.assertIn("Desk Lamp", first_text)
        self.assertIn("Question: Is the lamp worth it?", first_text)

    def test_follow_up_keeps_history(self):
        session = FakeSession([answer("First."), answer("Second.")])
        history = []
        history.append(("Q1", chat.ask("Q1", history, "KEY", session=session)))
        chat.ask("Q2", history, "KEY", session=session)
        second_call = session.sent[1]
        self.assertEqual(len(second_call), 3)
        self.assertEqual(second_call[1]["parts"][0]["text"], "First.")

    def test_http_error_is_readable(self):
        session = FakeSession([FakeResponse(429)])
        with self.assertRaises(RuntimeError) as ctx:
            chat.ask("Hi", [], "KEY", session=session)
        self.assertIn("429", str(ctx.exception))

    def test_network_error_becomes_readable_runtime_error(self):
        import requests

        class BrokenSession:
            def post(self, *args, **kwargs):
                raise requests.Timeout("slow")

        with self.assertRaises(RuntimeError) as ctx:
            chat.ask("Hi", [], "KEY", session=BrokenSession())
        self.assertIn("Could not reach Gemini", str(ctx.exception))

    def test_main_without_key_exits_cleanly(self):
        lines = []
        with mock.patch.dict("os.environ", {}, clear=True):
            self.assertEqual(chat.main(output=lines.append), 1)
        self.assertIn("GEMINI_API_KEY", lines[0])

    def test_main_quits_on_command(self):
        lines = []
        with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "KEY"}):
            self.assertEqual(chat.main(input_func=lambda prompt: "/quit", output=lines.append), 0)


if __name__ == "__main__":
    unittest.main()
