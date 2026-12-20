"""Product service: owns the catalogue and the stock levels."""
import os

from flask import Flask, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="endpoint")
metrics.info("app_info", "Application info", service="product-service",
             version=os.getenv("APP_VERSION", "dev"))

pool = ConnectionPool(os.getenv("DATABASE_URL", ""), min_size=1, max_size=5,
                      open=False, kwargs={"row_factory": dict_row})

SEED = [("Mechanical Keyboard", 8500, 1000), ("Wireless Mouse", 3200, 1000),
        ("USB-C Hub", 5400, 1000), ("Laptop Stand", 4100, 1000),
        ("Limited Edition Webcam", 12900, 2)]


def init_db():
    pool.open(wait=True, timeout=60)
    with pool.connection() as conn:
        # Replicas start together; the lock stops them creating and seeding twice.
        conn.execute("SELECT pg_advisory_xact_lock(1)")
        conn.execute("""CREATE TABLE IF NOT EXISTS products (
            id SERIAL PRIMARY KEY, name TEXT UNIQUE NOT NULL,
            price INTEGER NOT NULL CHECK (price >= 0),
            stock INTEGER NOT NULL CHECK (stock >= 0))""")
        for row in SEED:
            conn.execute("INSERT INTO products (name, price, stock) VALUES (%s, %s, %s) "
                         "ON CONFLICT (name) DO NOTHING", row)


def query(sql, params=()):
    with pool.connection() as conn:
        return conn.execute(sql, params).fetchall()


def read_quantity():
    quantity = (request.get_json(silent=True) or {}).get("quantity")
    return quantity if type(quantity) is int and 1 <= quantity <= 1000 else None


@app.get("/healthz")
@metrics.do_not_track()
def healthz():
    return jsonify(status="ok")


@app.get("/readyz")
@metrics.do_not_track()
def readyz():
    try:
        query("SELECT 1 AS ok")
    except Exception:
        app.logger.exception("database not reachable")
        return jsonify(status="database unavailable"), 503
    return jsonify(status="ready")


@app.get("/products")
def list_products():
    return jsonify(query("SELECT id, name, price, stock FROM products ORDER BY id"))


@app.post("/products/<int:product_id>/reserve")
def reserve(product_id):
    quantity = read_quantity()
    if quantity is None:
        return jsonify(error="quantity must be a whole number from 1 to 1000"), 400
    # One atomic UPDATE, so two simultaneous buyers cannot oversell.
    rows = query("UPDATE products SET stock = stock - %s WHERE id = %s AND stock >= %s "
                 "RETURNING id, name, price, stock", (quantity, product_id, quantity))
    if rows:
        return jsonify(rows[0])
    if query("SELECT id FROM products WHERE id = %s", (product_id,)):
        return jsonify(error="not enough stock"), 409
    return jsonify(error="product not found"), 404


@app.post("/products/<int:product_id>/release")
def release(product_id):
    quantity = read_quantity()
    if quantity is None:
        return jsonify(error="quantity must be a whole number from 1 to 1000"), 400
    rows = query("UPDATE products SET stock = stock + %s WHERE id = %s "
                 "RETURNING id, name, price, stock", (quantity, product_id))
    return jsonify(rows[0]) if rows else (jsonify(error="product not found"), 404)


def create():
    """Entry point for gunicorn: prepare the database, then serve."""
    init_db()
    return app
