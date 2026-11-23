import asyncio
import json
import logging
import time
from typing import Any
import httpx
from app.retry import RetryQueue
from app.store import EventStore

logger=logging.getLogger(__name__)

class DeliveryManager:
    def __init__(self, store: EventStore, workers: int = 4, max_attempts: int = 5, request_timeout: float = 8.0):
        self.store=store
        self.worker_count=max(1,workers)
        self.max_attempts=max_attempts
        self.request_timeout=request_timeout
        self.retry_queue=RetryQueue()
        self._tasks: list[asyncio.Task] = []
        self._stop=asyncio.Event()
        self._client: httpx.AsyncClient | None=None
        self._wake=asyncio.Event()

    async def start(self):
        if self._tasks: return
        self._stop.clear()
        self._client=httpx.AsyncClient(timeout=self.request_timeout)
        self._tasks=[asyncio.create_task(self._worker(i)) for i in range(self.worker_count)]

    async def stop(self):
        self._stop.set(); self._wake.set()
        if self._tasks: await asyncio.gather(*self._tasks,return_exceptions=True)
        self._tasks=[]
        if self._client: await self._client.aclose(); self._client=None

    def notify(self): self._wake.set()

    async def _worker(self, worker_id: int):
        while not self._stop.is_set():
            # Remove retry deadlines that have arrived; SQLite remains the durable source of truth.
            while self.retry_queue.pop_due(time.time()) is not None:
                pass
            rows=self.store.claim_due_events(time.time(),limit=50)
            if not rows:
                self._wake.clear()
                try: await asyncio.wait_for(self._wake.wait(),timeout=0.25)
                except asyncio.TimeoutError: pass
                continue
            for row in rows:
                if self._stop.is_set(): break
                await self._deliver(row)

    async def _deliver(self, row: dict[str, Any]):
        event_id=row["event_id"]
        attempts=int(row["attempts"])
        try:
            response=await self._client.post(row["destination_url"],json=json.loads(row["payload"]),headers={"Idempotency-Key":event_id,"X-Event-Type":row["event_type"]})
            response.raise_for_status()
            self.store.mark_result(event_id,"delivered")
        except (httpx.HTTPError,ValueError) as exc:
            message=str(exc)[:500]
            if attempts >= self.max_attempts:
                self.store.mark_result(event_id,"failed",error=message)
                logger.warning("event %s permanently failed: %s",event_id,message)
            else:
                delay=min(2 ** (attempts-1),60)
                next_at=time.time()+delay
                self.retry_queue.schedule(event_id,next_at)
                self.store.mark_result(event_id,"retrying",next_attempt=next_at,error=message)
                logger.info("event %s scheduled for retry in %s seconds",event_id,delay)
