"""
TrendScout AI - Data Snapshot

Collects the dashboard data into one dict, saves it to data/snapshot.json,
and turns it into plain text for the chat. The cloud chat endpoint reads
the saved file, because serverless functions cannot write to the database.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from src import database
from src.momentum import emerging_topics
from src.site import latest_trends, product_details

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_PATH = ROOT / "data" / "snapshot.json"
MAX_TRENDS = 25
SUPPLIER_FIELDS = ("supplier_name", "source", "unit_price", "min_order", "shipping_days", "rating")


def collect():
    """Current data as a dict. Does not call the AI insight API."""
    database.initialize_database()
    trends = latest_trends(limit=MAX_TRENDS)
    details = product_details([t["product_name"] for t in trends], with_insights=False)
    suppliers = {}
    for row in database.get_products():
        suppliers[row["name"]] = [
            {field: s[field] for field in SUPPLIER_FIELDS}
            for s in database.get_suppliers(row["id"])
        ]
    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "trends": [
            {"rank": int(t["value"]), "topic": t["product_name"],
             "geo": t["geography"], "observed_at": t["observed_at"]}
            for t in trends
        ],
        "products": details,
        "suppliers": suppliers,
        "emerging": emerging_topics(limit=10)["topics"],
    }


def export(path=SNAPSHOT_PATH):
    data = collect()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def load(path=SNAPSHOT_PATH):
    path = Path(path)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def build_context(data):
    """Plain-text summary of the snapshot for the model to read."""
    data = data or {}
    lines = [f"Data generated: {data.get('generated_at', 'unknown')}", "",
             "PRODUCTS (sorted by opportunity score):"]
    products = data.get("products", [])
    if not products:
        lines.append("  none entered yet")
    for d in products:
        profit = d.get("profit")
        profit_text = (
            f"{profit['profit_per_unit']} per unit, {profit['margin_pct']}% margin"
            if profit else "no profit estimate"
        )
        lines.append(
            f"  - {d['product']}: score {d['score']} ({d['rating']}), "
            f"best supplier {d.get('best_supplier') or 'none'}, {profit_text}, "
            f"trending now: {'yes' if d.get('trending') else 'no'}"
        )

    lines += ["", "SUPPLIERS:"]
    any_supplier = False
    for product, items in data.get("suppliers", {}).items():
        for s in items:
            any_supplier = True
            lines.append(
                f"  - {product} / {s['supplier_name']} ({s['source']}): "
                f"unit price {s['unit_price']}, min order {s['min_order']}, "
                f"shipping {s['shipping_days']} days, rating {s['rating']}"
            )
    if not any_supplier:
        lines.append("  none entered yet")

    trends = data.get("trends", [])
    lines += ["", f"TRENDING TOPICS (top {len(trends)}, Google Trends):"]
    if not trends:
        lines.append("  no trend data collected yet")
    for t in trends:
        lines.append(f"  - #{t['rank']} {t['topic']} ({t['geo']})")
    if data.get("emerging"):
        lines += ["", "NEW OR CLIMBING TOPICS (versus earlier collected days, not sales data):"]
        for t in data["emerging"]:
            moved = f"up {t['change']} places" if t["change"] else "new today"
            lines.append(f"  - {t['topic']}: rank {t['rank']}, {moved}")
    return "\n".join(lines)
