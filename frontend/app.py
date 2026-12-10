import logging
import os
from urllib.parse import quote

import requests
from flask import Flask, jsonify, request, Response

from balancer import RoundRobin
from cache import LRUCache


def parse_urls(plural, singular, default):
    """Read a comma-separated list of replica URLs from the environment.

    Falls back to the single-URL variable of Lab 1, so nothing changes when
    only CATALOG_URL / ORDER_URL are set.
    """
    raw = os.environ.get(plural) or os.environ.get(singular, default)
    return [u.strip().rstrip("/") for u in raw.split(",") if u.strip()]


catalogs = RoundRobin(parse_urls("CATALOG_URLS", "CATALOG_URL", "http://localhost:5001"))
orders = RoundRobin(parse_urls("ORDER_URLS", "ORDER_URL", "http://localhost:5002"))

PORT = int(os.environ.get("PORT", 5000))

# Cache settings (Lab 2). CACHE_ENABLED=false lets us measure without the cache.
CACHE_ENABLED = os.environ.get("CACHE_ENABLED", "true").lower() == "true"
CACHE_SIZE = int(os.environ.get("CACHE_SIZE", 100))
cache = LRUCache(CACHE_SIZE)

app = Flask(__name__)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [frontend] %(message)s")
log = logging.getLogger("frontend")


@app.before_request
def log_request():
    log.info("%s %s", request.method, request.path)


def cached_json(data, status, x_cache):
    """Build a JSON response that tells the client whether the cache was used."""
    response = jsonify(data)
    response.status_code = status
    response.headers["X-Cache"] = x_cache
    return response


def forward(balancer, method, path, retry_on, **kwargs):
    last_error = None
    for base in balancer.order():
        try:
            resp = requests.request(method, base + path, **kwargs)
            log.info("%s %s -> %s (%s)", method, path, base, resp.status_code)
            return resp
        except retry_on as e:
            log.warning("replica %s failed: %s", base, e)
            last_error = e
    raise last_error


@app.route("/search/<topic>", methods=["GET"])
def search(topic):
    key = "search:" + topic.lower()
    epoch = 0
    if CACHE_ENABLED:
        cached, epoch = cache.get(key)
        if cached is not None:          # an empty list [] is a valid cached answer
            log.info("cache HIT %s", key)
            return cached_json(cached, 200, "HIT")
    try:
        resp = forward(catalogs, "GET", f"/query/subject/{quote(topic)}",
                       requests.exceptions.RequestException, timeout=5)
    except requests.exceptions.RequestException as e:
        log.error("cannot reach catalog: %s", e)
        return jsonify({"error": "catalog service unavailable"}), 503
    data = resp.json()
    if CACHE_ENABLED and resp.status_code == 200:
        cache.put(key, data, epoch)      # only successful answers are cached
    log.info("cache MISS %s", key)
    return cached_json(data, resp.status_code, "MISS")


@app.route("/info/<int:item_id>", methods=["GET"])
def info(item_id):
    epoch = 0
    if CACHE_ENABLED:
        cached, epoch = cache.get(item_id)
        if cached is not None:
            log.info("cache HIT info %s", item_id)
            return cached_json(cached, 200, "HIT")
    try:
        resp = forward(catalogs, "GET", f"/query/item/{item_id}",
                       requests.exceptions.RequestException, timeout=5)
    except requests.exceptions.RequestException as e:
        log.error("cannot reach catalog: %s", e)
        return jsonify({"error": "catalog service unavailable"}), 503
    if resp.status_code != 200:
        return jsonify(resp.json()), resp.status_code
    book = resp.json()
    result = {"title": book["title"],
              "quantity": book["quantity"],
              "price": book["price"]}
    if CACHE_ENABLED:
        # epoch was read before the catalog call: if an invalidation arrived
        # meanwhile, put() refuses to store this (possibly stale) answer
        cache.put(item_id, result, epoch)
    log.info("cache MISS info %s", item_id)
    return cached_json(result, 200, "MISS")


@app.route("/invalidate/<int:item_id>", methods=["POST"])
def invalidate(item_id):
    removed = cache.invalidate(item_id)
    log.info("cache INVALIDATE item %s (was cached: %s)", item_id, removed)
    return jsonify({"invalidated": removed})


@app.route("/cache/stats", methods=["GET"])
def cache_stats():
    """Hit/miss counters, used by the experiments."""
    stats = cache.stats()
    stats["enabled"] = CACHE_ENABLED
    return jsonify(stats)


@app.route("/purchase/<int:item_id>", methods=["POST"])
def purchase(item_id):
    try:
        # Retry on another order replica only if we could not even connect:
        # after a read timeout the first replica may already have made the purchase
        resp = forward(orders, "POST", f"/purchase/{item_id}",
                       requests.exceptions.ConnectionError, timeout=10)
    except requests.exceptions.RequestException as e:
        log.error("cannot reach order service: %s", e)
        return jsonify({"error": "order service unavailable"}), 503
    return Response(resp.content, status=resp.status_code,
                    content_type=resp.headers.get("Content-Type", "application/json"))


if __name__ == "__main__":
    log.info("Front-end starting on port %s, catalog replicas %s, order replicas %s, cache %s (size %s)",
             PORT, catalogs.urls, orders.urls, "on" if CACHE_ENABLED else "off", CACHE_SIZE)
    app.run(host="0.0.0.0", port=PORT, threaded=True)
