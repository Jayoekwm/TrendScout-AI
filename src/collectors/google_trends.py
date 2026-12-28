
"""
TrendScout AI - Google Trends RSS Collector

Collects publicly available trending search topics.
This does not provide absolute search volume.
"""

import re
import requests
import xml.etree.ElementTree as ET

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from src.collectors.base import DataProvider, MarketObservation


class GoogleTrendsRSSProvider(DataProvider):
    provider_name = "google_trends_rss"

    BASE_URL = "https://trends.google.com/trending/rss"

    def fetch(self, query: str = "US") -> list[MarketObservation]:
        geography = query.strip().upper()

        if not re.fullmatch(r"[A-Z]{2}", geography):
            raise ValueError("Geography must be a two-letter country code.")

        response = requests.get(
            self.BASE_URL,
            params={"geo": geography},
            headers={"User-Agent": "TrendScout-AI/0.1"},
            timeout=20,
        )
        response.raise_for_status()

        root = ET.fromstring(response.content)
        observations = []

        rank = 0
        for item in root.findall(".//item"):
            title = item.findtext("title")

            if not title or not title.strip():
                continue

            published = item.findtext("pubDate")

            if not published:
                continue

            observed_at = parsedate_to_datetime(published)

            if observed_at.tzinfo is None:
                observed_at = observed_at.replace(tzinfo=timezone.utc)

            rank += 1
            observations.append(
                MarketObservation(
                    product_name=title.strip(),
                    source=self.provider_name,
                    metric="trending_rank",
                    value=float(rank),
                    unit="rank",
                    geography=geography,
                    observed_at=observed_at.isoformat(),
                    source_url=item.findtext("link"),
                )
            )

        return observations


if __name__ == "__main__":
    provider = GoogleTrendsRSSProvider()

    try:
        results = provider.collect("US")

        for result in results:
            print(
                f"Rank {int(result.value)}: "
                f"{result.product_name}"
            )

        print(f"\nCollected {len(results)} observations.")

    except requests.RequestException as error:
        print(f"Google Trends request failed: {error}")
    except ET.ParseError as error:
        print(f"Invalid RSS response: {error}")
