"""In-memory LRU cache for the front-end (Lab 2).

Stores the result of catalog lookups. Besides plain LRU eviction it keeps an
"epoch" counter per key that grows on every invalidation. A thread that
missed the cache reads the epoch BEFORE asking the catalog and hands it back
to put(); if an invalidation arrived in the meantime the stale value is
dropped instead of being cached.
"""
import threading
from collections import OrderedDict


class LRUCache:
    def __init__(self, capacity=100):
        self.capacity = capacity
        self.data = OrderedDict()   # key -> value, most recently used last
        self.epochs = {}            # key -> number of invalidations seen
        self.lock = threading.Lock()
        self.hits = 0
        self.misses = 0
        self.invalidations = 0

    def get(self, key):
        """Return (value, epoch). value is None on a miss."""
        with self.lock:
            epoch = self.epochs.get(key, 0)
            if key in self.data:
                self.data.move_to_end(key)      # now the most recently used
                self.hits += 1
                return self.data[key], epoch
            self.misses += 1
            return None, epoch

    def put(self, key, value, epoch):
        """Cache value unless the key was invalidated since epoch was read."""
        with self.lock:
            if self.epochs.get(key, 0) != epoch:
                return False                    # stale answer, do not cache
            self.data[key] = value
            self.data.move_to_end(key)
            if len(self.data) > self.capacity:
                self.data.popitem(last=False)   # evict the least recently used
            return True

    def invalidate(self, key):
        """Remove key from the cache. Returns True if it was cached."""
        with self.lock:
            self.epochs[key] = self.epochs.get(key, 0) + 1
            self.invalidations += 1
            return self.data.pop(key, None) is not None

    def stats(self):
        with self.lock:
            return {"size": len(self.data), "capacity": self.capacity,
                    "hits": self.hits, "misses": self.misses,
                    "invalidations": self.invalidations}
