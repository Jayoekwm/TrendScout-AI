"""
TrendScout AI - AI Insights (Google AI Studio, free tier)

Writes a short plain-language note for each product using Gemini.
Needs GEMINI_API_KEY in the environment. Without it, insights are skipped
and the site still builds.

Model defaults to gemini-2.5-flash. Override with GEMINI_MODEL.
"""

import os

import requests

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = "gemini-2.5-flash"
MAX_PRODUCTS_PER_RUN = 10
TIMEOUT_SECONDS = 30


def build_prompt(detail):
    """Plain-text facts about one product for the model to comment on."""
    supplier = detail.get("best_supplier") or "none entered"
    profit = detail.get("profit")
    profit_text = (
        f"{profit['profit_per_unit']} per unit ({profit['margin_pct']}% margin)"
        if profit else "not enough data"
    )
    return (
        "You are a concise product research assistant. Write ONE sentence "
        "(under 30 words) of practical advice for a seller, based only on the "
        "facts below. Do not invent prices, suppliers or statistics.\n\n"
        f"Product: {detail['product']}\n"
        f"Opportunity score (0-100): {detail['score']} ({detail['rating']})\n"
        f"Best supplier: {supplier}\n"
        f"Estimated profit (before platform fees, shipping and ads): {profit_text}\n"
        f"Currently trending: {'yes' if detail['trending'] else 'no'}\n"
    )


def call_gemini(prompt, api_key, model=None, session=requests):
    """Return the model's text, or None if the call fails."""
    model = model or os.environ.get("GEMINI_MODEL", DEFAULT_MODEL)
    try:
        response = session.post(
            API_URL.format(model=model),
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=TIMEOUT_SECONDS,
        )
    except requests.RequestException:
        # One failed call should not stop the site from building.
        return None
    if response.status_code != 200:
        return None
    try:
        return response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def generate_insights(details, api_key=None, session=requests):
    """
    Add an 'insight' key to up to MAX_PRODUCTS_PER_RUN details.
    Products beyond the cap, or all products when there is no key, get None.
    """
    api_key = api_key or os.environ.get("GEMINI_API_KEY")
    for index, detail in enumerate(details):
        detail["insight"] = None
        if not api_key or index >= MAX_PRODUCTS_PER_RUN:
            continue
        detail["insight"] = call_gemini(build_prompt(detail), api_key, session=session)
    return details
