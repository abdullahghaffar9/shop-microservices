"""Frontend: the web pages. Holds no data; talks to the other two services."""
import os

import requests
from flask import Flask, jsonify, redirect, render_template, request, url_for
from prometheus_flask_exporter import PrometheusMetrics

PRODUCT_URL = os.getenv("PRODUCT_SERVICE_URL", "http://product-service:5000")
ORDER_URL = os.getenv("ORDER_SERVICE_URL", "http://order-service:5000")
VERSION = os.getenv("APP_VERSION", "dev")

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="endpoint")
metrics.info("app_info", "Application info", service="frontend", version=VERSION)


@app.context_processor
def page_info():
    return {"version": VERSION, "pod": os.getenv("HOSTNAME", "local")}


@app.errorhandler(requests.RequestException)
def backend_down(error):
    app.logger.error("backend call failed: %s", error)
    return render_template("message.html", title="Service unavailable",
                           text="Please try again in a moment.", kind="error"), 503


def fetch(url):
    response = requests.get(url, timeout=5)
    response.raise_for_status()
    return response.json()


@app.get("/healthz")
@metrics.do_not_track()
def healthz():
    return jsonify(status="ok", version=VERSION)


@app.get("/")
def index():
    return render_template("index.html", products=fetch(f"{PRODUCT_URL}/products"))


@app.get("/orders")
def orders():
    return render_template("orders.html", orders=fetch(f"{ORDER_URL}/orders"),
                           placed=request.args.get("placed"))


@app.post("/buy")
def buy():
    try:
        order = {"product_id": int(request.form["product_id"]),
                 "quantity": int(request.form["quantity"])}
    except (KeyError, ValueError):
        return render_template("message.html", title="Order not placed", kind="error",
                               text="quantity must be a whole number"), 400
    response = requests.post(f"{ORDER_URL}/orders", json=order, timeout=10)
    if response.status_code == 201:
        return redirect(url_for("orders", placed=response.json()["id"]), code=303)
    if response.status_code in (400, 404, 409):
        return render_template("message.html", title="Order not placed", kind="error",
                               text=response.json()["error"]), response.status_code
    raise requests.HTTPError(f"order service returned {response.status_code}")
