"""
Score the products listed in data/products.csv and print them, best first.

Run from the repo folder:  python -m src.score_products

The numbers in the CSV are placeholder guesses, not market data.
Edit them with your own estimates (0 to 100).
"""

import csv
from pathlib import Path

from src.analyzer import Product, analyze_product


PRODUCTS_PATH = Path(__file__).resolve().parent.parent / "data" / "products.csv"


def score_file(path=PRODUCTS_PATH):
    with open(path, newline="", encoding="utf-8") as handle:
        results = [
            analyze_product(Product(
                name=row["name"],
                search_growth=float(row["search_growth"]),
                competition=float(row["competition"]),
                profit_margin=float(row["profit_margin"]),
            ))
            for row in csv.DictReader(handle)
        ]

    return sorted(results, key=lambda result: result["score"], reverse=True)


def main():
    print("Scores are based on the estimates in data/products.csv.\n")

    for rank, result in enumerate(score_file(), start=1):
        print(
            f"{rank}. {result['product']}: "
            f"{result['score']} ({result['rating']})"
        )


if __name__ == "__main__":
    main()
