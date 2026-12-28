# TrendScout AI

An open-source product research tool. It collects public trend data, stores it locally, and scores products so you can compare opportunities.

## What it does now

- **Google Trends collector:** pulls the public Google Trends daily RSS feed for a country and stores the ranked topics in a local SQLite database.
- **Product database:** add, list, update, and delete products with search growth, competition, and profit margin scores (0–100).
- **Opportunity scoring:** combines those metrics into a single score and rating (High / Moderate / Low Potential). Weights: search growth 40%, low competition 30%, profit margin 30%.
- **Command line interface:** one entry point for all of the above.

## Setup

```bash
pip install -r requirements.txt
python3 -m src.cli init
```

## Usage

```bash
# Add and score products
python3 -m src.cli add "Wireless Headphones" 85 40 70
python3 -m src.cli list
python3 -m src.cli score
python3 -m src.cli score --id 1          # each run is saved to history
python3 -m src.cli score --json          # full results as JSON
python3 -m src.cli history 1             # past scores for product 1
python3 -m src.cli report 1              # everything known about product 1
python3 -m src.cli update 1 "Wireless Headphones" 90 35 72
python3 -m src.cli delete 1

# Collect Google Trends data for a country (needs internet access)
python3 -m src.cli collect --geo US

# Live eBay listing counts and asking prices. Needs production keys in
# EBAY_CLIENT_ID and EBAY_CLIENT_SECRET; eBay must approve production access.
python3 -m src.cli ebay --query "desk lamp"

# New and climbing topics (needs collections on at least two different days)
python3 -m src.cli emerging --geo US

# Track suppliers and estimate profit
python3 -m src.cli supplier-add 1 "Factory A" alibaba 12.5 100 15 4.5 --url https://example.com
python3 -m src.cli suppliers 1
python3 -m src.cli supplier-delete 1
python3 -m src.cli set-retail 1 49.99
python3 -m src.cli profit 1 --shipping 3 --fee 10 --ad 2
```

Data is stored in `trendscout.db` in the project folder.

Run `python3 -m src.cli --help` for the full list of commands.

## Chat with your data (local)

Ask questions about your products, suppliers, profit estimates and trends from your own computer. Nothing is served publicly.

```bash
export GEMINI_API_KEY=your-key     # Windows: set GEMINI_API_KEY=your-key
python3 -m src.chat
```

Type `/reset` to clear the conversation and `/quit` to exit.

## Limitations

- Google Trends RSS gives trending topic rankings, not absolute search volume.
- Search growth, competition, and profit margin are entered by hand for now. Nothing fills them in automatically yet.
- Scores are a preliminary guide, not financial advice.

## Planned

- Automatic product metrics from more data sources
- Product comparison reports
- AI-assisted recommendations
- Discord integration

## Development

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT
