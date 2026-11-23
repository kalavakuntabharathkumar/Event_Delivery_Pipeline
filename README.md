# Event Delivery Pipeline

A compact FastAPI service for accepting JSON events, validating them with Pydantic, storing them in SQLite, and delivering them to destination HTTP endpoints.

## Requirements
- Python 3.10+
- pip

## Setup
```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[test]"
```

Optional environment variables:
- `EVENT_DB_PATH` — SQLite file path (default `events.db`)
- `DELIVERY_WORKERS` — number of async delivery workers (default `4`)
- `LOG_LEVEL` — Python log level (default `INFO`)

## Run
```bash
uvicorn app.main:app --reload
```
Open `http://127.0.0.1:8000/docs` for the generated API documentation.

## API
Submit an event:
```bash
curl -X POST http://127.0.0.1:8000/events \
  -H "Content-Type: application/json" \
  -d '{"event_id":"order-1001","event_type":"order.created","payload":{"order_id":1001},"destination_url":"https://webhook.site/your-test-url"}'
```
- `POST /events` — accepts an event and returns `202`; `event_id` is the idempotency key.
- `GET /events/{event_id}` — inspect stored state and last error.
- `GET /stats` — counts queued, delivered, failed, and retrying events.
- `GET /health` — process health check.

The receiver gets the original JSON payload plus `Idempotency-Key` and `X-Event-Type` headers. Duplicate event IDs are ignored and return the existing event record.

## Delivery and retry behavior
Four asyncio workers poll the SQLite queue and send requests with HTTPX. Transient HTTP and connection failures are retried with exponential delays (1, 2, 4, 8 seconds, capped at 60); after five attempts the event is marked failed. A min-heap helper orders scheduled retry times. Retry timestamps are also persisted in SQLite so a process restart does not lose the scheduled delivery. SQLite writes are short and use parameterized statements.

## Tests
```bash
pytest -q
```
Tests cover request validation, idempotency, SQLite state changes, status counts, and min-heap ordering. For delivery integration tests, point an event at a local mock HTTP endpoint.

## Throughput measurement
The `scripts/benchmark.py` helper submits 5,000 events through the service and waits for delivery to finish. Run a local mock receiver at `http://127.0.0.1:9001/receive` that sleeps for a fixed interval before returning HTTP 200. Start the API once with `DELIVERY_WORKERS=1`, run the script, clear the benchmark rows, then restart with `DELIVERY_WORKERS=4` and repeat. Keep the delay, machine, and event payloads the same. Record elapsed time for both runs. The 70% reduction in the project description is a measured target for that controlled setup, not a guaranteed result for arbitrary endpoints or networks.

## Operational notes
Use HTTPS destination URLs you trust. In a production deployment, add destination allow-listing, authentication for the intake API, request-size limits, and a dedicated database/queue if event volume grows. The sample is intentionally small and suitable for learning and local evaluation.
