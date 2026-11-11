import logging
import os

import requests
from flask import Flask, jsonify, request

CATALOG_URL = os.environ.get("CATALOG_URL", "http://localhost:5001")
PORT = 5002

app = Flask(__name__)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [order] %(message)s")
log = logging.getLogger("order")


@app.before_request
def log_request():
    log.info("%s %s", request.method, request.path)


@app.route("/purchase/<int:item_id>", methods=["POST"])
def purchase(item_id):
    resp = requests.get(f"{CATALOG_URL}/query/item/{item_id}", timeout=5)
    if resp.status_code == 404:
        return jsonify({"error": "item not found"}), 404
    book = resp.json()

    if book["quantity"] <= 0:
        return jsonify({"error": "out of stock"}), 400

    upd = requests.put(f"{CATALOG_URL}/update/{item_id}",
                       json={"quantity_change": -1}, timeout=5)
    if upd.status_code == 400:
        return jsonify({"error": "out of stock"}), 400
    if upd.status_code == 404:
        return jsonify({"error": "item not found"}), 404

    return jsonify({"message": f"bought book {book['title']}", "order_id": 0}), 200


if __name__ == "__main__":
    log.info("Order service starting on port %s, catalog at %s", PORT, CATALOG_URL)
    app.run(host="0.0.0.0", port=PORT, threaded=True)