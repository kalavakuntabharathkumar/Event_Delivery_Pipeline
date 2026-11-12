from datetime import datetime, timezone
from typing import Any
from pydantic import BaseModel, Field, HttpUrl, ConfigDict

class EventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str = Field(min_length=1, max_length=150)
    event_type: str = Field(min_length=1, max_length=100)
    payload: dict[str, Any]
    destination_url: HttpUrl

class EventOut(BaseModel):
    event_id: str
    event_type: str
    status: str
    attempts: int
    created_at: datetime

class DeliveryStats(BaseModel):
    queued: int
    delivered: int
    failed: int
    retrying: int
