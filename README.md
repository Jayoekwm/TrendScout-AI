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
python3 -m src.cli delete 1

# Collect Google Trends data for a country (needs internet access)
python3 -m src.cli collect --geo US
```

Data is stored in `trendscout.db` in the project folder.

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
