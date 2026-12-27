"""
Optional AI summary using Google's Gemini API.

Needs the GEMINI_API_KEY environment variable. Only product interest
numbers are sent. eBay data is never sent.
"""

import requests


URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-3.8-flash:generateContent"
)


def build_prompt(interest):
    rows = "\n".join(
        f"- {item['name']}: {item['weekly_views']} Wikipedia views this week, "
        f"{item['change_percent']:+}% vs last week"
        for item in interest
    )
    return (
        "You help a beginner pick products to research for a small online shop. "
        "The data below is Wikipedia page views, which show curiosity, not "
        "sales. In under 120 words of plain text, name up to 3 products worth "
        "researching, why, and one risk for each. Do not invent sales figures "
        "or prices.\n\n" + rows
    )


def summarize(api_key, interest):
    response = requests.post(
        URL,
        headers={"x-goog-api-key": api_key},
        json={"contents": [{"parts": [{"text": build_prompt(interest)}]}]},
        timeout=60,
    )
    response.raise_for_status()
    parts = response.json()["candidates"][0]["content"]["parts"]

    return "".join(part.get("text", "") for part in parts).strip()
