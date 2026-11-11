import logging
import os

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
    return jsonify({"error": "not implemented"}), 501


if __name__ == "__main__":
    log.info("Order service starting on port %s, catalog at %s", PORT, CATALOG_URL)
    app.run(host="0.0.0.0", port=PORT, threaded=True)