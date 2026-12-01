"""Best-effort sliding-window rate limiter. In-memory per container: it blunts bursts and accidental loops, while the hard limits
(daily quota, budget, concurrency) live in the database. Do not treat it as the only abuse control."""
from __future__ import annotations
import time
from collections import defaultdict, deque

class RateLimiter:
    def __init__(self, max_calls: int, window_s: float, clock=time.monotonic):
        self.max, self.window, self.clock = max_calls, window_s, clock
        self.hits: dict[str, deque[float]] = defaultdict(deque)
    def allow(self, key: str) -> bool:
        now = self.clock(); q = self.hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.max:
            return False
        q.append(now)
        if len(self.hits) > 10_000:                       # bound memory under a key-flooding attack
            for k in [k for k, v in self.hits.items() if not v or now - v[-1] > self.window][:5000]:
                self.hits.pop(k, None)
        return True
