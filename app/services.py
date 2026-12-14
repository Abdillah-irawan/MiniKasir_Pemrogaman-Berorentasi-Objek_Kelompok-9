from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import secrets
import sqlite3

from .db import get_db
from .models import (
    DaftarProduk, DetailTransaksi, Pembayaran, Struk, Transaksi,
    as_decimal, produk_dari_row,
)


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def rupiah_int(value, field="Nominal") -> int:
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError(f"{field} harus berupa angka bulat.")
    if number < 0:
        raise ValueError(f"{field} tidak boleh negatif.")
    return number


def list_products(search: str = "", category: str = ""):
    db = get_db()
    query = "SELECT * FROM products WHERE 1=1"
    params = []
    if search.strip():
        term = f"%{search.strip()}%"
        query += " AND (name LIKE ? OR barcode LIKE ? OR category LIKE ?)"
        params.extend([term, term, term])
    if category.strip() and category != "Semua kategori":
        query += " AND category = ?"
        params.append(category)
    query += " ORDER BY name COLLATE NOCASE"
    rows = db.execute(query, params).fetchall()
    return rows


def save_product(form, photo_filename=None):
    db = get_db()
    product_id = form.get("id", "").strip()
    barcode = form.get("barcode", "").strip() or None
    name = form.get("name", "").strip()
    category = form.get("category", "Umum").strip() or "Umum"
    unit = form.get("unit", "PCS").upper()
    if not name:
        raise ValueError("Nama produk wajib diisi.")
    if unit not in {"PCS", "KG", "LUSIN"}:
        raise ValueError("Satuan produk tidak dikenal.")
    price = rupiah_int(form.get("price"), "Harga")
    stock = as_decimal(form.get("stock"), "Stok")
    if stock < 0:
        raise ValueError("Stok tidak boleh negatif.")
    if unit in {"PCS", "LUSIN"} and stock != stock.to_integral_value():
        raise ValueError(f"Stok untuk {unit} harus bilangan bulat.")
    if stock.as_tuple().exponent < -3:
        raise ValueError("Stok maksimal menggunakan 3 angka di belakang koma.")
    photo = photo_filename or None
    try:
        if product_id:
            existing = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
            if not existing:
                raise ValueError("Produk tidak ditemukan.")
            if not photo:
                photo = existing["photo"]
            db.execute(
                "UPDATE products SET barcode=?, name=?, category=?, price=?, unit=?, stock=?, photo=? WHERE id=?",
                (barcode, name, category, price, unit, str(stock), photo, product_id),
            )
            return int(product_id), "Produk berhasil diperbarui."
        cur = db.execute(
            "INSERT INTO products (barcode,name,category,price,unit,stock,photo,created_at) VALUES (?,?,?,?,?,?,?,?)",
            (barcode, name, category, price, unit, str(stock), photo, now_text()),
        )
        return cur.lastrowid, "Produk berhasil ditambahkan."
    except sqlite3.IntegrityError as exc:
        if "barcode" in str(exc).lower():
            raise ValueError("Barcode sudah digunakan produk lain.")
        raise ValueError("Data produk tidak dapat disimpan.")


def delete_product(product_id: int):
    db = get_db()
    try:
        db.execute("DELETE FROM products WHERE id=?", (product_id,))
        if db.execute("SELECT changes()").fetchone()[0] == 0:
            raise ValueError("Produk tidak ditemukan.")
    except sqlite3.IntegrityError:
        raise ValueError("Produk tidak dapat dihapus karena sudah tercatat dalam transaksi. Ubah stok menjadi 0 atau biarkan sebagai arsip.")


def checkout(items_payload, amount_paid):
    """Validate and persist a sale atomically; stock and sale cannot drift apart."""
    if not isinstance(items_payload, list) or not items_payload:
        raise ValueError("Keranjang masih kosong.")
    uang = rupiah_int(amount_paid, "Uang diterima")
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    try:
        # Merge duplicate product IDs to avoid duplicate lines caused by repeated requests.
        merged: dict[int, Decimal] = {}
        for raw in items_payload:
            try:
                product_id = int(raw.get("product_id"))
            except (TypeError, ValueError, AttributeError):
                raise ValueError("Data produk dalam keranjang tidak valid.")
            quantity = as_decimal(raw.get("quantity"), "Jumlah")
            merged[product_id] = merged.get(product_id, Decimal("0")) + quantity

        sale_details = []
        stock_updates = []
        total = 0
        for product_id, quantity in merged.items():
            row = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
            if not row:
                raise ValueError("Ada produk dalam keranjang yang sudah tidak tersedia.")
            product = produk_dari_row(row)
            quantity = product.validasi_jumlah(quantity)
            subtotal = product.hitung_harga(quantity)
            product.kurangi_stok(quantity)
            total += subtotal
            sale_details.append(DetailTransaksi(row["name"], row["price"], quantity, row["unit"], subtotal))
            stock_updates.append((str(product.get_stok()), product_id))

        payment = Pembayaran(total, uang)
        created_at = now_text()
        code = "TRX-" + datetime.now().strftime("%y%m%d-%H%M%S") + "-" + secrets.token_hex(2).upper()
        transaction = Transaksi(code, sale_details, payment, created_at)

        cur = db.execute(
            "INSERT INTO sales (code,created_at,total,amount_paid,change_amount) VALUES (?,?,?,?,?)",
            (transaction.kode, transaction.created_at, transaction.total, payment.uang_diterima, payment.kembalian),
        )
        sale_id = cur.lastrowid
        detail_rows = []
        for product_id, quantity in merged.items():
            row = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
            product = produk_dari_row(row)
            qty = product.validasi_jumlah(quantity)
            subtotal = product.hitung_harga(qty)
            detail_rows.append((sale_id, product_id, row["name"], row["barcode"], row["unit"], row["price"], str(qty), subtotal))
        db.executemany(
            "INSERT INTO sale_items (sale_id,product_id,product_name,barcode,unit,unit_price,quantity,subtotal) VALUES (?,?,?,?,?,?,?,?)",
            detail_rows,
        )
        db.executemany("UPDATE products SET stock=? WHERE id=?", stock_updates)
        db.execute("COMMIT")
        receipt = Struk(transaction).ringkasan()
        return {"sale_id": sale_id, "code": code, "receipt": receipt}
    except Exception:
        db.execute("ROLLBACK")
        raise


def sale_with_items(sale_id: int):
    db = get_db()
    sale = db.execute("SELECT * FROM sales WHERE id=?", (sale_id,)).fetchone()
    if not sale:
        return None, []
    items = db.execute("SELECT * FROM sale_items WHERE sale_id=? ORDER BY id", (sale_id,)).fetchall()
    return sale, items


def get_dashboard_data():
    db = get_db()
    today = datetime.now().strftime("%Y-%m-%d")
    today_row = db.execute(
        "SELECT COUNT(*) AS count, COALESCE(SUM(total),0) AS total FROM sales WHERE date(created_at)=?", (today,)
    ).fetchone()
    products = db.execute("SELECT COUNT(*) AS n FROM products").fetchone()["n"]
    low_stock = db.execute("SELECT * FROM products WHERE CAST(stock AS REAL) <= 5 ORDER BY CAST(stock AS REAL), name LIMIT 6").fetchall()
    recent = db.execute("SELECT * FROM sales ORDER BY id DESC LIMIT 6").fetchall()
    chart_rows = db.execute(
        "SELECT date(created_at) AS day, SUM(total) AS total FROM sales WHERE date(created_at) >= date('now','localtime','-6 days') GROUP BY date(created_at) ORDER BY day"
    ).fetchall()
    return {
        "today_sales": today_row["total"],
        "today_count": today_row["count"],
        "product_count": products,
        "low_stock": low_stock,
        "recent": recent,
        "chart": chart_rows,
    }


def get_history(search="", date_from="", date_to=""):
    db = get_db()
    sql = "SELECT * FROM sales WHERE 1=1"
    params = []
    if search.strip():
        sql += " AND code LIKE ?"
        params.append(f"%{search.strip()}%")
    if date_from:
        sql += " AND date(created_at) >= date(?)"
        params.append(date_from)
    if date_to:
        sql += " AND date(created_at) <= date(?)"
        params.append(date_to)
    sql += " ORDER BY id DESC LIMIT 300"
    return db.execute(sql, params).fetchall()


def get_report(date_from="", date_to=""):
    db = get_db()
    if not date_from:
        date_from = datetime.now().strftime("%Y-%m-01")
    if not date_to:
        date_to = datetime.now().strftime("%Y-%m-%d")
    summary = db.execute(
        "SELECT COUNT(*) AS count, COALESCE(SUM(total),0) AS revenue, COALESCE(AVG(total),0) AS average FROM sales WHERE date(created_at) BETWEEN date(?) AND date(?)",
        (date_from, date_to),
    ).fetchone()
    daily = db.execute(
        "SELECT date(created_at) AS day, COUNT(*) AS count, SUM(total) AS total FROM sales WHERE date(created_at) BETWEEN date(?) AND date(?) GROUP BY date(created_at) ORDER BY day",
        (date_from, date_to),
    ).fetchall()
    top_products = db.execute(
        "SELECT product_name, unit, SUM(CAST(quantity AS REAL)) AS quantity, SUM(subtotal) AS revenue FROM sale_items si JOIN sales s ON s.id=si.sale_id WHERE date(s.created_at) BETWEEN date(?) AND date(?) GROUP BY product_id, product_name, unit ORDER BY revenue DESC LIMIT 5",
        (date_from, date_to),
    ).fetchall()
    return {"from": date_from, "to": date_to, "summary": summary, "daily": daily, "top_products": top_products}
