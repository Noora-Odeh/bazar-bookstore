import csv
import os
import threading

from flask import Flask, jsonify, request

app = Flask(__name__)

# Path of the CSV file, relative to this script (works from any folder)
CATALOG_FILE = os.path.join(os.path.dirname(__file__), "catalog.csv")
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
    print(f"[CATALOG] query by subject '{topic}' -> {len(result)} book(s)", flush=True)
    return jsonify(result)


@app.route("/query/item/<int:item_id>", methods=["GET"])
def query_by_item(item_id):
    """Return all information about the item with the given id."""
    # take the lock so we never read the file while update_item rewrites it
    with lock:
        books = read_catalog()
    for book in books:
        if book["id"] == item_id:
            print(f"[CATALOG] query by item id '{item_id}' -> found book '{book['title']}'", flush=True)
            return jsonify(book)
    print(f"[CATALOG] query by item id '{item_id}' -> not found", flush=True)
    return jsonify({"error": "item not found"}), 404

@app.route("/update/<int:item_id>", methods=["PUT"])
def update_item(item_id):
    """Update the price of a book and/or change its stock quantity."""
    data = request.get_json() or {}

    # read-modify-write must happen as one step,
    # otherwise two purchases could sell the last copy twice
    with lock:
        books = read_catalog()
        for book in books:
            if book["id"] == item_id:
                if "price" in data:
                    old_price = book["price"]
                    book["price"] = float(data["price"])
                    print(f"[CATALOG] item '{item_id}' price {old_price} -> {book['price']}", flush=True)

                if "quantity_change" in data:
                    new_quantity = book["quantity"] + int(data["quantity_change"])
                    if new_quantity < 0:
                        print(f"[CATALOG] item '{item_id}' update rejected: out of stock", flush=True)
                        return jsonify({"error": "out of stock"}), 400
                    old_quantity = book["quantity"]
                    book["quantity"] = new_quantity
                    print(f"[CATALOG] item '{item_id}' quantity {old_quantity} -> {new_quantity}", flush=True)

                write_catalog(books)
                return jsonify(book)

    print(f"[CATALOG] update item '{item_id}' -> not found", flush=True)
    return jsonify({"error": "item not found"}), 404


if __name__ == "__main__":
    # 0.0.0.0 so the service is reachable from other containers later
    app.run(host="0.0.0.0", port=5001, threaded=True)