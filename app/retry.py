import heapq
import itertools
import time

class RetryQueue:
    """A small min-heap that returns events in their next-attempt order."""
    def __init__(self):
        self._heap = []
        self._counter = itertools.count()

    def schedule(self, event_id: str, run_at: float):
        heapq.heappush(self._heap, (run_at, next(self._counter), event_id))

    def pop_due(self, now: float | None = None):
        now = time.time() if now is None else now
        if self._heap and self._heap[0][0] <= now:
            return heapq.heappop(self._heap)[2]
        return None

    def __len__(self):
        return len(self._heap)
