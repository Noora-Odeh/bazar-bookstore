import csv
from datetime import datetime
import logging
import os
import threading

import requests
from flask import Flask, jsonify, request

CATALOG_URL = os.environ.get("CATALOG_URL", "http://localhost:5001")
PORT = 5002

app = Flask(__name__)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [order] %(message)s")
log = logging.getLogger("order")

ORDERS_FILE = os.path.join(os.path.dirname(__file__), "orders.csv")
ORDER_FIELDS = ["order_id", "book_id", "timestamp"]

orders_lock = threading.Lock()


def save_order(book_id):
    with orders_lock:
        if not os.path.exists(ORDERS_FILE):
            with open(ORDERS_FILE, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(ORDER_FIELDS)

        last_id = 0
        with open(ORDERS_FILE, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                last_id = max(last_id, int(row["order_id"]))
        order_id = last_id + 1

        with open(ORDERS_FILE, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(
                [order_id, book_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
        return order_id

@app.before_request
def log_request():
    log.info("%s %s", request.method, request.path)


@app.route("/purchase/<int:item_id>", methods=["POST"])
def purchase(item_id):
    try:
        resp = requests.get(f"{CATALOG_URL}/query/item/{item_id}", timeout=5)
        if resp.status_code == 404:
            log.info("purchase failed: item %s not found", item_id)
            return jsonify({"error": "item not found"}), 404
        if resp.status_code != 200:
            log.error("catalog answered %s on query", resp.status_code)
            return jsonify({"error": "catalog service error"}), 503
        book = resp.json()

        if book["quantity"] <= 0:
            log.info("purchase failed: '%s' is out of stock", book["title"])
            return jsonify({"error": "out of stock"}), 400

        upd = requests.put(f"{CATALOG_URL}/update/{item_id}",
                           json={"quantity_change": -1}, timeout=5)
        if upd.status_code == 400:
            log.info("purchase failed: '%s' sold out meanwhile", book["title"])
            return jsonify({"error": "out of stock"}), 400
        if upd.status_code == 404:
            return jsonify({"error": "item not found"}), 404
        if upd.status_code != 200:
            log.error("catalog answered %s on update", upd.status_code)
            return jsonify({"error": "catalog service error"}), 503

    except requests.exceptions.RequestException as e:
        log.error("cannot reach catalog: %s", e)
        return jsonify({"error": "catalog service unavailable"}), 503

    order_id = save_order(item_id)
    print(f"bought book {book['title']}", flush=True)
    return jsonify({"message": f"bought book {book['title']}",
                    "order_id": order_id}), 200

if __name__ == "__main__":
    log.info("Order service starting on port %s, catalog at %s", PORT, CATALOG_URL)
    app.run(host="0.0.0.0", port=PORT, threaded=True)