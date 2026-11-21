import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from fastapi import FastAPI, HTTPException, status
from app.models import EventIn, EventOut, DeliveryStats
from app.store import EventStore
from app.worker import DeliveryManager

logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"))
DB_PATH=os.getenv("EVENT_DB_PATH","events.db")
store=EventStore(DB_PATH)
manager=DeliveryManager(store,workers=int(os.getenv("DELIVERY_WORKERS","4")))

@asynccontextmanager
async def lifespan(app: FastAPI):
    await manager.start()
    yield
    await manager.stop()

app=FastAPI(title="Event Delivery Pipeline",version="1.0.0",lifespan=lifespan)

@app.get("/health")
def health(): return {"status":"ok"}

@app.post("/events",response_model=EventOut,status_code=status.HTTP_202_ACCEPTED)
def create_event(event: EventIn):
    inserted=store.add_event(event.event_id,event.event_type,json.dumps(event.payload),str(event.destination_url))
    if not inserted:
        existing=store.get_event(event.event_id)
        if existing is None: raise HTTPException(500,"Could not read existing event")
        return EventOut(event_id=existing["event_id"],event_type=existing["event_type"],status=existing["status"],attempts=existing["attempts"],created_at=datetime.fromisoformat(existing["created_at"]))
    manager.notify()
    saved=store.get_event(event.event_id)
    return EventOut(event_id=saved["event_id"],event_type=saved["event_type"],status=saved["status"],attempts=saved["attempts"],created_at=datetime.fromisoformat(saved["created_at"]))

@app.get("/events/{event_id}")
def get_event(event_id: str):
    event=store.get_event(event_id)
    if event is None: raise HTTPException(404,"Event not found")
    event["payload"]=json.loads(event["payload"])
    return event

@app.get("/stats",response_model=DeliveryStats)
def get_stats(): return store.stats()
