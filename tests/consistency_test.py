"""Cache consistency experiments for Lab 2.

Talks to the front-end (and to one catalog replica, to simulate new stock and
price changes). Run from the repository root:

    python3 tests/consistency_test.py

Environment variables (all optional):
    FRONTEND_URL  default http://localhost:5000
    CATALOG_URL   default http://localhost:5001   (a catalog replica)
    ITEM_ID       default 1                        (book used in the tests)
    ROUNDS        default 10                       (repetitions of test 3)
    SAMPLES       default 30                       (measurements in test 4)

The tests change stock, orders and one price: restore the CSV files with
"git restore" afterwards.
"""
import os
import statistics
import sys
import time

import requests

FRONTEND = os.environ.get("FRONTEND_URL", "http://localhost:5000").rstrip("/")
CATALOG = os.environ.get("CATALOG_URL", "http://localhost:5001").rstrip("/")
ITEM = int(os.environ.get("ITEM_ID", 1))
ROUNDS = int(os.environ.get("ROUNDS", 10))
SAMPLES = int(os.environ.get("SAMPLES", 30))

failures = 0


def check(name, condition, detail=""):
    """Print PASS or FAIL for one expectation."""
    global failures
    print(f"  [{'PASS' if condition else 'FAIL'}] {name} {detail}")
    if not condition:
        failures += 1


def timed(method, url, **kwargs):
    """Send a request and return (response, elapsed milliseconds)."""
    start = time.perf_counter()
    resp = requests.request(method, url, timeout=10, **kwargs)
    return resp, (time.perf_counter() - start) * 1000


def info():
    """GET /info through the front-end. Returns (data, X-Cache header, ms)."""
    resp, ms = timed("GET", f"{FRONTEND}/info/{ITEM}")
    return resp.json(), resp.headers.get("X-Cache"), ms


def invalidate():
    """Empty the cache entry of the test book."""
    return timed("POST", f"{FRONTEND}/invalidate/{ITEM}")


def update_catalog(**body):
    """Send an update (new stock, new price) straight to a catalog replica."""
    resp = requests.put(f"{CATALOG}/update/{ITEM}", json=body, timeout=10)
    return resp


def test_purchase_invalidates():
    print("Test 1: a purchase invalidates the cached entry")
    invalidate()
    data, cache, ms = info()
    quantity = data["quantity"]
    check("first info is a MISS", cache == "MISS", f"({ms:.1f} ms, quantity {quantity})")
    data, cache, ms = info()
    check("second info is a HIT with the same data",
          cache == "HIT" and data["quantity"] == quantity, f"({ms:.1f} ms)")
    if quantity < 1:
        print("  the book is out of stock, skipping the purchase")
        return
    buy, _ = timed("POST", f"{FRONTEND}/purchase/{ITEM}")
    check("purchase succeeds", buy.status_code == 200, f"(order {buy.json().get('order_id')})")
    data, cache, ms = info()
    check("info after the purchase is a MISS", cache == "MISS", f"({ms:.1f} ms)")
    check("it shows the new quantity", data["quantity"] == quantity - 1,
          f"({quantity} -> {data['quantity']})")
    data, cache, _ = info()
    check("the next info is a HIT with the new quantity",
          cache == "HIT" and data["quantity"] == quantity - 1)


def test_catalog_update_invalidates():
    print("Test 2: a catalog update (new stock, new price) invalidates the cache")
    info()
    data, cache, _ = info()
    check("the book is cached before the update", cache == "HIT")
    quantity, price = data["quantity"], data["price"]

    resp = update_catalog(quantity_change=5)
    check("new stock accepted by the catalog", resp.status_code == 200)
    data, cache, _ = info()
    check("info after new stock is a MISS", cache == "MISS")
    check("it shows the new stock", data["quantity"] == quantity + 5,
          f"({quantity} -> {data['quantity']})")

    info()
    resp = update_catalog(price=price + 1)
    check("price change accepted by the catalog", resp.status_code == 200)
    data, cache, _ = info()
    check("info after a price change is a MISS", cache == "MISS")
    check("it shows the new price", data["price"] == price + 1,
          f"({price} -> {data['price']})")

    update_catalog(quantity_change=-5)          # put the data back
    update_catalog(price=price)
    data, _, _ = info()
    check("data restored", data["quantity"] == quantity and data["price"] == price)


def test_repeated_rounds():
    print(f"Test 3: {ROUNDS} rounds of read, read, buy, read (never a stale answer)")
    update_catalog(quantity_change=ROUNDS)      # enough stock for every round
    stale = 0
    for _ in range(ROUNDS):
        info()
        data, _, _ = info()                     # the entry is cached now
        before = data["quantity"]
        buy, _ = timed("POST", f"{FRONTEND}/purchase/{ITEM}")
        data, cache, _ = info()
        if buy.status_code != 200 or cache != "MISS" or data["quantity"] != before - 1:
            stale += 1
    check(f"{ROUNDS} rounds without a stale or cached answer after a purchase",
          stale == 0, f"({stale} problems)")


def test_latency():
    print(f"Test 4: latency over {SAMPLES} samples (milliseconds)")
    miss_ms, hit_ms, inval_ms = [], [], []
    for _ in range(SAMPLES):
        _, ms = invalidate()
        inval_ms.append(ms)
        _, cache, ms = info()
        if cache == "MISS":
            miss_ms.append(ms)
        _, cache, ms = info()
        if cache == "HIT":
            hit_ms.append(ms)
    rows = [("cache hit", hit_ms),
            ("cache miss (after invalidation)", miss_ms),
            ("invalidate request (front-end round trip)", inval_ms)]
    print(f"  {'measurement':<44}{'n':>4}{'mean':>9}{'median':>9}{'min':>9}{'max':>9}")
    for name, values in rows:
        if values:
            print(f"  {name:<44}{len(values):>4}{statistics.mean(values):>9.2f}"
                  f"{statistics.median(values):>9.2f}{min(values):>9.2f}{max(values):>9.2f}")
    if hit_ms and miss_ms:
        extra = statistics.mean(miss_ms) - statistics.mean(hit_ms)
        print(f"  a miss costs {extra:.2f} ms more than a hit on average")


if __name__ == "__main__":
    print(f"front-end {FRONTEND}, catalog replica {CATALOG}, book {ITEM}\n")
    try:
        test_purchase_invalidates()
        print()
        test_catalog_update_invalidates()
        print()
        test_repeated_rounds()
        print()
        test_latency()
    except requests.exceptions.RequestException as error:
        print(f"\nCannot reach a service: {error}")
        sys.exit(2)
    print(f"\n{'ALL CHECKS PASSED' if failures == 0 else str(failures) + ' CHECK(S) FAILED'}")
    sys.exit(1 if failures else 0)
