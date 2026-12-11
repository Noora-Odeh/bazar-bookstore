import csv
from datetime import datetime
import logging
import os
import threading

import requests
from flask import Flask, jsonify, request

# The catalog PRIMARY. Stock checks and stock changes both go to the primary,
# so a purchase never works with a stale copy read from the backup replica.
CATALOG_PRIMARY_URL = (os.environ.get("CATALOG_PRIMARY_URL")
                       or os.environ.get("CATALOG_URL", "http://localhost:5001")).rstrip("/")

# Replication settings (Lab 2). Without PEER_URL the service works alone.
REPLICA_ID = os.environ.get("REPLICA_ID", "1")
PEER_URL = os.environ.get("PEER_URL", "").rstrip("/")

PORT = int(os.environ.get("PORT", 5002))
ORDERS_FILE = (os.environ.get("DATA_FILE")
               or os.path.join(os.path.dirname(__file__), "orders.csv"))
ORDER_FIELDS = ["order_id", "book_id", "timestamp"]

app = Flask(__name__)

logging.basicConfig(level=logging.INFO,
                    format=f"%(asctime)s [order {REPLICA_ID}] %(message)s")
log = logging.getLogger("order")

# One thread at a time may read or write the orders file
orders_lock = threading.Lock()


def ensure_file():
    """Create the orders file with its header line if it does not exist."""
    if not os.path.exists(ORDERS_FILE):
        with open(ORDERS_FILE, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(ORDER_FIELDS)


def save_order(book_id):
    """Append a new order to our file. Returns (order_id, timestamp).

    Order ids look like "<replica>-<number>", for example "1-7". Each replica
    numbers only its own orders, so two replicas never create the same id.
    """
    with orders_lock:
        ensure_file()
        last_number = 0
        with open(ORDERS_FILE, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                replica, _, number = row["order_id"].partition("-")
                # rows copied from the peer carry the peer's number: skip them
                if replica == REPLICA_ID and number.isdigit():
                    last_number = max(last_number, int(number))
        order_id = f"{REPLICA_ID}-{last_number + 1}"
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(ORDERS_FILE, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([order_id, book_id, timestamp])
        return order_id, timestamp


def replicate_to_peer(order_id, book_id, timestamp):
    """Send a saved order to the other order replica (best effort).

    Called AFTER the local lock is released: the peer takes its own lock to
    store the row, and holding ours meanwhile could deadlock two replicas
    that replicate to each other at the same moment.
    """
    if not PEER_URL:
        return
    try:
        resp = requests.post(f"{PEER_URL}/internal/replicate_order",
                             json={"order_id": order_id, "book_id": book_id,
                                   "timestamp": timestamp}, timeout=3)
        log.info("order %s replicated to %s (%s)", order_id, PEER_URL, resp.status_code)
    except requests.exceptions.RequestException as e:
        # The purchase itself succeeded; the peer will miss this order.
        log.warning("could not replicate order %s to %s: %s", order_id, PEER_URL, e)


@app.before_request
def log_request():
    log.info("%s %s", request.method, request.path)


@app.route("/purchase/<int:item_id>", methods=["POST"])
def purchase(item_id):
    try:
        resp = requests.get(f"{CATALOG_PRIMARY_URL}/query/item/{item_id}", timeout=5)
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

        upd = requests.put(f"{CATALOG_PRIMARY_URL}/update/{item_id}",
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

    order_id, timestamp = save_order(item_id)
    print(f"bought book {book['title']}", flush=True)
    replicate_to_peer(order_id, item_id, timestamp)
    return jsonify({"message": f"bought book {book['title']}",
                    "order_id": order_id}), 200


@app.route("/internal/replicate_order", methods=["POST"])
def replicate_order():
    """Store an order that the peer replica has already saved.

    Never forwards the order again (no replication loop), and ignores an
    order id it already has, so a repeated request does no harm.
    """
    data = request.get_json(silent=True) or {}
    try:
        order_id = str(data["order_id"])
        book_id = int(data["book_id"])
        timestamp = str(data["timestamp"])
    except (KeyError, ValueError, TypeError):
        return jsonify({"error": "invalid replication request"}), 400

    with orders_lock:
        ensure_file()
        with open(ORDERS_FILE, newline="", encoding="utf-8") as f:
            if any(row["order_id"] == order_id for row in csv.DictReader(f)):
                return jsonify({"replicated": False, "reason": "already stored"}), 200
        with open(ORDERS_FILE, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([order_id, book_id, timestamp])
    log.info("stored order %s copied from the peer replica", order_id)
    return jsonify({"replicated": True})


if __name__ == "__main__":
    log.info("Order replica %s starting on port %s, catalog primary %s, peer %s, file %s",
             REPLICA_ID, PORT, CATALOG_PRIMARY_URL, PEER_URL or "none", ORDERS_FILE)
    app.run(host="0.0.0.0", port=PORT, threaded=True)
