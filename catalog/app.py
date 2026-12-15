import csv
import os
import threading

import requests
from flask import Flask, jsonify, request

app = Flask(__name__)

# ---- Replica settings (each replica runs the same code with different env vars) ----
REPLICA_ID = os.environ.get("REPLICA_ID", "1")
PORT = int(os.environ.get("PORT", "5001"))
# Only the primary has a peer: it forwards every write to the backup.
# The backup has no PEER_URL, so it never forwards anything back.
PEER_URL = os.environ.get("PEER_URL", "")
# Only the backup has a primary: it forwards direct updates there, because
# every write must go through the primary (otherwise the replicas diverge).
PRIMARY_URL = os.environ.get("PRIMARY_URL", "").rstrip("/")
# Front-end to notify before every write (server-push cache invalidation)
FRONTEND_URL = os.environ.get("FRONTEND_URL", "").rstrip("/")
TAG = f"[CATALOG {REPLICA_ID}]"

# Data file of this replica, relative to this script (works from any folder)
CATALOG_FILE = os.path.join(os.path.dirname(__file__),
                            os.environ.get("CATALOG_FILE", "catalog.csv"))
FIELDS = ["id", "title", "topic", "quantity", "price"]

# Only one request at a time may modify the catalog file
lock = threading.Lock()


def read_catalog():
    """Read all books from the CSV file and return them as a list of dicts."""
    books = []
    with open(CATALOG_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # convert the numeric columns from strings to numbers
            row["id"] = int(row["id"])
            row["quantity"] = int(row["quantity"])
            row["price"] = float(row["price"])
            books.append(row)
    return books


def write_catalog(books):
    """Overwrite the CSV file with the given list of books."""
    with open(CATALOG_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()   # writes the first line: id,title,topic,...
        writer.writerows(books)   # writes all the books


def replicate_to_peer(book):
    """Primary only: push the final values of a book to the backup replica.

    Called while the lock is still held, so updates reach the backup
    in the same order they were applied on the primary.
    """
    if not PEER_URL:
        return  # this replica is the backup, nothing to forward
    try:
        resp = requests.put(f"{PEER_URL}/internal/replicate/{book['id']}",
                            json={"quantity": book["quantity"], "price": book["price"]},
                            timeout=3)
        print(f"{TAG} forwarded item '{book['id']}' to peer -> {resp.status_code}", flush=True)
    except requests.exceptions.RequestException as e:
        # the write already happened on the primary; the backup is now behind
        print(f"{TAG} could not forward item '{book['id']}' to peer: {e}", flush=True)


def forward_update_to_primary(item_id, data):
    """Backup only: send a direct update to the primary and relay its answer.

    The primary applies the update, invalidates the cache and replicates the
    final values back to this replica through /internal/replicate.
    """
    try:
        resp = requests.put(f"{PRIMARY_URL}/update/{item_id}", json=data, timeout=5)
    except requests.exceptions.RequestException as e:
        print(f"{TAG} could not forward update of item '{item_id}' to the primary: {e}", flush=True)
        return jsonify({"error": "primary catalog unavailable"}), 503
    print(f"{TAG} forwarded update of item '{item_id}' to the primary -> {resp.status_code}", flush=True)
    return jsonify(resp.json()), resp.status_code


def invalidate_cache(item_id):
    """Ask the front-end to drop this item from its cache.

    Called before writing, so the cache never keeps an old value
    once the new one is on disk.
    """
    if not FRONTEND_URL:
        return  # no front-end configured (e.g. running the catalog alone)
    try:
        resp = requests.post(f"{FRONTEND_URL}/invalidate/{item_id}", timeout=2)
        print(f"{TAG} invalidated item '{item_id}' in front-end cache -> {resp.status_code}", flush=True)
    except requests.exceptions.RequestException as e:
        # do not block the write if the front-end is down; just report it
        print(f"{TAG} could not invalidate item '{item_id}': {e}", flush=True)


@app.route("/query/subject/<topic>", methods=["GET"])
def query_by_subject(topic):
    """Return id and title of every book that belongs to the given topic."""
    # take the lock so we never read the file while update_item rewrites it
    with lock:
        books = read_catalog()
    result = []
    for book in books:
        if book["topic"].lower() == topic.lower():
            result.append({"id": book["id"], "title": book["title"]})
    print(f"{TAG} query by subject '{topic}' -> {len(result)} book(s)", flush=True)
    return jsonify(result)


@app.route("/query/item/<int:item_id>", methods=["GET"])
def query_by_item(item_id):
    """Return all information about the item with the given id."""
    # take the lock so we never read the file while update_item rewrites it
    with lock:
        books = read_catalog()
    for book in books:
        if book["id"] == item_id:
            print(f"{TAG} query by item id '{item_id}' -> found book '{book['title']}'", flush=True)
            return jsonify(book)
    print(f"{TAG} query by item id '{item_id}' -> not found", flush=True)
    return jsonify({"error": "item not found"}), 404


@app.route("/update/<int:item_id>", methods=["PUT"])
def update_item(item_id):
    """Update the price of a book and/or change its stock quantity."""
    data = request.get_json() or {}

    # A backup never writes on its own: it passes the update to the primary.
    # This must happen BEFORE taking our lock: the primary replicates the
    # result back to this replica, and that call needs the lock too.
    if PRIMARY_URL:
        return forward_update_to_primary(item_id, data)

    # read-modify-write must happen as one step,
    # otherwise two purchases could sell the last copy twice
    with lock:
        books = read_catalog()
        for book in books:
            if book["id"] == item_id:
                if "price" in data:
                    old_price = book["price"]
                    book["price"] = float(data["price"])
                    print(f"{TAG} item '{item_id}' price {old_price} -> {book['price']}", flush=True)

                if "quantity_change" in data:
                    new_quantity = book["quantity"] + int(data["quantity_change"])
                    if new_quantity < 0:
                        print(f"{TAG} item '{item_id}' update rejected: out of stock", flush=True)
                        return jsonify({"error": "out of stock"}), 400
                    old_quantity = book["quantity"]
                    book["quantity"] = new_quantity
                    print(f"{TAG} item '{item_id}' quantity {old_quantity} -> {new_quantity}", flush=True)

                invalidate_cache(item_id)   # server push: before the write
                write_catalog(books)
                replicate_to_peer(book)   # primary only; keeps the backup in sync
                return jsonify(book)

    print(f"{TAG} update item '{item_id}' -> not found", flush=True)
    return jsonify({"error": "item not found"}), 404


@app.route("/internal/replicate/<int:item_id>", methods=["PUT"])
def replicate_item(item_id):
    """Apply the final values sent by the primary replica.

    Called only by the primary. The values are absolute (not a delta),
    so applying the same message twice gives the same result.
    This endpoint never forwards anything, which prevents loops.
    """
    data = request.get_json() or {}

    with lock:
        books = read_catalog()
        for book in books:
            if book["id"] == item_id:
                if "quantity" in data:
                    book["quantity"] = int(data["quantity"])
                if "price" in data:
                    book["price"] = float(data["price"])
                invalidate_cache(item_id)   # the front-end may have cached the old value from this replica
                write_catalog(books)
                print(f"{TAG} replicated item '{item_id}' -> "
                      f"qty={book['quantity']}, price={book['price']}", flush=True)
                return jsonify(book)

    print(f"{TAG} replicate item '{item_id}' -> not found", flush=True)
    return jsonify({"error": "item not found"}), 404


if __name__ == "__main__":
    role = "primary" if PEER_URL else "backup"
    print(f"{TAG} starting as {role} on port {PORT}, data file {CATALOG_FILE}", flush=True)
    # 0.0.0.0 so the service is reachable from other containers
    app.run(host="0.0.0.0", port=PORT, threaded=True)