"""
TrendScout AI - eBay Browse API collector

Counts live fixed-price listings for a search and takes the median asking
price. These are asking prices, not sold prices.

Needs EBAY_CLIENT_ID and EBAY_CLIENT_SECRET (production keys). eBay must
approve production access to its Buy APIs and may refuse.
"""

import os
from datetime import datetime, timezone
from statistics import median

import requests

from src.collectors.base import DataProvider, MarketObservation

TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
SCOPE = "https://api.ebay.com/oauth/api_scope"
SITES = {"EBAY_US": ("US", "USD"), "EBAY_GB": ("GB", "GBP")}
TIMEOUT_SECONDS = 20


class EbayBrowseProvider(DataProvider):
    provider_name = "ebay_browse"

    def __init__(self, marketplace="EBAY_US", session=requests):
        if marketplace not in SITES:
            raise ValueError(f"Marketplace must be one of: {', '.join(SITES)}.")
        self.marketplace = marketplace
        self.session = session
        self._token = None

    def _get_token(self):
        if self._token:
            return self._token
        client_id = os.environ.get("EBAY_CLIENT_ID")
        secret = os.environ.get("EBAY_CLIENT_SECRET")
        if not client_id or not secret:
            raise ValueError("Set EBAY_CLIENT_ID and EBAY_CLIENT_SECRET first.")
        response = self.session.post(
            TOKEN_URL, auth=(client_id, secret),
            data={"grant_type": "client_credentials", "scope": SCOPE},
            timeout=TIMEOUT_SECONDS,
        )
        if response.status_code != 200:
            raise ValueError(f"eBay rejected the keys (HTTP {response.status_code}).")
        self._token = response.json()["access_token"]
        return self._token

    def fetch(self, query):
        query = query.strip()
        if not query:
            raise ValueError("Search text cannot be empty.")
        country, currency = SITES[self.marketplace]
        response = self.session.get(
            SEARCH_URL,
            headers={"Authorization": f"Bearer {self._get_token()}",
                     "X-EBAY-C-MARKETPLACE-ID": self.marketplace},
            params={"q": query, "limit": 100, "filter": "buyingOptions:{FIXED_PRICE}"},
            timeout=TIMEOUT_SECONDS,
        )
        if response.status_code != 200:
            raise ValueError(f"eBay search failed (HTTP {response.status_code}).")
        body = response.json()

        prices = []
        for item in body.get("itemSummaries", []):
            price = item.get("price") or {}
            try:
                if price.get("currency") == currency and float(price["value"]) > 0:
                    prices.append(float(price["value"]))
            except (KeyError, TypeError, ValueError):
                continue

        now = datetime.now(timezone.utc).isoformat(timespec="seconds")

        def observation(metric, value, unit):
            return MarketObservation(
                product_name=query, source=self.provider_name, metric=metric,
                value=value, unit=unit, geography=country, observed_at=now)

        results = [observation("active_listings", float(body.get("total", 0)), "listings")]
        if prices:
            results.append(observation("median_asking_price", round(median(prices), 2), currency))
        return results
