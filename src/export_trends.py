"""
Write the current Google Trends list to site/trends.json for the website.

Run from the repo folder:  python -m src.export_trends
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from src.collectors.google_trends import GoogleTrendsRSSProvider


OUTPUT_PATH = Path(__file__).resolve().parent.parent / "site" / "trends.json"


def build_payload(observations):
    traffic = {
        item.product_name: item.value
        for item in observations
        if item.metric == "approx_traffic"
    }

    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "trends": [
            {
                "rank": int(item.value),
                "title": item.product_name,
                "searches": traffic.get(item.product_name),
            }
            for item in observations
            if item.metric == "trending_rank"
        ],
    }


def main():
    payload = build_payload(GoogleTrendsRSSProvider().collect("US"))
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {len(payload['trends'])} trends to {OUTPUT_PATH.name}.")


if __name__ == "__main__":
    main()
