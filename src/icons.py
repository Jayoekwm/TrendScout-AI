"""
TrendScout AI - Home-screen icons and web app manifest.

Writes PNG icons and manifest.webmanifest into public/. Pure Python, no
image libraries needed.

Usage:
  python -m src.icons
"""

import json
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLUE = (59, 79, 214)
WHITE = (255, 255, 255)


def _chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


def make_png(size):
    """A blue square with a white 'T' mark."""
    bar_top, bar_bottom = int(size * 0.26), int(size * 0.38)
    bar_left, bar_right = int(size * 0.24), int(size * 0.76)
    stem_left, stem_right = int(size * 0.44), int(size * 0.56)
    stem_bottom = int(size * 0.78)
    rows = bytearray()
    for y in range(size):
        rows.append(0)  # no filter
        for x in range(size):
            on_bar = bar_top <= y < bar_bottom and bar_left <= x < bar_right
            on_stem = stem_left <= x < stem_right and y < stem_bottom
            rows.extend(WHITE if (on_bar or on_stem) else BLUE)
    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header)
            + _chunk(b"IDAT", zlib.compress(bytes(rows), 9))
            + _chunk(b"IEND", b""))


def manifest():
    return {
        "name": "TrendScout AI",
        "short_name": "TrendScout",
        "start_url": "./",
        "display": "standalone",
        "background_color": "#f7f8fb",
        "theme_color": "#3b4fd6",
        "icons": [
            {"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }


def main():
    out = ROOT / "public"
    out.mkdir(parents=True, exist_ok=True)
    for size in (180, 192, 512):
        (out / f"icon-{size}.png").write_bytes(make_png(size))
    (out / "manifest.webmanifest").write_text(json.dumps(manifest(), indent=2), encoding="utf-8")
    print(f"Wrote icons and manifest to {out}")


if __name__ == "__main__":
    main()
