
"""
TrendScout AI - Database Layer

Stores products and historical market observations.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from math import isfinite


DATABASE_PATH = Path(__file__).resolve().parent.parent / "trendscout.db"


@contextmanager
def get_connection():
    """Yield a connection that commits on success and always closes."""
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database():
    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                search_growth REAL NOT NULL,
                competition REAL NOT NULL,
                profit_margin REAL NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS market_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name TEXT NOT NULL,
                source TEXT NOT NULL,
                metric TEXT NOT NULL,
                value REAL NOT NULL,
                unit TEXT NOT NULL,
                geography TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                source_url TEXT,
                collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_observation_product
            ON market_observations(product_name)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_observation_metric
            ON market_observations(metric)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_observation_date
            ON market_observations(observed_at)
        """)


def validate_product(name, search_growth, competition, profit_margin):
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Product name cannot be empty.")

    for value in (search_growth, competition, profit_margin):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Metrics must be numeric.")

        if not isfinite(value) or not 0 <= value <= 100:
            raise ValueError("Metrics must be between 0 and 100.")


def add_product(name, search_growth, competition, profit_margin):
    validate_product(name, search_growth, competition, profit_margin)

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO products
            (name, search_growth, competition, profit_margin)
            VALUES (?, ?, ?, ?)
        """, (name.strip(), search_growth, competition, profit_margin))

        return cursor.lastrowid


def get_products():
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM products ORDER BY id DESC"
        ).fetchall()

        return [dict(row) for row in rows]


def update_product(product_id, name, search_growth, competition, profit_margin):
    validate_product(name, search_growth, competition, profit_margin)

    with get_connection() as connection:
        cursor = connection.execute("""
            UPDATE products
            SET name = ?,
                search_growth = ?,
                competition = ?,
                profit_margin = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (name.strip(), search_growth, competition, profit_margin, product_id))

        return cursor.rowcount > 0


def delete_product(product_id):
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM products WHERE id = ?",
            (product_id,)
        )

        return cursor.rowcount > 0


def add_market_observation(observation):
    """
    Store a validated MarketObservation from a data provider.
    """

    observation.validate()

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO market_observations (
                product_name,
                source,
                metric,
                value,
                unit,
                geography,
                observed_at,
                source_url
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            observation.product_name.strip(),
            observation.source.strip(),
            observation.metric.strip(),
            observation.value,
            observation.unit.strip(),
            observation.geography.strip(),
            observation.observed_at,
            observation.source_url
        ))

        return cursor.lastrowid


def get_market_observations(
    product_name=None,
    metric=None,
    limit=100
):
    """
    Retrieve historical observations with optional filters.
    """

    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("Limit must be a positive integer.")

    query = "SELECT * FROM market_observations"
    conditions = []
    parameters = []

    if product_name is not None:
        conditions.append("product_name = ?")
        parameters.append(product_name)

    if metric is not None:
        conditions.append("metric = ?")
        parameters.append(metric)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY observed_at DESC, id DESC LIMIT ?"
    parameters.append(limit)

    with get_connection() as connection:
        rows = connection.execute(
            query, parameters
        ).fetchall()

        return [dict(row) for row in rows]


if __name__ == "__main__":
    initialize_database()
    print("TrendScout AI database initialized.")
