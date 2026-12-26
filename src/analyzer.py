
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

    score = (
        product.search_growth * WEIGHTS["search_growth"]
        + (100 - product.competition) * WEIGHTS["competition"]
        + product.profit_margin * WEIGHTS["profit_margin"]
    )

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
    }


if __name__ == "__main__":
    sample = Product(
        name="Wireless Headphones",
        search_growth=85,
        competition=40,
        profit_margin=70,
    )

    print(analyze_product(sample))
