"""
TrendScout AI

Run from the repo folder:  python -m src.main

1. Collects trending searches from Google Trends and saves them.
2. Shows which trends mention a product on your watchlist.
3. Ranks your watchlist by estimated profit per sale.
"""

import re
import xml.etree.ElementTree as ET

import requests

from src import database
from src.collectors.google_trends import GoogleTrendsRSSProvider
from src.profit import rank_file


def save_new(observations):
    """Save observations that are not already stored."""

    saved = 0

    for item in observations:
        existing = database.get_market_observations(
            product_name=item.product_name,
            metric=item.metric,
            limit=1000,
        )

        if any(
            row["observed_at"] == item.observed_at
            and row["geography"] == item.geography
            for row in existing
        ):
            continue

        database.add_market_observation(item)
        saved += 1

    return saved


def matching_products(title, products):
    """Return products whose full name appears in a trend title."""

    matches = []

    for product in products:
        words = product.replace("EXAMPLE ", "").strip()

        if words and re.search(
            rf"\b{re.escape(words)}s?\b", title, re.IGNORECASE
        ):
            matches.append(words)

    return matches


def build_report(observations, products):
    traffic = {
        item.product_name: item.value
        for item in observations
        if item.metric == "approx_traffic"
    }
    lines = ["Trending now:"]
    matched = []

    for item in observations:
        if item.metric != "trending_rank":
            continue

        title = item.product_name
        count = traffic.get(title)
        suffix = f" ({count:,.0f}+ searches)" if count else ""
        lines.append(f"  {int(item.value)}. {title}{suffix}")

        for product in matching_products(
            title, [p["name"] for p in products]
        ):
            matched.append(f"  {product}: trend \"{title}\"")

    lines.append("\nWatchlist matches:")
    lines.extend(matched or ["  None of your products are trending right now."])

    return "\n".join(lines)


def main():
    products = rank_file()
    database.initialize_database()

    try:
        observations = GoogleTrendsRSSProvider().collect("US")
    except (requests.RequestException, ET.ParseError) as error:
        print(f"Could not load Google Trends: {error}\n")
    else:
        saved = save_new(observations)
        print(build_report(observations, products))
        print(f"\nSaved {saved} new observations.\n")

    print("Watchlist by estimated profit per sale:")

    for rank, product in enumerate(products, start=1):
        print(f"  {rank}. {product['name']}: ${product['profit']:.2f}")


if __name__ == "__main__":
    main()
