"""
TrendScout AI - JSON export for the dashboard

Writes the stored products, suppliers and trend observations to one JSON
file so an external dashboard can read the latest data from the repo.

Usage:
  python -m src.export_json OUTPUT_FILE

The GitHub Pages dashboard reads docs/data/dashboard.json.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from src import database
from src.cli import score_stored_products
from src.suppliers import rank_suppliers


def build_export():
    scored = {r["id"]: r for r in score_stored_products()}
    products, suppliers = [], {}

    for row in database.get_products():
        s = scored[row["id"]]
        products.append({
            "name": row["name"],
            "search_growth": row["search_growth"],
            "competition": row["competition"],
            "profit_margin": row["profit_margin"],
            "retail_price": row["retail_price"],
            "score": s["score"],
            "rating": s["rating"].split()[0],
        })
        ranked = rank_suppliers(database.get_suppliers(row["id"]))
        suppliers[row["name"]] = [
            {
                "name": sup["supplier_name"],
                "unit_price": sup["unit_price"],
                "rating": sup["rating"],
                "shipping_days": sup["shipping_days"],
                "min_order": sup["min_order"],
            }
            for sup in ranked
        ]

    observations = database.get_market_observations(metric="trending_rank", limit=500)
    trends = [
        {"topic": o["product_name"], "rank": int(o["value"]), "date": o["observed_at"][:10]}
        for o in observations
    ]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "products": products,
        "suppliers": suppliers,
        "trends": trends,
    }


def main(argv):
    if len(argv) != 2:
        print("Usage: python -m src.export_json OUTPUT_FILE")
        return 2
    out = Path(argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    data = build_export()
    out.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Exported {len(data['products'])} products and {len(data['trends'])} trend points to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
