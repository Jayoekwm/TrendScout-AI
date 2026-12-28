
"""
TrendScout AI - Product Analytics Engine
"""

from dataclasses import dataclass
from math import isfinite


@dataclass
class Product:
    name: str
    search_growth: float
    competition: float
    profit_margin: float


WEIGHTS = {
    "search_growth": 0.40,
    "competition": 0.30,
    "profit_margin": 0.30,
}


def validate_product(product: Product) -> None:
    if not isinstance(product.name, str) or not product.name.strip():
        raise ValueError("Product name cannot be empty.")

    for metric in WEIGHTS:
        value = getattr(product, metric)

        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{metric} must be numeric.")

        if not isfinite(value) or not 0 <= value <= 100:
            raise ValueError(f"{metric} must be between 0 and 100.")


def analyze_product(product: Product) -> dict:
    """Calculate a preliminary product opportunity score."""

    validate_product(product)

    # Each factor's contribution to the 0-100 score, so the result can be explained.
    contributions = {
        "search_growth": product.search_growth * WEIGHTS["search_growth"],
        "competition": (100 - product.competition) * WEIGHTS["competition"],
        "profit_margin": product.profit_margin * WEIGHTS["profit_margin"],
    }
    score = sum(contributions.values())

    if score >= 75:
        rating = "High Potential"
    elif score >= 50:
        rating = "Moderate Potential"
    else:
        rating = "Low Potential"

    return {
        "product": product.name.strip(),
        "score": round(score, 2),
        "rating": rating,
        "breakdown": {k: round(v, 2) for k, v in contributions.items()},
        "explanation": explain(product),
    }


def explain(product: Product) -> list[str]:
    """Plain-language reasons for the score, using the same thresholds for each factor."""
    reasons = []

    if product.search_growth >= 70:
        reasons.append(f"Strong search growth ({product.search_growth:g}/100).")
    elif product.search_growth < 40:
        reasons.append(f"Weak search growth ({product.search_growth:g}/100).")

    if product.competition >= 70:
        reasons.append(f"Crowded market: competition is high ({product.competition:g}/100).")
    elif product.competition <= 30:
        reasons.append(f"Low competition ({product.competition:g}/100).")

    if product.profit_margin >= 60:
        reasons.append(f"Healthy profit margin ({product.profit_margin:g}/100).")
    elif product.profit_margin < 30:
        reasons.append(f"Thin profit margin ({product.profit_margin:g}/100).")

    return reasons


if __name__ == "__main__":
    sample = Product(
        name="Wireless Headphones",
        search_growth=85,
        competition=40,
        profit_margin=70,
    )

    print(analyze_product(sample))
