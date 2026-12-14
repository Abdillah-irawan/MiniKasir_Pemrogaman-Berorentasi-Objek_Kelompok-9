from __future__ import annotations

import csv
import io
import os
import uuid
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from flask import (
    Blueprint, abort, current_app, flash, jsonify, make_response,
    redirect, render_template, request, send_from_directory, url_for,
)
from werkzeug.utils import secure_filename

from .db import get_db
from .services import (
    checkout, delete_product, get_dashboard_data, get_history, get_report,
    list_products, sale_with_items, save_product,
)

bp = Blueprint("main", __name__)
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}


def money(value):
    try:
        return "Rp" + f"{int(value):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "Rp0"


def quantity(value):
    try:
        number = Decimal(str(value))
        text = f"{number:f}"
        return text.rstrip("0").rstrip(".") if "." in text else text
    except Exception:
        return str(value)


@bp.app_template_filter("money")
def money_filter(value):
    return money(value)


@bp.app_template_filter("qty")
def quantity_filter(value):
    return quantity(value)


@bp.app_context_processor
def inject_globals():
    return {"current_year": datetime.now().year}


def save_uploaded_photo(file_storage):
    if not file_storage or not file_storage.filename:
        return None
    original = secure_filename(file_storage.filename)
    extension = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("Format foto harus PNG, JPG, JPEG, WEBP, atau GIF.")
    filename = f"{uuid.uuid4().hex}.{extension}"
    target = Path(current_app.config["UPLOAD_FOLDER"]) / filename
    file_storage.save(target)
    return filename


@bp.get("/")
def dashboard():
    data = get_dashboard_data()
    chart = list(data["chart"])
    chart_labels = [row["day"][5:] for row in chart]
    chart_values = [row["total"] for row in chart]
    return render_template("dashboard.html", data=data, chart_labels=chart_labels, chart_values=chart_values)


@bp.get("/products")
def products():
    search = request.args.get("q", "")
    category = request.args.get("category", "")
    rows = list_products(search, category)
    categories = [row["category"] for row in get_db().execute("SELECT DISTINCT category FROM products ORDER BY category").fetchall()]
    return render_template("products.html", products=rows, categories=categories, search=search, selected_category=category)


@bp.post("/products/save")
def products_save():
    try:
        photo = save_uploaded_photo(request.files.get("photo"))
        _product_id, message = save_product(request.form, photo)
        flash(message, "success")
    except (ValueError, OSError) as exc:
        flash(str(exc), "error")
    return redirect(url_for("main.products"))


@bp.post("/products/<int:product_id>/delete")
def products_delete(product_id):
    try:
        delete_product(product_id)
        flash("Produk berhasil dihapus.", "success")
    except ValueError as exc:
        flash(str(exc), "error")
    return redirect(url_for("main.products"))


@bp.get("/pos")
def pos():
    rows = list_products()
    categories = [row["category"] for row in get_db().execute("SELECT DISTINCT category FROM products ORDER BY category").fetchall()]
    product_data = []
    for row in rows:
        product_data.append({
            "id": row["id"], "barcode": row["barcode"] or "", "name": row["name"],
            "category": row["category"], "price": row["price"], "unit": row["unit"],
            "stock": row["stock"], "photo": row["photo"],
        })
    return render_template("pos.html", product_data=product_data, categories=categories)


@bp.get("/api/products")
def api_products():
    search = request.args.get("q", "")
    category = request.args.get("category", "")
    rows = list_products(search, category)
    return jsonify([{
        "id": row["id"], "barcode": row["barcode"] or "", "name": row["name"],
        "category": row["category"], "price": row["price"], "unit": row["unit"],
        "stock": row["stock"], "photo": row["photo"],
    } for row in rows])


@bp.post("/api/checkout")
def api_checkout():
    payload = request.get_json(silent=True) or {}
    try:
        result = checkout(payload.get("items"), payload.get("amount_paid"))
        return jsonify({
            "ok": True,
            "message": "Transaksi berhasil disimpan.",
            "sale_id": result["sale_id"],
            "code": result["code"],
            "redirect": url_for("main.receipt", sale_id=result["sale_id"]),
        }), 201
    except ValueError as exc:
        return jsonify({"ok": False, "message": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Checkout failed")
        return jsonify({"ok": False, "message": "Transaksi gagal diproses. Tidak ada stok yang dikurangi."}), 500


@bp.get("/history")
def history():
    search = request.args.get("q", "")
    date_from = request.args.get("from", "")
    date_to = request.args.get("to", "")
    rows = get_history(search, date_from, date_to)
    total = sum(row["total"] for row in rows)
    return render_template("history.html", sales=rows, search=search, date_from=date_from, date_to=date_to, visible_total=total)


@bp.get("/receipt/<int:sale_id>")
def receipt(sale_id):
    sale, items = sale_with_items(sale_id)
    if not sale:
        abort(404)
    return render_template("receipt.html", sale=sale, items=items)


@bp.get("/reports")
def reports():
    date_from = request.args.get("from", "")
    date_to = request.args.get("to", "")
    report = get_report(date_from, date_to)
    daily = list(report["daily"])
    max_total = max([row["total"] for row in daily], default=1) or 1
    return render_template("reports.html", report=report, max_total=max_total)


@bp.get("/reports/export.csv")
def export_report():
    date_from = request.args.get("from", "")
    date_to = request.args.get("to", "")
    report = get_report(date_from, date_to)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Tanggal", "Jumlah Transaksi", "Total Penjualan (Rupiah)"])
    for row in report["daily"]:
        writer.writerow([row["day"], row["count"], row["total"]])
    response = make_response("\ufeff" + output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = "attachment; filename=laporan-minikasir.csv"
    return response


@bp.get("/health")
def health():
    return jsonify({"status": "ok", "app": "MiniKasir"})
