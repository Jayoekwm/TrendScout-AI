"""
TrendScout AI - Publish the private phone version.

Writes data/snapshot.json and public/index.html (dashboard with the chat
room and passcode prompt). The Gemini key is NOT written to these files.

Usage:
  python -m src.publish
"""

from pathlib import Path

from src import site, snapshot

ROOT = Path(__file__).resolve().parent.parent


def main():
    snapshot.export()
    out = ROOT / "public" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(site.build_page(include_chat=True, require_passcode=True), encoding="utf-8")
    print(f"Wrote {snapshot.SNAPSHOT_PATH} and {out}")


if __name__ == "__main__":
    main()
