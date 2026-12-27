"""
Rank products by estimated profit per sale.

Run from the repo folder:  python -m src.profit

Edit data/profit_inputs.csv with real numbers from supplier listings.
The EXAMPLE rows are made-up values. Refunds and taxes are not included.
"""

import csv
from math import isfinite
from pathlib import Path


INPUTS_PATH = Path(__file__).resolve().parent.parent / "data" / "profit_inputs.csv"


def calculate_profit(selling_price, product_cost, shipping,
                     platform_fee_percent, ad_cost):
    values = (selling_price, product_cost, shipping,
              platform_fee_percent, ad_cost)

    if not all(isfinite(value) and value >= 0 for value in values):
        raise ValueError("Values must be zero or positive numbers.")

    if selling_price == 0:
        raise ValueError("Selling price must be above zero.")

    fee = selling_price * platform_fee_percent / 100
    profit = selling_price - product_cost - shipping - fee - ad_cost

    return {
        "profit": round(profit, 2),
        "margin_percent": round(profit / selling_price * 100, 1),
    }


def rank_file(path=INPUTS_PATH):
    with open(path, newline="", encoding="utf-8") as handle:
        results = []

        for row in csv.DictReader(handle):
            name = row.pop("name").strip()
            numbers = {key: float(value) for key, value in row.items()}
            results.append({"name": name, **calculate_profit(**numbers)})

    return sorted(results, key=lambda result: result["profit"], reverse=True)


def main():
    for rank, result in enumerate(rank_file(), start=1):
        print(
            f"{rank}. {result['name']}: ${result['profit']:.2f} profit per sale "
            f"({result['margin_percent']}% margin)"
        )


if __name__ == "__main__":
    main()
