from fastapi.testclient import TestClient
from app.main import app

def test_health():
    with TestClient(app) as client: assert client.get("/health").json()=={"status":"ok"}
def test_event_is_accepted():
    with TestClient(app) as client:
        r=client.post("/events",json={"event_id":"api-1","event_type":"order.created","payload":{"order":1},"destination_url":"https://example.com/hook"})
        assert r.status_code==202 and r.json()["event_id"]=="api-1"
def test_duplicate_event_keeps_one_record():
    with TestClient(app) as client:
        body={"event_id":"api-dup","event_type":"x","payload":{},"destination_url":"https://example.com"}
        assert client.post("/events",json=body).status_code==202
        assert client.post("/events",json=body).status_code==202
        assert client.get("/events/api-dup").status_code==200
def test_invalid_event_is_rejected():
    with TestClient(app) as client: assert client.post("/events",json={"event_id":""}).status_code==422
def test_unknown_event_is_404():
    with TestClient(app) as client: assert client.get("/events/no-such-event").status_code==404
def test_stats_endpoint_shape():
    with TestClient(app) as client: assert set(client.get("/stats").json())=={"queued","delivered","failed","retrying"}
