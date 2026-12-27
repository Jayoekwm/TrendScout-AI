"""
eBay Browse API (official): current listings for a search term.

Needs EBAY_CLIENT_ID and EBAY_CLIENT_SECRET environment variables.
Listings are only displayed. eBay's API license restricts using them
to work out average prices or to suggest prices.
"""

import requests


TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
SCOPE = "https://api.ebay.com/oauth/api_scope"


def get_token(client_id, client_secret):
    response = requests.post(
        TOKEN_URL,
        auth=(client_id, client_secret),
        data={"grant_type": "client_credentials", "scope": SCOPE},
        timeout=20,
    )
    response.raise_for_status()
    return response.json()["access_token"]


def search_listings(token, query, limit=3):
    response = requests.get(
        SEARCH_URL,
        params={"q": query, "limit": limit},
        headers={
            "Authorization": f"Bearer {token}",
            "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
        },
        timeout=20,
    )
    response.raise_for_status()

    return [
        {
            "title": item["title"],
            "price": item.get("price", {}).get("value"),
            "currency": item.get("price", {}).get("currency"),
            "url": item["itemWebUrl"],
        }
        for item in response.json().get("itemSummaries", [])
        if item.get("title") and item.get("itemWebUrl", "").startswith("https://")
    ]
