"""Measure response times of the Bazar.com front-end (Lab 2).

Run it once with the cache enabled and once with it disabled:

    python measurements/measure.py cache-on
    python measurements/measure.py cache-off

Each run saves its raw latencies to docs/measurements/results-<label>.json.
report.py turns those files into a table and plots.
"""
import json
import os
import statistics
import sys
import time

import requests

FRONTEND = os.environ.get("FRONTEND_URL", "http://localhost:5000")
CATALOG_PRIMARY = os.environ.get("CATALOG_PRIMARY_URL", "http://localhost:5001")
BOOK_IDS = range(1, 8)          # the seven books in the catalog
QUERY_REQUESTS = 140            # 20 rounds over the 7 books
BUY_REQUESTS = 30
CONSISTENCY_ROUNDS = 20
CONSISTENCY_BOOK = 2
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "docs", "measurements")


def timed(method, url):
    """Send one request and return (latency in ms, response)."""
    start = time.perf_counter()
    resp = requests.request(method, url, timeout=10)
    return (time.perf_counter() - start) * 1000, resp


def restock():
    """Add stock to every book on the primary so the buy tests never run out."""
    for book_id in BOOK_IDS:
        requests.put(f"{CATALOG_PRIMARY}/update/{book_id}",
                     json={"quantity_change": 100}, timeout=10).raise_for_status()


def measure_queries():
    """GET /info for every book, many times. With the cache on, most are hits."""
    latencies, hits = [], 0
    for i in range(QUERY_REQUESTS):
        book_id = BOOK_IDS[i % len(BOOK_IDS)]
        ms, resp = timed("GET", f"{FRONTEND}/info/{book_id}")
        resp.raise_for_status()
        latencies.append(ms)
        hits += resp.headers.get("X-Cache") == "HIT"
    return latencies, hits


def measure_buys():
    """POST /purchase spread over all books."""
    latencies = []
    for i in range(BUY_REQUESTS):
        book_id = BOOK_IDS[i % len(BOOK_IDS)]
        ms, resp = timed("POST", f"{FRONTEND}/purchase/{book_id}")
        resp.raise_for_status()
        latencies.append(ms)
    return latencies


def measure_consistency():
    """Fill the cache, buy (which invalidates), then read again.

    For each round we record:
      hit        - a read served from the cache
      buy        - a purchase, including the invalidation the catalog sends
      miss_after - the first read after the purchase (must be a MISS)
      invalidate - the cost of one POST /invalidate call on its own
    and we check that the read after the purchase shows the new quantity.
    """
    result = {"hit": [], "buy": [], "miss_after": [], "invalidate": [],
              "stale_reads": 0, "correct_misses": 0}
    url = f"{FRONTEND}/info/{CONSISTENCY_BOOK}"
    for _ in range(CONSISTENCY_ROUNDS):
        requests.get(url, timeout=10)                       # make sure it is cached
        ms, resp = timed("GET", url)
        result["hit"].append(ms)
        before = resp.json()["quantity"]

        ms, resp = timed("POST", f"{FRONTEND}/purchase/{CONSISTENCY_BOOK}")
        resp.raise_for_status()
        result["buy"].append(ms)

        ms, resp = timed("GET", url)
        result["miss_after"].append(ms)
        if resp.headers.get("X-Cache") == "MISS":
            result["correct_misses"] += 1
        if resp.json()["quantity"] != before - 1:
            result["stale_reads"] += 1                      # would mean the cache kept an old value

        ms, _ = timed("POST", f"{FRONTEND}/invalidate/{CONSISTENCY_BOOK}")
        result["invalidate"].append(ms)
    return result


def summary(name, values):
    print(f"  {name:<12} avg {statistics.mean(values):7.2f} ms   "
          f"median {statistics.median(values):7.2f} ms   n={len(values)}")


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("cache-on", "cache-off"):
        sys.exit("usage: python measurements/measure.py cache-on|cache-off")
    label = sys.argv[1]

    print(f"Measuring with {label} against {FRONTEND}")
    restock()
    queries, hits = measure_queries()
    buys = measure_buys()
    results = {"label": label, "query": queries, "query_hits": hits, "buy": buys}
    summary("query", queries)
    print(f"  cache hits   {hits}/{len(queries)}")
    summary("buy", buys)

    if label == "cache-on":   # consistency only makes sense when there is a cache
        results["consistency"] = measure_consistency()
        c = results["consistency"]
        for key in ("hit", "buy", "miss_after", "invalidate"):
            summary(key, c[key])
        print(f"  correct misses after a buy: {c['correct_misses']}/{CONSISTENCY_ROUNDS}")
        print(f"  stale reads: {c['stale_reads']}")

    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, f"results-{label}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"Saved {os.path.normpath(path)}")


if __name__ == "__main__":
    main()