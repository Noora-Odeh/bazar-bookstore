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


if __name__ == "__main__":
    books = read_catalog()
    books[0]["quantity"] = 99
    write_catalog(books)
    print(read_catalog()[0])
