"""
load_db.py — Loads clean_books.csv into a normalized SQLite database.

Schema (exactly the two-table PK/FK structure required by the assignment):

    categories(category_id INTEGER PRIMARY KEY, category_name TEXT UNIQUE)

    books(book_id INTEGER PRIMARY KEY, title TEXT, price_gbp REAL,
          price_inr REAL, rating INTEGER, in_stock INTEGER,
          category_id INTEGER REFERENCES categories(category_id))

Run:
    python load_db.py
Input:
    clean_books.csv
Output:
    zepto.db  (SQLite file)
"""

import sqlite3
import pandas as pd

INPUT_FILE = "clean_books.csv"
DB_FILE = "zepto.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    category_id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS books (
    book_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    price_gbp REAL NOT NULL,
    price_inr REAL NOT NULL,
    rating INTEGER,
    in_stock INTEGER NOT NULL,
    category_id INTEGER NOT NULL,
    FOREIGN KEY (category_id) REFERENCES categories(category_id)
);
"""


def build_db(df: pd.DataFrame, db_path: str = DB_FILE):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.executescript(SCHEMA)

    categories = sorted(df["category"].unique())
    cur.executemany(
        "INSERT OR IGNORE INTO categories (category_name) VALUES (?)",
        [(c,) for c in categories],
    )
    conn.commit()

    cat_map = dict(cur.execute("SELECT category_name, category_id FROM categories").fetchall())

    records = [
        (
            int(row.book_id),
            row.title,
            float(row.price_gbp),
            float(row.price_inr),
            int(row.rating),
            int(bool(row.in_stock)),
            cat_map[row.category],
        )
        for row in df.itertuples(index=False)
    ]
    cur.executemany(
        """INSERT OR REPLACE INTO books
           (book_id, title, price_gbp, price_inr, rating, in_stock, category_id)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        records,
    )
    conn.commit()

    n_books = cur.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    n_categories = cur.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
    print(f"Loaded {n_books} books across {n_categories} categories into {db_path}")

    conn.close()


if __name__ == "__main__":
    df = pd.read_csv(INPUT_FILE)
    build_db(df)
