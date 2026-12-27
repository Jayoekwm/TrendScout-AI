"""
TrendScout AI - Command Line Interface

Usage:
  python -m src.cli init
  python -m src.cli add NAME SEARCH_GROWTH COMPETITION PROFIT_MARGIN
  python -m src.cli list
  python -m src.cli delete ID
  python -m src.cli score [--id ID]
  python -m src.cli collect [--geo US]
"""

import argparse
import sys

from src import database
from src.analyzer import Product, analyze_product


def score_stored_products(product_id=None):
    """Score stored products with the analyzer, highest score first."""
    rows = database.get_products()
    if product_id is not None:
        rows = [row for row in rows if row["id"] == product_id]

    results = []
    for row in rows:
        product = Product(
            name=row["name"],
            search_growth=row["search_growth"],
            competition=row["competition"],
            profit_margin=row["profit_margin"],
        )
        result = analyze_product(product)
        result["id"] = row["id"]
        results.append(result)

    return sorted(results, key=lambda r: r["score"], reverse=True)


def build_parser():
    parser = argparse.ArgumentParser(prog="trendscout")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Create the database tables")

    add = sub.add_parser("add", help="Add a product")
    add.add_argument("name")
    add.add_argument("search_growth", type=float)
    add.add_argument("competition", type=float)
    add.add_argument("profit_margin", type=float)

    sub.add_parser("list", help="List stored products")

    delete = sub.add_parser("delete", help="Delete a product by ID")
    delete.add_argument("id", type=int)

    score = sub.add_parser("score", help="Score products")
    score.add_argument("--id", type=int, default=None)

    collect = sub.add_parser("collect", help="Collect Google Trends data")
    collect.add_argument("--geo", default="US")

    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    try:
        if args.command == "init":
            database.initialize_database()
            print("Database ready.")

        elif args.command == "add":
            database.initialize_database()
            pid = database.add_product(
                args.name, args.search_growth, args.competition, args.profit_margin
            )
            print(f"Added product {pid}: {args.name.strip()}")

        elif args.command == "list":
            database.initialize_database()
            rows = database.get_products()
            if not rows:
                print("No products stored.")
            for row in rows:
                print(
                    f"{row['id']}\t{row['name']}\t"
                    f"growth={row['search_growth']}\t"
                    f"competition={row['competition']}\t"
                    f"margin={row['profit_margin']}"
                )

        elif args.command == "delete":
            database.initialize_database()
            if database.delete_product(args.id):
                print(f"Deleted product {args.id}.")
            else:
                print(f"No product with ID {args.id}.")
                return 1

        elif args.command == "score":
            database.initialize_database()
            results = score_stored_products(args.id)
            if not results:
                print("No products to score.")
            for r in results:
                print(f"{r['id']}\t{r['product']}\t{r['score']}\t{r['rating']}")

        elif args.command == "collect":
            from src.collectors.google_trends import GoogleTrendsRSSProvider

            database.initialize_database()
            observations = GoogleTrendsRSSProvider().collect(args.geo)
            for observation in observations:
                database.add_market_observation(observation)
            print(f"Saved {len(observations)} observations for {args.geo.upper()}.")

    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
