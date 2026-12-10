"""Round-robin load balancer for the front-end (Lab 2)."""
import threading


class RoundRobin:
    """Hands out the replica URLs in rotation, one rotation step per request."""

    def __init__(self, urls):
        if not urls:
            raise ValueError("at least one replica URL is required")
        self.urls = list(urls)
        self.index = 0
        self.lock = threading.Lock()

    def order(self):
        """Return all replicas, starting with the next one in the rotation.

        The first entry is the replica to use; the rest are the fallbacks to
        try, in order, if that replica cannot be reached.
        """
        with self.lock:
            start = self.index
            self.index = (self.index + 1) % len(self.urls)
        return self.urls[start:] + self.urls[:start]
