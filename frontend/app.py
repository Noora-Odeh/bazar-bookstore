import logging
import os
from urllib.parse import quote

import requests
from flask import Flask, jsonify, request, Response

CATALOG_URL = os.environ.get("CATALOG_URL", "http://localhost:5001")
ORDER_URL = os.environ.get("ORDER_URL", "http://localhost:5002")
PORT = 5000

app = Flask(__name__)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [frontend] %(message)s")
log = logging.getLogger("frontend")


@app.before_request
def log_request():
    log.info("%s %s", request.method, request.path)


@app.route("/search/<topic>", methods=["GET"])
def search(topic):
    try:
        resp = requests.get(f"{CATALOG_URL}/query/subject/{quote(topic)}", timeout=5)
    except requests.exceptions.RequestException as e:
        log.error("cannot reach catalog: %s", e)
        return jsonify({"error": "catalog service unavailable"}), 503
    return jsonify(resp.json()), resp.status_code


@app.route("/info/<int:item_id>", methods=["GET"])
def info(item_id):
    try:
        resp = requests.get(f"{CATALOG_URL}/query/item/{item_id}", timeout=5)
    except requests.exceptions.RequestException as e:
        log.error("cannot reach catalog: %s", e)
        return jsonify({"error": "catalog service unavailable"}), 503
    if resp.status_code != 200:
        return jsonify(resp.json()), resp.status_code
    book = resp.json()
    return jsonify({"title": book["title"],
                    "quantity": book["quantity"],
                    "price": book["price"]})

@app.route("/purchase/<int:item_id>", methods=["POST"])
def purchase(item_id):
    try:
        resp = requests.post(f"{ORDER_URL}/purchase/{item_id}", timeout=10)
    except requests.exceptions.RequestException as e:
        log.error("cannot reach order service: %s", e)
        return jsonify({"error": "order service unavailable"}), 503
    return Response(resp.content, status=resp.status_code,
                    content_type=resp.headers.get("Content-Type", "application/json"))

if __name__ == "__main__":
    log.info("Front-end starting on port %s, catalog at %s", PORT, CATALOG_URL)
    app.run(host="0.0.0.0", port=PORT, threaded=True)