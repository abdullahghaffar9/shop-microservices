"""Order service: places orders, reserving stock through the product service."""
import os

import requests
from flask import Flask, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

PRODUCT_URL = os.getenv("PRODUCT_SERVICE_URL", "http://product-service:5000")

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="endpoint")
metrics.info("app_info", "Application info", service="order-service",
             version=os.getenv("APP_VERSION", "dev"))

pool = ConnectionPool(os.getenv("DATABASE_URL", ""), min_size=1, max_size=5,
                      open=False, kwargs={"row_factory": dict_row})


def init_db():
    pool.open(wait=True, timeout=60)
    with pool.connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(2)")
        conn.execute("""CREATE TABLE IF NOT EXISTS orders (
            id SERIAL PRIMARY KEY, product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL, quantity INTEGER NOT NULL,
            total INTEGER NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now())""")


def query(sql, params=()):
    with pool.connection() as conn:
        return conn.execute(sql, params).fetchall()


def call_products(product_id, action, quantity):
    return requests.post(f"{PRODUCT_URL}/products/{product_id}/{action}",
                         json={"quantity": quantity}, timeout=5)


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


@app.get("/orders")
def list_orders():
    return jsonify(query("SELECT id, product_name, quantity, total FROM orders "
                         "ORDER BY id DESC LIMIT 20"))


@app.post("/orders")
def create_order():
    body = request.get_json(silent=True) or {}
    product_id, quantity = body.get("product_id"), body.get("quantity")
    if type(product_id) is not int or type(quantity) is not int:
        return jsonify(error="product_id and quantity must be whole numbers"), 400
    try:
        reserved = call_products(product_id, "reserve", quantity)
    except requests.RequestException:
        app.logger.exception("product service not reachable")
        return jsonify(error="product service unavailable"), 503
    if reserved.status_code in (400, 404, 409):
        return jsonify(reserved.json()), reserved.status_code
    if not reserved.ok:
        return jsonify(error="product service unavailable"), 503

    product = reserved.json()
    try:
        rows = query("INSERT INTO orders (product_id, product_name, quantity, total) "
                     "VALUES (%s, %s, %s, %s) RETURNING id, product_name, quantity, total",
                     (product_id, product["name"], quantity, product["price"] * quantity))
    except Exception:
        app.logger.exception("could not save order, returning the reserved stock")
        call_products(product_id, "release", quantity)
        return jsonify(error="could not save order"), 500
    return jsonify(rows[0]), 201


def create():
    """Entry point for gunicorn: prepare the database, then serve."""
    init_db()
    return app
