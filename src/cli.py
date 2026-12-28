"""
TrendScout AI - Command Line Interface

Usage:
  python -m src.cli init
  python -m src.cli add NAME SEARCH_GROWTH COMPETITION PROFIT_MARGIN
  python -m src.cli list
  python -m src.cli update ID NAME SEARCH_GROWTH COMPETITION PROFIT_MARGIN
  python -m src.cli delete ID
  python -m src.cli score [--id ID]
  python -m src.cli collect [--geo US]
  python -m src.cli report ID
  python -m src.cli ebay [--query TEXT] [--market EBAY_US]
  python -m src.cli emerging [--geo US] [--limit 10]
  python -m src.cli supplier-add PRODUCT_ID NAME SOURCE UNIT_PRICE MIN_ORDER SHIPPING_DAYS RATING [--url URL]
  python -m src.cli suppliers PRODUCT_ID
  python -m src.cli supplier-delete SUPPLIER_ID
  python -m src.cli set-retail PRODUCT_ID PRICE
  python -m src.cli profit PRODUCT_ID [--shipping X] [--fee PCT] [--ad X]
"""

import argparse
import sys
import xml.etree.ElementTree as ET

import requests

from src import database
from src.analyzer import Product, analyze_product
from src.collectors.ebay import EbayBrowseProvider
from src.momentum import emerging_topics
from src.report import build_report
from src.suppliers import estimate_profit, rank_suppliers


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

    update = sub.add_parser("update", help="Replace a product's name and metrics by ID")
    update.add_argument("id", type=int)
    update.add_argument("name")
    update.add_argument("search_growth", type=float)
    update.add_argument("competition", type=float)
    update.add_argument("profit_margin", type=float)

    history = sub.add_parser("history", help="Show past scores for a product")
    history.add_argument("id", type=int)

    delete = sub.add_parser("delete", help="Delete a product by ID")
    delete.add_argument("id", type=int)

    score = sub.add_parser("score", help="Score products")
    score.add_argument("--id", type=int, default=None)
    score.add_argument("--json", action="store_true", help="Print full results as JSON")

    collect = sub.add_parser("collect", help="Collect Google Trends data")
    collect.add_argument("--geo", default="US")

    emerging = sub.add_parser("emerging", help="Show new and climbing trend topics")
    emerging.add_argument("--geo", default=None)
    emerging.add_argument("--limit", type=int, default=10)

    report = sub.add_parser("report", help="Full report for one product")
    report.add_argument("id", type=int)

    ebay = sub.add_parser("ebay", help="Collect live eBay listing counts and asking prices")
    ebay.add_argument("--query", help="Search text; default is every stored product")
    ebay.add_argument("--market", default="EBAY_US")

    sadd = sub.add_parser("supplier-add", help="Add a supplier to a product")
    sadd.add_argument("product_id", type=int)
    sadd.add_argument("name")
    sadd.add_argument("source", help="Where the listing is, e.g. alibaba, aliexpress, manual")
    sadd.add_argument("unit_price", type=float)
    sadd.add_argument("min_order", type=int)
    sadd.add_argument("shipping_days", type=float)
    sadd.add_argument("rating", type=float, help="0 to 5")
    sadd.add_argument("--url", default=None)

    ssup = sub.add_parser("suppliers", help="Rank suppliers for a product")
    ssup.add_argument("product_id", type=int)

    sdel = sub.add_parser("supplier-delete", help="Delete a supplier by ID")
    sdel.add_argument("supplier_id", type=int)

    retail = sub.add_parser("set-retail", help="Set a product's selling price")
    retail.add_argument("product_id", type=int)
    retail.add_argument("price", type=float)

    prof = sub.add_parser("profit", help="Estimate profit using the best supplier")
    prof.add_argument("product_id", type=int)
    prof.add_argument("--shipping", type=float, default=0.0, help="Shipping cost per unit to the customer")
    prof.add_argument("--fee", type=float, default=0.0, help="Platform fee, percent of retail price")
    prof.add_argument("--ad", type=float, default=0.0, help="Advertising cost per sale")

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

        elif args.command == "update":
            database.initialize_database()
            if database.update_product(
                args.id, args.name, args.search_growth, args.competition, args.profit_margin
            ):
                print(f"Updated product {args.id}: {args.name.strip()}")
            else:
                print(f"No product with ID {args.id}.")
                return 1

        elif args.command == "history":
            database.initialize_database()
            if not any(p["id"] == args.id for p in database.get_products()):
                print(f"No product with ID {args.id}.")
                return 1
            rows = database.get_score_history(args.id)
            if not rows:
                print("No scoring history yet. Run score first.")
            for row in rows:
                print(f"{row['recorded_at']}\t{row['score']}\t{row['rating']}")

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
                if args.id is not None:
                    print(f"No product with ID {args.id}.")
                    return 1
                print("No products to score.")
            for r in results:
                database.add_score_history(r["id"], r["score"], r["rating"])
            if args.json:
                import json
                print(json.dumps(results, indent=2))
                return 0
                print(f"{r['id']}\t{r['product']}\t{r['score']}\t{r['rating']}")

        elif args.command == "collect":
            from src.collectors.google_trends import GoogleTrendsRSSProvider

            database.initialize_database()
            try:
                observations = GoogleTrendsRSSProvider().collect(args.geo)
            except requests.RequestException as error:
                print(f"Could not reach Google Trends: {error}", file=sys.stderr)
                return 1
            except ET.ParseError as error:
                print(f"Google Trends returned an unreadable feed: {error}", file=sys.stderr)
                return 1
            for observation in observations:
                database.add_market_observation(observation)
            print(f"Saved {len(observations)} observations for {args.geo.upper()}.")

        elif args.command == "emerging":
            if args.limit < 1:
                raise ValueError("Limit must be at least 1.")
            database.initialize_database()
            report = emerging_topics(args.geo, args.limit)
            if not report["enough_history"]:
                print(f"Need at least 2 days of data to compare; have {report['days_of_data']}.")
            elif not report["topics"]:
                print("No new or climbing topics on the latest day.")
            for t in report["topics"]:
                moved = f"up {t['change']}" if t["change"] else "new"
                print(f"#{t['rank']}\t{t['topic']}\t{moved}\tdays seen: {t['days_seen']}")

        elif args.command == "report":
            database.initialize_database()
            text = build_report(args.id)
            if text is None:
                print(f"No product with ID {args.id}.")
                return 1
            print(text)

        elif args.command == "ebay":
            database.initialize_database()
            queries = [args.query] if args.query else [p["name"] for p in database.get_products()]
            if not queries:
                print("No products stored. Add one or use --query.")
                return 1
            provider = EbayBrowseProvider(args.market)
            try:
                for query in queries:
                    observations = provider.collect(query)
                    for observation in observations:
                        database.add_market_observation(observation)
                    summary = ", ".join(f"{o.metric} {o.value:g} {o.unit}" for o in observations)
                    print(f"{query}: {summary}")
            except requests.RequestException as error:
                print(f"Could not reach eBay: {error}", file=sys.stderr)
                return 1

        elif args.command == "supplier-add":
            database.initialize_database()
            sid = database.add_supplier(
                args.product_id, args.name, args.source, args.unit_price,
                args.min_order, args.shipping_days, args.rating, args.url,
            )
            print(f"Added supplier {sid}: {args.name.strip()}")

        elif args.command == "suppliers":
            database.initialize_database()
            ranked = rank_suppliers(database.get_suppliers(args.product_id))
            if not ranked:
                print("No suppliers for this product.")
            for r in ranked:
                print(
                    f"{r['supplier_id']}\t{r['supplier_name']}\t{r['source']}\t"
                    f"price={r['unit_price']}\tmoq={r['min_order']}\t"
                    f"ship_days={r['shipping_days']}\trating={r['rating']}\tscore={r['score']}"
                )

        elif args.command == "supplier-delete":
            database.initialize_database()
            if database.delete_supplier(args.supplier_id):
                print(f"Deleted supplier {args.supplier_id}.")
            else:
                print(f"No supplier with ID {args.supplier_id}.")
                return 1

        elif args.command == "set-retail":
            database.initialize_database()
            if database.set_retail_price(args.product_id, args.price):
                print(f"Set retail price for product {args.product_id}.")
            else:
                print(f"No product with ID {args.product_id}.")
                return 1

        elif args.command == "profit":
            database.initialize_database()
            ranked = rank_suppliers(database.get_suppliers(args.product_id))
            product = next(
                (p for p in database.get_products() if p["id"] == args.product_id), None
            )
            if product is None:
                print(f"No product with ID {args.product_id}.")
                return 1
            if product["retail_price"] is None:
                print("Set a selling price first with set-retail.")
                return 1
            if not ranked:
                print("Add a supplier first with supplier-add.")
                return 1
            best = ranked[0]
            result = estimate_profit(
                retail_price=product["retail_price"],
                unit_cost=best["unit_price"],
                shipping_cost=args.shipping,
                platform_fee_pct=args.fee,
                ad_cost_per_sale=args.ad,
            )
            print(
                f"Best supplier: {best['supplier_name']} (score {best['score']})\n"
                f"Profit per unit: {result['profit_per_unit']}\n"
                f"Margin: {result['margin_pct']}%"
            )

    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
