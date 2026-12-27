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


def render_html(trends, products, generated_at):
    trend_rows = "\n".join(
        f"<tr><td>{int(t['value'])}</td>"
        f"<td>{html.escape(t['product_name'])}</td>"
        f"<td>{html.escape(t['geography'])}</td>"
        f"<td>{html.escape(t['observed_at'])}</td></tr>"
        for t in trends
    ) or '<tr><td colspan="4">No trend data yet.</td></tr>'

    product_rows = "\n".join(
        f"<tr><td>{html.escape(p['product'])}</td>"
        f"<td>{p['score']}</td>"
        f"<td>{html.escape(p['rating'])}</td></tr>"
        for p in products
    ) or '<tr><td colspan="3">No products scored yet.</td></tr>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TrendScout AI</title>
<style>
:root {{
  color-scheme: light dark;
  --bg: #ffffff;
  --text: #1a1a1a;
  --muted: #5c5c5c;
  --border: #d6d6d6;
  --header-bg: #f5f5f5;
  --focus: #0b5cad;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg: #121212;
    --text: #f0f0f0;
    --muted: #b8b8b8;
    --border: #3a3a3a;
    --header-bg: #1e1e1e;
    --focus: #8ab4f8;
  }}
}}
html {{ background: var(--bg); color: var(--text); }}
body {{ font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 960px; padding: 0 1rem; line-height: 1.5; }}
h1 {{ margin-bottom: 0.2rem; }}
.updated {{ color: var(--muted); margin-top: 0; }}
.skip-link {{ position: absolute; left: 1rem; top: -4rem; background: var(--bg); color: var(--text); padding: 0.5rem 1rem; border: 2px solid var(--focus); }}
.skip-link:focus {{ top: 1rem; }}
table {{ width: 100%; border-collapse: collapse; margin-bottom: 2rem; }}
caption {{ caption-side: top; text-align: left; font-weight: 600; padding: 0.5rem 0; }}
th, td {{ text-align: left; padding: 0.5rem; border-bottom: 1px solid var(--border); }}
th {{ background: var(--header-bg); }}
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
<header>
<h1>TrendScout AI</h1>
<p class="updated">Last updated {html.escape(generated_at)}. Refreshed automatically every few hours.</p>
</header>
<main id="content">

<table>
<caption>Trending topics (Google Trends, US)</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Topic</th><th scope="col">Geo</th><th scope="col">Observed</th></tr></thead>
<tbody>
{trend_rows}
</tbody>
</table>

<table>
<caption>Scored products</caption>
<thead><tr><th scope="col">Product</th><th scope="col">Score</th><th scope="col">Rating</th></tr></thead>
<tbody>
{product_rows}
</tbody>
</table>

<p>Scores are a preliminary guide, not financial advice.</p>
</main>
</body>
</html>
"""


def build_site(out_dir):
    database.initialize_database()
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    page = render_html(latest_trends(), score_stored_products(), generated_at)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    return out / "index.html"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m src.site OUTPUT_DIR", file=sys.stderr)
        sys.exit(1)
    print(f"Wrote {build_site(sys.argv[1])}")
