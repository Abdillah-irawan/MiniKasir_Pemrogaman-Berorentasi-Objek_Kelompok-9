from __future__ import annotations

import sqlite3
from pathlib import Path
from flask import current_app, g


SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    barcode TEXT UNIQUE,
    name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Umum',
    price INTEGER NOT NULL CHECK(price >= 0),
    unit TEXT NOT NULL CHECK(unit IN ('PCS','KG','LUSIN')),
    stock TEXT NOT NULL DEFAULT '0',
    photo TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    total INTEGER NOT NULL CHECK(total >= 0),
    amount_paid INTEGER NOT NULL CHECK(amount_paid >= total),
    change_amount INTEGER NOT NULL CHECK(change_amount >= 0)
);
CREATE TABLE IF NOT EXISTS sale_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL REFERENCES sales(id) ON DELETE RESTRICT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    product_name TEXT NOT NULL,
    barcode TEXT,
    unit TEXT NOT NULL,
    unit_price INTEGER NOT NULL,
    quantity TEXT NOT NULL,
    subtotal INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
CREATE INDEX IF NOT EXISTS idx_sales_created ON sales(created_at);
CREATE INDEX IF NOT EXISTS idx_sales_code ON sales(code);
"""

SEED_PRODUCTS = [
    ("8991002101011", "Air Mineral 600 ml", "Minuman", 3000, "PCS", "48"),
    ("8991002101028", "Teh Botol 350 ml", "Minuman", 5000, "PCS", "36"),
    ("8991002101035", "Mi Instan Goreng", "Makanan", 3500, "PCS", "80"),
    ("8991002101042", "Susu UHT Cokelat", "Minuman", 6500, "PCS", "24"),
    ("8991002101059", "Gula Pasir", "Sembako", 18000, "KG", "20"),
    ("8991002101066", "Beras Premium", "Sembako", 15000, "KG", "35"),
    ("8991002101073", "Telur Ayam", "Sembako", 29000, "KG", "12"),
    ("8991002101080", "Tisu Wajah", "Rumah Tangga", 12000, "PCS", "18"),
    ("8991002101097", "Sabun Mandi", "Perawatan", 4500, "PCS", "32"),
    ("8991002101103", "Pulpen Hitam (1 lusin)", "Alat Tulis", 18000, "LUSIN", "8"),
]


def get_db():
    if "db" not in g:
        db_path = current_app.config["DATABASE"]
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(db_path, timeout=10, isolation_level=None)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA busy_timeout = 10000")
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    count = db.execute("SELECT COUNT(*) AS n FROM products").fetchone()["n"]
    if count == 0:
        from datetime import datetime
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db.executemany(
            "INSERT INTO products (barcode,name,category,price,unit,stock,created_at) VALUES (?,?,?,?,?,?,?)",
            [(barcode, name, category, price, unit, stock, now) for barcode, name, category, price, unit, stock in SEED_PRODUCTS],
        )


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
