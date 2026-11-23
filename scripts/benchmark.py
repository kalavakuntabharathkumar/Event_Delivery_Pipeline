"""Measure delivery of 5,000 events through a running pipeline instance.
Start a delayed mock receiver on port 9001 and the API on port 8000 first.
Set DELIVERY_WORKERS=1 for the baseline, then 4 for the parallel run.
"""
import asyncio, time, uuid
import httpx

EVENT_COUNT = 5000
API_URL = "http://127.0.0.1:8000"
DESTINATION = "http://127.0.0.1:9001/receive"

async def run():
    async with httpx.AsyncClient(timeout=30) as client:
        started = time.perf_counter()
        async def submit(index):
            body = {"event_id": f"bench-{uuid.uuid4()}", "event_type": "benchmark.sample",
                    "payload": {"number": index}, "destination_url": DESTINATION}
            response = await client.post(f"{API_URL}/events", json=body)
            response.raise_for_status()
        await asyncio.gather(*(submit(i) for i in range(EVENT_COUNT)))
        while True:
            stats = (await client.get(f"{API_URL}/stats")).json()
            if stats["delivered"] >= EVENT_COUNT:
                break
            if stats["failed"]:
                print(f"Some events failed: {stats}")
            await asyncio.sleep(0.25)
        print(f"Delivered {EVENT_COUNT} events in {time.perf_counter()-started:.2f}s")

if __name__ == "__main__": asyncio.run(run())
