"""
TrendScout AI - Trend Momentum

Turns stored Google Trends observations into one point per topic per day and
shows which topics are new or climbing. It only reports what was observed:
rank position is not search volume, and it does not predict sales.
"""

from src import database

MAX_ROWS = 5000


def daily_series(geography=None, rows=None):
    """
    Return (geography, {topic: [(date, rank), ...]}) with dates ascending.

    One country only; without one, the country of the newest observation.
    If a topic was seen several times in a day, the latest sighting wins.
    """
    if rows is None:
        rows = database.get_market_observations(metric="trending_rank", limit=MAX_ROWS)
    if not rows:
        return geography, {}
    rows = sorted(rows, key=lambda r: (r["observed_at"], r.get("id", 0)))
    geography = (geography or rows[-1]["geography"]).upper()

    points = {}
    for row in rows:
        if row["geography"] != geography:
            continue
        points.setdefault(row["product_name"], {})[row["observed_at"][:10]] = int(row["value"])
    return geography, {topic: sorted(days.items()) for topic, days in points.items()}


def emerging_topics(geography=None, limit=10):
    """
    Topics on the newest collected day that are new or climbing.

    Status is "new" (not seen on any earlier day) or "rising" (better rank than
    the previous day it was seen). With only one day of data nothing can be
    compared, so "enough_history" is False and no topics are returned.
    """
    geography, series = daily_series(geography)
    all_days = sorted({day for points in series.values() for day, _ in points})
    result = {
        "geography": geography,
        "days_of_data": len(all_days),
        "enough_history": len(all_days) >= 2,
        "topics": [],
    }
    if not result["enough_history"]:
        return result

    latest = all_days[-1]
    for topic, points in series.items():
        day, rank = points[-1]
        if day != latest:
            continue
        if len(points) == 1:
            status, change = "new", None
        else:
            change = points[-2][1] - rank  # positive means it moved up
            if change <= 0:
                continue
            status = "rising"
        result["topics"].append({
            "topic": topic, "status": status, "rank": rank,
            "change": change, "days_seen": len(points),
        })

    # Climbers first (biggest jump), then new entries by rank.
    result["topics"].sort(key=lambda t: (t["status"] != "rising", -(t["change"] or 0), t["rank"], t["topic"]))
    result["topics"] = result["topics"][:limit]
    return result
