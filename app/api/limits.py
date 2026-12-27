import threading
import time
from collections import deque


class RateLimit:
    """At most `limit` events per `seconds` for each key."""

    def __init__(self, limit: int, seconds: float = 60, clock=time.monotonic):
        self.limit, self.seconds, self._clock = limit, seconds, clock
        self._events: dict[str, deque] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = self._clock()
        with self._lock:
            if len(self._events) > 5000:
                self._events = {k: v for k, v in self._events.items() if v and now - v[-1] < self.seconds}
            events = self._events.setdefault(key, deque())
            while events and now - events[0] >= self.seconds:
                events.popleft()
            if len(events) >= self.limit:
                return False
            events.append(now)
            return True
