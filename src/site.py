"""
TrendScout AI - Static Dashboard Builder

Builds a single HTML page from the database: the latest trending
topics and the scored product list.

Usage:
  python -m src.site OUTPUT_DIR
"""

import html
import sys
from datetime import datetime, timezone
from pathlib import Path

from src import database
from src.cli import score_stored_products
from src.insights import generate_insights
from src.suppliers import estimate_profit, is_trending, rank_suppliers


def latest_trends(limit=25):
    """Latest observed rank for each trending topic, best rank first."""
    rows = database.get_market_observations(metric="trending_rank", limit=500)
    seen = {}
    for row in rows:  # newest first
        name = row["product_name"]
        if name not in seen:
            seen[name] = row
    ordered = sorted(seen.values(), key=lambda r: (r["value"], r["product_name"]))
    return ordered[:limit]


RATING_CLASS = {
    "High Potential": "rating-high",
    "Moderate Potential": "rating-moderate",
    "Low Potential": "rating-low",
}


def product_details(trend_names):
    """Products with best supplier, estimated profit and trending flag."""
    scored = {r["id"]: r for r in score_stored_products()}
    details = []
    for row in database.get_products():
        ranked = rank_suppliers(database.get_suppliers(row["id"]))
        best = ranked[0] if ranked else None
        profit = None
        if best and row["retail_price"]:
            profit = estimate_profit(row["retail_price"], best["unit_price"])
        details.append({
            "product": row["name"],
            "score": scored[row["id"]]["score"],
            "rating": scored[row["id"]]["rating"],
            "best_supplier": best["supplier_name"] if best else None,
            "best_supplier_url": best["url"] if best else None,
            "profit": profit,
            "trending": is_trending(row["name"], trend_names),
        })
    details = sorted(details, key=lambda d: d["score"], reverse=True)
    return generate_insights(details)


def render_html(trends, products, generated_at):
    trend_rows = "\n".join(
        f"<tr data-search=\"{html.escape(t['product_name'].lower(), quote=True)}\">"
        f"<td class=\"rank\">{int(t['value'])}</td>"
        f"<td>{html.escape(t['product_name'])}</td>"
        f"<td>{html.escape(t['geography'])}</td>"
        f"<td>{html.escape(t['observed_at'])}</td></tr>"
        for t in trends
    ) or '<tr><td colspan="4" class="empty">No trend data yet.</td></tr>'

    product_rows = "\n".join(
        f"<tr data-search=\"{html.escape(p['product'].lower(), quote=True)}\">"
        f"<td>{html.escape(p['product'])}</td>"
        f"<td class=\"score\">{p['score']}</td>"
        f"<td><span class=\"badge {RATING_CLASS.get(p['rating'], 'rating-low')}\">"
        f"{html.escape(p['rating'])}</span></td>"
        f"<td>{html.escape(p['best_supplier']) if p['best_supplier'] else 'None yet'}</td>"
        f"<td>{('%s (%s%%)' % (p['profit']['profit_per_unit'], p['profit']['margin_pct'])) if p['profit'] else 'Needs price and supplier'}</td>"
        f"<td>{'Yes' if p['trending'] else 'No'}</td>"
        f"<td>{html.escape(p['insight']) if p.get('insight') else '&mdash;'}</td></tr>"
        for p in products
    ) or '<tr><td colspan="7" class="empty">No products scored yet.</td></tr>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TrendScout AI</title>
<style>
:root {{
  color-scheme: light dark;
  --bg: #f7f8fb;
  --surface: #ffffff;
  --text: #1b1f2a;
  --muted: #545b6b;
  --accent: #3b4fd6;
  --border: #e2e5ec;
  --header-bg: #eef1f8;
  --focus: #1d4ed8;
  --hero-from: #3b4fd6;
  --hero-to: #7048e8;
  --shadow: 0 1px 2px rgba(20, 25, 40, 0.06), 0 4px 16px rgba(20, 25, 40, 0.06);
  --high-bg: #d3f9d8; --high-text: #0b4f1c;
  --moderate-bg: #fff3bf; --moderate-text: #5c4300;
  --low-bg: #ffe3e3; --low-text: #7a1f1f;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg: #0f1117;
    --surface: #171a23;
    --text: #eef0f6;
    --muted: #b4bac9;
    --accent: #9bb0ff;
    --border: #2a2f3d;
    --header-bg: #1f2331;
    --focus: #8ab4f8;
    --hero-from: #2b3a8f;
    --hero-to: #4c2e8f;
    --shadow: none;
    --high-bg: #1f3d2a; --high-text: #b7f5c6;
    --moderate-bg: #4a3a0a; --moderate-text: #ffec99;
    --low-bg: #4a1f1f; --low-text: #ffc9c9;
  }}
}}
* {{ box-sizing: border-box; }}
html {{ background: var(--bg); color: var(--text); }}
body {{
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  margin: 0;
  line-height: 1.55;
}}
.skip-link {{
  position: absolute; left: 1rem; top: -4rem;
  background: var(--surface); color: var(--text);
  padding: 0.5rem 1rem; border: 2px solid var(--focus); border-radius: 6px;
}}
.skip-link:focus {{ top: 1rem; }}
.hero {{
  background: linear-gradient(135deg, var(--hero-from), var(--hero-to));
  color: #ffffff;
  padding: 3rem 1.25rem 4rem;
}}
.hero-inner, main {{ max-width: 980px; margin: 0 auto; }}
.hero h1 {{ margin: 0 0 0.4rem; font-size: clamp(2rem, 4vw, 2.6rem); letter-spacing: -0.02em; }}
.hero .tagline {{ margin: 0; opacity: 0.92; max-width: 40rem; }}
.hero .updated {{ margin: 1rem 0 0; font-size: 0.9rem; opacity: 0.85; }}
main {{ padding: 0 1.25rem 3rem; margin-top: -2.5rem; }}
.card {{
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  box-shadow: var(--shadow);
  padding: 1.25rem 1.25rem 0.5rem;
  margin-bottom: 1.5rem;
  overflow-x: auto;
}}
table {{ width: 100%; border-collapse: collapse; }}
caption {{
  caption-side: top; text-align: left;
  font-size: 1.15rem; font-weight: 650;
  padding: 0 0 0.75rem;
}}
th, td {{ text-align: left; padding: 0.7rem 0.6rem; border-bottom: 1px solid var(--border); }}
th {{ background: var(--header-bg); font-size: 0.82rem; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }}
th:first-child, td:first-child {{ border-top-left-radius: 8px; }}
th:last-child, td:last-child {{ border-top-right-radius: 8px; }}
tbody tr:hover {{ background: var(--header-bg); }}
.rank {{ font-weight: 700; color: var(--accent); width: 4rem; }}
.score {{ font-variant-numeric: tabular-nums; font-weight: 600; }}
.empty {{ color: var(--muted); font-style: italic; }}
.badge {{
  display: inline-block; padding: 0.2rem 0.7rem; border-radius: 999px;
  font-size: 0.85rem; font-weight: 600;
}}
.rating-high {{ background: var(--high-bg); color: var(--high-text); }}
.rating-moderate {{ background: var(--moderate-bg); color: var(--moderate-text); }}
.rating-low {{ background: var(--low-bg); color: var(--low-text); }}
.disclaimer {{ color: var(--muted); font-size: 0.9rem; }}
.search {{ margin-bottom: 1.25rem; }}
.search[hidden], tr[hidden] {{ display: none; }}
.search label {{ display: block; font-weight: 600; margin-bottom: 0.4rem; }}
.search input {{
  width: 100%; font: inherit; padding: 0.8rem 1rem;
  border: 1px solid var(--border); border-radius: 12px;
  background: var(--surface); color: var(--text);
}}
.search-status {{ color: var(--muted); font-size: 0.9rem; margin: 0.4rem 0 0; min-height: 1.2em; }}
a:focus-visible, button:focus-visible, input:focus-visible, select:focus-visible, [tabindex]:focus-visible {{
  outline: 3px solid var(--focus);
  outline-offset: 2px;
}}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; transition: none !important; scroll-behavior: auto !important; }}
}}
</style>
</head>
<body>
<a class="skip-link" href="#content">Skip to content</a>
<header class="hero">
<div class="hero-inner">
<h1>TrendScout AI</h1>
<p class="tagline">Spot emerging product opportunities from public trend data.</p>
<p class="updated">Last updated {html.escape(generated_at)} &middot; Refreshed automatically every few hours</p>
</div>
</header>
<main id="content">

<form class="search" role="search" id="search-form" hidden>
<label for="search-input">Search trends and products</label>
<input type="search" id="search-input" name="q" autocomplete="off"
  placeholder="Try a product or topic" aria-describedby="search-status">
<p id="search-status" class="search-status" aria-live="polite"></p>
</form>

<section class="card">
<table id="trends-table">
<caption>Trending topics (Google Trends, US)</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Topic</th><th scope="col">Geo</th><th scope="col">Observed</th></tr></thead>
<tbody>
{trend_rows}
</tbody>
</table>
</section>

<section class="card">
<table id="products-table">
<caption>Scored products</caption>
<thead><tr><th scope="col">Product</th><th scope="col">Score</th><th scope="col">Rating</th><th scope="col">Best supplier</th><th scope="col">Profit per unit (margin)</th><th scope="col">Trending now</th><th scope="col">AI insight</th></tr></thead>
<tbody>
{product_rows}
</tbody>
</table>
</section>

<p class="disclaimer">Scores are a preliminary guide, not financial advice.</p>
</main>
<script>
(function () {{
  var form = document.getElementById("search-form");
  var input = document.getElementById("search-input");
  var status = document.getElementById("search-status");
  var tables = [document.getElementById("trends-table"), document.getElementById("products-table")];
  form.hidden = false;

  function applyFilter() {{
    var query = input.value.trim().toLowerCase();
    var matches = 0, total = 0;
    tables.forEach(function (table) {{
      Array.prototype.forEach.call(table.querySelectorAll("tbody tr[data-search]"), function (row) {{
        total += 1;
        var show = query === "" || row.getAttribute("data-search").indexOf(query) !== -1;
        row.hidden = !show;
        if (show) matches += 1;
      }});
    }});
    status.textContent = query === ""
      ? ""
      : matches + " of " + total + " rows match \u201c" + input.value.trim() + "\u201d.";
  }}

  input.addEventListener("input", applyFilter);
  form.addEventListener("submit", function (event) {{ event.preventDefault(); applyFilter(); }});
}})();
</script>
</body>
</html>
"""


def build_site(out_dir):
    database.initialize_database()
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    trends = latest_trends()
    trend_names = [t["product_name"] for t in trends]
    page = render_html(trends, product_details(trend_names), generated_at)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    return out / "index.html"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m src.site OUTPUT_DIR", file=sys.stderr)
        sys.exit(1)
    print(f"Wrote {build_site(sys.argv[1])}")
