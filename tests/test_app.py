import os
import tempfile
import unittest

from app import create_app
from app.db import get_db


class MiniKasirTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp.name, "test.sqlite3")
        self.app = create_app({
            "TESTING": True,
            "DATABASE": self.db_path,
            "UPLOAD_FOLDER": os.path.join(self.temp.name, "uploads"),
        })
        self.client = self.app.test_client()
        with self.app.app_context():
            self.db = get_db()
            self.product = self.db.execute("SELECT * FROM products WHERE unit='PCS' LIMIT 1").fetchone()
            self.kg_product = self.db.execute("SELECT * FROM products WHERE unit='KG' LIMIT 1").fetchone()

    def tearDown(self):
        self.temp.cleanup()

    def test_main_pages_load(self):
        for path in ["/", "/products", "/pos", "/history", "/reports"]:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)

    def test_api_search_products(self):
        response = self.client.get("/api/products?q=Air%20Mineral")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data)
        self.assertIn("Air Mineral", data[0]["name"])

    def test_checkout_success_and_stock_reduction(self):
        product_id = self.product["id"]
        before = float(self.product["stock"])
        response = self.client.post("/api/checkout", json={
            "items": [{"product_id": product_id, "quantity": 2}],
            "amount_paid": int(self.product["price"]) * 2 + 1000,
        })
        self.assertEqual(response.status_code, 201, response.get_json())
        body = response.get_json()
        self.assertTrue(body["ok"])
        with self.app.app_context():
            after = float(get_db().execute("SELECT stock FROM products WHERE id=?", (product_id,)).fetchone()["stock"])
        self.assertEqual(after, before - 2)
        receipt = self.client.get(body["redirect"])
        self.assertEqual(receipt.status_code, 200)
        self.assertIn(body["code"].encode(), receipt.data)

    def test_insufficient_payment_does_not_reduce_stock(self):
        product_id = self.product["id"]
        before = self.product["stock"]
        response = self.client.post("/api/checkout", json={
            "items": [{"product_id": product_id, "quantity": 2}],
            "amount_paid": 1,
        })
        self.assertEqual(response.status_code, 400)
        with self.app.app_context():
            after = get_db().execute("SELECT stock FROM products WHERE id=?", (product_id,)).fetchone()["stock"]
        self.assertEqual(after, before)

    def test_insufficient_stock_does_not_create_sale(self):
        product_id = self.product["id"]
        response = self.client.post("/api/checkout", json={
            "items": [{"product_id": product_id, "quantity": 999999}],
            "amount_paid": 999999999,
        })
        self.assertEqual(response.status_code, 400)
        with self.app.app_context():
            count = get_db().execute("SELECT COUNT(*) AS n FROM sales").fetchone()["n"]
        self.assertEqual(count, 0)

    def test_fractional_piece_quantity_rejected(self):
        response = self.client.post("/api/checkout", json={
            "items": [{"product_id": self.product["id"], "quantity": 1.5}],
            "amount_paid": 999999,
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn("bilangan bulat", response.get_json()["message"])

    def test_kg_fraction_quantity_supported(self):
        response = self.client.post("/api/checkout", json={
            "items": [{"product_id": self.kg_product["id"], "quantity": 0.5}],
            "amount_paid": int(float(self.kg_product["price"]) * 0.5) + 100,
        })
        self.assertEqual(response.status_code, 201, response.get_json())

    def test_empty_cart_rejected(self):
        response = self.client.post("/api/checkout", json={"items": [], "amount_paid": 0})
        self.assertEqual(response.status_code, 400)
        self.assertIn("kosong", response.get_json()["message"].lower())

    def test_product_create_update_delete(self):
        create = self.client.post("/products/save", data={
            "name": "Kopi Uji Coba", "barcode": "TEST-888", "category": "Minuman",
            "price": "9000", "unit": "PCS", "stock": "5",
        }, follow_redirects=True)
        self.assertEqual(create.status_code, 200)
        with self.app.app_context():
            created = get_db().execute("SELECT * FROM products WHERE barcode='TEST-888'").fetchone()
        self.assertIsNotNone(created)
        update = self.client.post("/products/save", data={
            "id": str(created["id"]), "name": "Kopi Uji Coba Baru", "barcode": "TEST-888",
            "category": "Minuman", "price": "10000", "unit": "PCS", "stock": "8",
        }, follow_redirects=True)
        self.assertEqual(update.status_code, 200)
        with self.app.app_context():
            updated = get_db().execute("SELECT * FROM products WHERE id=?", (created["id"],)).fetchone()
        self.assertEqual(updated["name"], "Kopi Uji Coba Baru")
        delete = self.client.post(f"/products/{created['id']}/delete", follow_redirects=True)
        self.assertEqual(delete.status_code, 200)
        with self.app.app_context():
            deleted = get_db().execute("SELECT * FROM products WHERE id=?", (created["id"],)).fetchone()
        self.assertIsNone(deleted)

    def test_history_and_report_after_sale(self):
        self.client.post("/api/checkout", json={
            "items": [{"product_id": self.product["id"], "quantity": 1}],
            "amount_paid": int(self.product["price"]),
        })
        self.assertEqual(self.client.get("/history").status_code, 200)
        report = self.client.get("/reports")
        self.assertEqual(report.status_code, 200)
        csv_response = self.client.get("/reports/export.csv")
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn(b"Tanggal", csv_response.data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
