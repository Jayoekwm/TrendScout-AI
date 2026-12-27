"""
TrendScout AI - Local Chat

Ask questions about your products, suppliers, profit estimates and
trends from your own computer. Runs in the terminal. Nothing is served
publicly.

Needs GEMINI_API_KEY in your environment.

Usage:
  export GEMINI_API_KEY=your-key
  python -m src.chat

Type /quit to exit, /reset to clear the conversation.
"""

import os
import sys

import requests

from src import database
from src.insights import API_URL, DEFAULT_MODEL, TIMEOUT_SECONDS
from src.site import latest_trends, product_details

MAX_TRENDS_IN_CONTEXT = 25

SYSTEM_RULES = (
    "You are TrendScout's research assistant for one seller. Answer using only "
    "the data in the context below. If the data does not contain the answer, "
    "say so plainly. Never invent prices, suppliers, sales figures or trends. "
    "Keep answers short and practical."
)


def build_context():
    """Plain-text snapshot of the database for the model to read."""
    database.initialize_database()
    trends = latest_trends(limit=MAX_TRENDS_IN_CONTEXT)
    details = product_details([t["product_name"] for t in trends])

    lines = ["PRODUCTS (sorted by opportunity score):"]
    if not details:
        lines.append("  none entered yet")
    for d in details:
        profit = d["profit"]
        profit_text = (
            f"{profit['profit_per_unit']} per unit, {profit['margin_pct']}% margin"
            if profit else "no profit estimate"
        )
        lines.append(
            f"  - {d['product']}: score {d['score']} ({d['rating']}), "
            f"best supplier {d['best_supplier'] or 'none'}, {profit_text}, "
            f"trending now: {'yes' if d['trending'] else 'no'}"
        )

    lines.append("")
    lines.append("SUPPLIERS:")
    any_supplier = False
    for row in database.get_products():
        for s in database.get_suppliers(row["id"]):
            any_supplier = True
            lines.append(
                f"  - {row['name']} / {s['supplier_name']} ({s['source']}): "
                f"unit price {s['unit_price']}, min order {s['min_order']}, "
                f"shipping {s['shipping_days']} days, rating {s['rating']}"
            )
    if not any_supplier:
        lines.append("  none entered yet")

    lines.append("")
    lines.append(f"TRENDING TOPICS (top {len(trends)}, Google Trends):")
    if not trends:
        lines.append("  no trend data collected yet")
    for t in trends:
        lines.append(f"  - #{int(t['value'])} {t['product_name']} ({t['geography']})")

    return "\n".join(lines)


def ask(question, history, api_key, session=requests, model=None):
    """
    Send the question with context and prior turns. Returns the answer text,
    or raises RuntimeError with a readable message.
    """
    model = model or os.environ.get("GEMINI_MODEL", DEFAULT_MODEL)
    contents = []
    context = build_context()
    for i, (user_msg, model_msg) in enumerate(history):
        text = f"{SYSTEM_RULES}\n\n{context}\n\nQuestion: {user_msg}" if i == 0 else user_msg
        contents.append({"role": "user", "parts": [{"text": text}]})
        contents.append({"role": "model", "parts": [{"text": model_msg}]})
    first = not history
    text = f"{SYSTEM_RULES}\n\n{context}\n\nQuestion: {question}" if first else question
    contents.append({"role": "user", "parts": [{"text": text}]})

    response = session.post(
        API_URL.format(model=model),
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"contents": contents},
        timeout=TIMEOUT_SECONDS,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Gemini returned HTTP {response.status_code}. Check your key and quota.")
    try:
        return response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, TypeError, ValueError):
        raise RuntimeError("Gemini returned an empty or unexpected answer.")


def main(input_func=input, output=print):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        output("Set GEMINI_API_KEY in your environment first. See README.")
        return 1

    output("TrendScout chat. Ask about your products, suppliers or trends.")
    output("Type /quit to exit, /reset to clear the conversation.\n")
    history = []

    while True:
        try:
            question = input_func("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            output("")
            return 0

        if not question:
            continue
        if question == "/quit":
            return 0
        if question == "/reset":
            history = []
            output("Conversation cleared.")
            continue

        try:
            answer = ask(question, history, api_key)
        except RuntimeError as error:
            output(f"Error: {error}")
            continue
        history.append((question, answer))
        output(f"trendscout> {answer}\n")


if __name__ == "__main__":
    sys.exit(main())
