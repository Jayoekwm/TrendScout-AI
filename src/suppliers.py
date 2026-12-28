"""
TrendScout AI - Supplier Ranking and Profit Estimate

Ranks suppliers for one product on price, rating, shipping time and
minimum order, and estimates profit per unit from your own inputs.
"""

import re
from math import isfinite

# Equal weights by default. They must add up to 1.0.
DEFAULT_WEIGHTS = {
    "price": 0.25,
    "rating": 0.25,
    "shipping": 0.25,
    "min_order": 0.25,
}


def rank_suppliers(suppliers, weights=None):
    """
    Score each supplier from 0 to 100 against the others for the same product.
    Price, shipping time and minimum order: lower is better, scored relative to
    the best value. Rating: out of 5. Returns the list sorted best first.
    """
    if not suppliers:
        return []

    weights = weights or DEFAULT_WEIGHTS
    if abs(sum(weights.values()) - 1.0) > 1e-9:
        raise ValueError("Weights must add up to 1.0.")

    best_price = min(s["unit_price"] for s in suppliers)
    best_ship = min(s["shipping_days"] for s in suppliers)
    best_moq = min(s["min_order"] for s in suppliers)

    ranked = []
    for s in suppliers:
        parts = {
            "price": 100 * best_price / s["unit_price"],
            "rating": 100 * s["rating"] / 5,
            "shipping": 100 * best_ship / s["shipping_days"] if s["shipping_days"] > 0 else 100.0,
            "min_order": 100 * best_moq / s["min_order"],
        }
        total = sum(parts[k] * weights[k] for k in weights)
        ranked.append({
            "supplier_id": s["id"],
            "supplier_name": s["supplier_name"],
            "source": s["source"],
            "unit_price": s["unit_price"],
            "min_order": s["min_order"],
            "shipping_days": s["shipping_days"],
            "rating": s["rating"],
            "url": s.get("url"),
            "score": round(total, 1),
        })

    return sorted(ranked, key=lambda r: r["score"], reverse=True)


def estimate_profit(retail_price, unit_cost, shipping_cost=0.0, platform_fee_pct=0.0, ad_cost_per_sale=0.0):
    """
    Profit per unit sold, from your own inputs.
    platform_fee_pct is a percentage of the retail price (e.g. 10 for 10%).
    """
    for name, value in {
        "retail_price": retail_price,
        "unit_cost": unit_cost,
        "shipping_cost": shipping_cost,
        "platform_fee_pct": platform_fee_pct,
        "ad_cost_per_sale": ad_cost_per_sale,
    }.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
            raise ValueError(f"{name} must be a finite number.")
    if retail_price <= 0:
        raise ValueError("Retail price must be greater than zero.")
    if min(unit_cost, shipping_cost, platform_fee_pct, ad_cost_per_sale) < 0:
        raise ValueError("Costs cannot be negative.")
    if platform_fee_pct > 100:
        raise ValueError("Platform fee cannot exceed 100%.")

    fees = retail_price * platform_fee_pct / 100
    profit = retail_price - unit_cost - shipping_cost - fees - ad_cost_per_sale
    margin = 100 * profit / retail_price
    return {
        "profit_per_unit": round(profit, 2),
        "margin_pct": round(margin, 1),
    }


def is_trending(product_name, trend_names):
    """True if the product name appears as whole words in any current trending topic.

    Whole words only, so "Lamp" does not match "Lampshade" or "Lamps".
    """
    needle = product_name.strip().lower()
    if not needle:
        return False
    pattern = re.compile(r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])")
    return any(pattern.search(name.lower()) for name in trend_names)
