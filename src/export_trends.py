"""
Write the current Google Trends list to site/trends.json for the website.

Run from the repo folder:  python -m src.export_trends
"""

import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from src.ai import summarize
from src.collectors.ebay import get_token, search_listings
from src.collectors.google_trends import GoogleTrendsRSSProvider
from src.collectors.wikipedia import fetch_interest


ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = ROOT / "site" / "trends.json"
KEYWORDS_PATH = ROOT / "data" / "product_keywords.txt"
SEARCHES_PATH = ROOT / "data" / "ebay_searches.txt"
INTEREST_PATH = ROOT / "data" / "interest_products.txt"


def load_keywords(path=KEYWORDS_PATH):
    lines = path.read_text(encoding="utf-8").splitlines()
    return [
        line.strip() for line in lines
        if line.strip() and not line.startswith("#")
    ]


def is_product(title, keywords):
    return any(
        re.search(rf"\b{re.escape(word)}(?:es|s)?\b", title, re.IGNORECASE)
        for word in keywords
    )


def load_ebay(searches):
    """Return listings per search, or [] if eBay is not set up or fails."""

    client_id = os.environ.get("EBAY_CLIENT_ID")
    client_secret = os.environ.get("EBAY_CLIENT_SECRET")

    if not client_id or not client_secret:
        return []

    try:
        token = get_token(client_id, client_secret)
        return [
            {"search": query, "listings": search_listings(token, query)}
            for query in searches
        ]
    except (requests.RequestException, KeyError, ValueError) as error:
        print(f"eBay request failed: {error}")
        return []


def load_interest(lines):
    """Return products sorted by weekly change. Failed lookups are skipped."""

    results = []

    for line in lines:
        time.sleep(1.5)  # stay within Wikimedia's rate limit
        *category, name, article = line.split("|")

        try:
            stats = fetch_interest(article.strip())
        except (requests.RequestException, KeyError, ValueError) as error:
            print(f"Wikipedia request failed for {name}: {error}")
            continue

        if stats:
            results.append({
                "name": name.strip(),
                "category": category[0].strip() if category else "Other",
                **stats,
            })

    # Small counts swing wildly, so they are flagged and listed last.
    for result in results:
        result["low_data"] = result["weekly_views"] < 500

    return sorted(results, key=lambda r: (r["low_data"], -r["change_percent"]))


def load_ai_summary(interest):
    """Return an AI summary, or None if AI is not set up or fails."""

    api_key = os.environ.get("GEMINI_API_KEY")

    if not api_key or not interest:
        return None

    try:
        return summarize(api_key, [i for i in interest if not i.get("low_data")])
    except (requests.RequestException, KeyError, IndexError, ValueError) as error:
        print(f"AI request failed: {error}")
        return None


def build_payload(observations, keywords):
    traffic = {
        item.product_name: item.value
        for item in observations
        if item.metric == "approx_traffic"
    }

    ranked = [item for item in observations if item.metric == "trending_rank"]

    return {
        "scanned": len(ranked),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "trends": [
            {
                "rank": int(item.value),
                "title": item.product_name,
                "searches": traffic.get(item.product_name),
            }
            for item in ranked
            if is_product(item.product_name, keywords)
        ],
    }


def main():
    payload = build_payload(
        GoogleTrendsRSSProvider().collect("US"), load_keywords()
    )
    payload["ebay"] = load_ebay(load_keywords(SEARCHES_PATH))
    payload["interest"] = load_interest(load_keywords(INTEREST_PATH))
    payload["ai_summary"] = load_ai_summary(payload["interest"])
    OUTPUT_PATH.parent.mkdir(exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"Scanned {payload['scanned']} trends, "
        f"kept {len(payload['trends'])} product trends."
    )

    for item in payload["interest"]:
        print(f"{item['name']}: {item['change_percent']:+}% ({item['weekly_views']} views)")

    print(f"eBay searches: {len(payload['ebay'])}")
    print(f"AI summary: {'yes' if payload['ai_summary'] else 'no'}")


if __name__ == "__main__":
    main()
