"""
Wikipedia pageviews (official Wikimedia API, no key needed).

Shows public interest in a product topic. It is not sales data.
"""

import time
from datetime import date, timedelta
from urllib.parse import quote

import requests


BASE_URL = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
    "en.wikipedia/all-access/user"
)


def weekly_change(views):
    """Compare the last 7 days of views with the 7 days before."""

    if len(views) < 14:
        return None

    previous = sum(views[-14:-7])
    current = sum(views[-7:])

    if previous == 0:
        return None

    return {
        "weekly_views": current,
        "change_percent": round((current - previous) / previous * 100, 1),
    }


def fetch_interest(article, today=None):
    end = (today or date.today()) - timedelta(days=1)
    start = end - timedelta(days=20)
    url = (
        f"{BASE_URL}/{quote(article, safe='')}/daily/"
        f"{start:%Y%m%d}00/{end:%Y%m%d}00"
    )
    for attempt in range(3):
        response = requests.get(
            url,
            headers={"User-Agent": "TrendScout-AI/0.2 (https://github.com/Jayoekwm/TrendScout-AI)"},
            timeout=20,
        )

        if response.status_code != 429 or attempt == 2:
            break

        wait = response.headers.get("Retry-After", "")
        time.sleep(min(int(wait), 90) if wait.isdigit() else 30)

    response.raise_for_status()

    return weekly_change([item["views"] for item in response.json()["items"]])
