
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
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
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
            CREATE TABLE IF NOT EXISTS score_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                score REAL NOT NULL,
                rating TEXT NOT NULL,
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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

        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(products)")
        }
        if "retail_price" not in columns:
            connection.execute(
                "ALTER TABLE products ADD COLUMN retail_price REAL"
            )

        connection.execute("""
            CREATE TABLE IF NOT EXISTS suppliers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
                supplier_name TEXT NOT NULL,
                source TEXT NOT NULL,
                unit_price REAL NOT NULL,
                min_order INTEGER NOT NULL,
                shipping_days REAL NOT NULL,
                rating REAL NOT NULL,
                url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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


def add_score_history(product_id, score, rating):
    """Record one scoring run so score changes can be tracked over time."""
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO score_history (product_id, score, rating) VALUES (?, ?, ?)",
            (product_id, score, rating),
        )
        return cursor.lastrowid


def get_score_history(product_id):
    """Scoring runs for one product, oldest first."""
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT score, rating, recorded_at FROM score_history "
            "WHERE product_id = ? ORDER BY id ASC",
            (product_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def delete_product(product_id):
    """Delete a product and its suppliers and score history.

    Done explicitly: SQLite ignores ON DELETE CASCADE unless foreign keys are enabled.
    """
    with get_connection() as connection:
        connection.execute("DELETE FROM suppliers WHERE product_id = ?", (product_id,))
        connection.execute("DELETE FROM score_history WHERE product_id = ?", (product_id,))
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
        # Collecting an unchanged feed again must not add identical rows.
        existing = connection.execute("""
            SELECT id FROM market_observations
            WHERE product_name = ? AND source = ? AND metric = ?
              AND value = ? AND geography = ? AND observed_at = ?
        """, (
            observation.product_name.strip(), observation.source.strip(),
            observation.metric.strip(), observation.value,
            observation.geography.strip(), observation.observed_at,
        )).fetchone()
        if existing:
            return existing["id"]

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


def validate_supplier(supplier_name, source, unit_price, min_order, shipping_days, rating):
    if not isinstance(supplier_name, str) or not supplier_name.strip():
        raise ValueError("Supplier name cannot be empty.")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("Source cannot be empty.")
    for value in (unit_price, shipping_days, rating):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
            raise ValueError("Supplier numbers must be finite numbers.")
    if unit_price <= 0:
        raise ValueError("Unit price must be greater than zero.")
    if shipping_days < 0:
        raise ValueError("Shipping days cannot be negative.")
    if not 0 <= rating <= 5:
        raise ValueError("Rating must be between 0 and 5.")
    if isinstance(min_order, bool) or not isinstance(min_order, int) or min_order < 1:
        raise ValueError("Minimum order must be a whole number of at least 1.")


def add_supplier(product_id, supplier_name, source, unit_price, min_order, shipping_days, rating, url=None):
    validate_supplier(supplier_name, source, unit_price, min_order, shipping_days, rating)
    with get_connection() as connection:
        exists = connection.execute(
            "SELECT 1 FROM products WHERE id = ?", (product_id,)
        ).fetchone()
        if exists is None:
            raise ValueError(f"No product with ID {product_id}.")
        cursor = connection.execute("""
            INSERT INTO suppliers
            (product_id, supplier_name, source, unit_price, min_order, shipping_days, rating, url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (product_id, supplier_name.strip(), source.strip(), unit_price,
              min_order, shipping_days, rating, url))
        return cursor.lastrowid


def get_suppliers(product_id):
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM suppliers WHERE product_id = ? ORDER BY id", (product_id,)
        ).fetchall()
        return [dict(row) for row in rows]


def delete_supplier(supplier_id):
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM suppliers WHERE id = ?", (supplier_id,))
        return cursor.rowcount > 0


def set_retail_price(product_id, retail_price):
    if isinstance(retail_price, bool) or not isinstance(retail_price, (int, float)) or not isfinite(retail_price) or retail_price <= 0:
        raise ValueError("Retail price must be a positive number.")
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE products SET retail_price = ? WHERE id = ?", (retail_price, product_id)
        )
        return cursor.rowcount > 0


if __name__ == "__main__":
    initialize_database()
    print("TrendScout AI database initialized.")
