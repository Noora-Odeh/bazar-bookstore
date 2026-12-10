"""Quick checks for the front-end cache. Run: python3 test_cache.py"""
from cache import LRUCache


def test_miss_then_hit():
    c = LRUCache(3)
    value, epoch = c.get(1)
    assert value is None                       # first lookup is a miss
    assert c.put(1, {"title": "A"}, epoch)
    assert c.get(1)[0] == {"title": "A"}       # second lookup is a hit
    assert c.stats()["hits"] == 1 and c.stats()["misses"] == 1


def test_lru_eviction():
    c = LRUCache(2)
    for k in (1, 2):
        c.put(k, k, c.get(k)[1])
    c.get(1)                                   # 1 becomes most recently used
    c.put(3, 3, c.get(3)[1])                   # evicts 2, the least recent
    assert c.get(2)[0] is None
    assert c.get(1)[0] == 1 and c.get(3)[0] == 3


def test_invalidate_removes_entry():
    c = LRUCache(3)
    c.put(1, "old", c.get(1)[1])
    assert c.invalidate(1) is True
    assert c.get(1)[0] is None
    assert c.invalidate(99) is False           # nothing cached for that key


def test_stale_put_is_refused():
    c = LRUCache(3)
    _, epoch = c.get(1)                        # miss, we start fetching
    c.invalidate(1)                            # invalidation arrives meanwhile
    assert c.put(1, "stale", epoch) is False   # the old answer is not cached
    assert c.get(1)[0] is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok  ", name)
    print("all cache tests passed")
