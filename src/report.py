"""
TrendScout AI - Product Report

Everything known about one product, with hand-entered figures kept separate
from collected data so estimates are not mistaken for measurements.
"""

from src import database
from src.analyzer import Product, analyze_product
from src.momentum import daily_series
from src.suppliers import estimate_profit, is_trending, rank_suppliers


def build_report(product_id):
    """Plain-text report, or None if there is no such product."""
    row = next((p for p in database.get_products() if p["id"] == product_id), None)
    if row is None:
        return None
    result = analyze_product(Product(
        row["name"], row["search_growth"], row["competition"], row["profit_margin"]))

    lines = [f"{result['product']}: {result['score']}/100 ({result['rating']})", "",
             "Score inputs (entered by hand, not measured):",
             f"  search growth {row['search_growth']:g}, competition {row['competition']:g}, "
             f"profit margin {row['profit_margin']:g}"]
    lines += [f"  - {reason}" for reason in result["explanation"]]

    suppliers = rank_suppliers(database.get_suppliers(product_id))
    lines += ["", "Supplier and profit (from your entries):"]
    if not suppliers:
        lines.append("  Unavailable: no supplier added.")
    else:
        best = suppliers[0]
        lines.append(f"  Best of {len(suppliers)}: {best['supplier_name']} at {best['unit_price']:g}")
        if row["retail_price"]:
            profit = estimate_profit(row["retail_price"], best["unit_price"])
            lines.append(f"  {profit['profit_per_unit']} per unit ({profit['margin_pct']}%) "
                         "before fees, shipping and ads")
        else:
            lines.append("  Profit unavailable: no selling price set.")

    geography, series = daily_series()
    matches = [t for t in series if is_trending(row["name"], [t])]
    lines += ["", "Google Trends (collected):"]
    if not series:
        lines.append("  Unavailable: nothing collected yet.")
    elif not matches:
        lines.append(f"  No collected {geography} topic contains this product name.")
    for topic in matches:
        date, rank = series[topic][-1]
        lines.append(f"  {topic}: rank {rank} on {date}, seen on {len(series[topic])} day(s)")

    history = database.get_score_history(product_id)
    if len(history) >= 2:
        change = round(history[-1]["score"] - history[0]["score"], 2)
        lines += ["", f"Score change across {len(history)} recorded runs: {change:+g}"]

    lines += ["", "Not measured: sales volume, sold prices, seasonality, market saturation."]
    return "\n".join(lines)
