import unittest
from unittest import mock

from src import insights


def detail(name="Desk Lamp", trending=True):
    return {
        "product": name, "score": 60.0, "rating": "Moderate Potential",
        "best_supplier": "Shop A", "profit": {"profit_per_unit": 10.0, "margin_pct": 25.0},
        "trending": trending,
    }


class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code = status
        self._body = body or {}

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response


GOOD = {"candidates": [{"content": {"parts": [{"text": " Good margin, check shipping. "}]}}]}


class TestInsights(unittest.TestCase):
    def test_prompt_contains_facts(self):
        prompt = insights.build_prompt(detail())
        self.assertIn("Desk Lamp", prompt)
        self.assertIn("10.0 per unit (25.0% margin)", prompt)
        self.assertIn("Currently trending: yes", prompt)
        self.assertIn("before platform fees, shipping and ads", prompt)

    def test_no_key_skips_calls(self):
        session = FakeSession(FakeResponse(200, GOOD))
        result = insights.generate_insights([detail()], api_key="", session=session)
        self.assertIsNone(result[0]["insight"])
        self.assertEqual(session.calls, [])

    def test_success_returns_trimmed_text_and_sends_key_in_header(self):
        session = FakeSession(FakeResponse(200, GOOD))
        result = insights.generate_insights([detail()], api_key="KEY", session=session)
        self.assertEqual(result[0]["insight"], "Good margin, check shipping.")
        url, kwargs = session.calls[0]
        self.assertEqual(kwargs["headers"]["x-goog-api-key"], "KEY")
        self.assertNotIn("KEY", url)

    def test_http_error_gives_none(self):
        session = FakeSession(FakeResponse(429))
        result = insights.generate_insights([detail()], api_key="KEY", session=session)
        self.assertIsNone(result[0]["insight"])

    def test_malformed_response_gives_none(self):
        session = FakeSession(FakeResponse(200, {"candidates": []}))
        result = insights.generate_insights([detail()], api_key="KEY", session=session)
        self.assertIsNone(result[0]["insight"])

    def test_network_error_gives_none_instead_of_crashing(self):
        import requests

        class BrokenSession:
            def post(self, *args, **kwargs):
                raise requests.ConnectionError("offline")

        self.assertIsNone(insights.call_gemini("prompt", "KEY", session=BrokenSession()))

    def test_cap_limits_calls(self):
        session = FakeSession(FakeResponse(200, GOOD))
        many = [detail(f"P{i}") for i in range(insights.MAX_PRODUCTS_PER_RUN + 5)]
        result = insights.generate_insights(many, api_key="KEY", session=session)
        self.assertEqual(len(session.calls), insights.MAX_PRODUCTS_PER_RUN)
        self.assertIsNone(result[-1]["insight"])


if __name__ == "__main__":
    unittest.main()
