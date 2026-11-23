import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

class EventStore:
    def __init__(self, db_path: str = "events.db"):
        self.db_path = db_path
        self.initialize()

    @contextmanager
    def connection(self):
        connection = sqlite3.connect(self.db_path, timeout=15)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self):
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True) if self.db_path != ":memory:" else None
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY, event_type TEXT NOT NULL, payload TEXT NOT NULL,
                destination_url TEXT NOT NULL, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt REAL NOT NULL DEFAULT 0, last_error TEXT, created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL)""")
            # A process may have stopped while an event was in flight. Put it back in the queue.
            db.execute("UPDATE events SET status='queued' WHERE status='sending'")

    def add_event(self, event_id: str, event_type: str, payload: str, destination_url: str) -> bool:
        now = datetime.now(timezone.utc).isoformat()
        with self.connection() as db:
            cursor = db.execute("INSERT OR IGNORE INTO events(event_id,event_type,payload,destination_url,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                (event_id,event_type,payload,destination_url,"queued",now,now))
            return cursor.rowcount == 1

    def claim_due_events(self, now: float, limit: int = 100) -> list[dict[str, Any]]:
        # Claim rows in one write transaction so two workers cannot send the same event.
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT event_id FROM events WHERE status IN ('queued','retrying') AND next_attempt <= ? ORDER BY created_at LIMIT ?",(now,limit)).fetchall()
            claimed = []
            for item in rows:
                event_id = item["event_id"]
                db.execute("UPDATE events SET status='sending',attempts=attempts+1,updated_at=? WHERE event_id=?",(datetime.now(timezone.utc).isoformat(),event_id))
                row = db.execute("SELECT * FROM events WHERE event_id=?",(event_id,)).fetchone()
                claimed.append(dict(row))
            return claimed

    def mark_attempt(self, event_id: str, attempts: int):
        with self.connection() as db:
            db.execute("UPDATE events SET attempts=?,status='sending',updated_at=? WHERE event_id=?",(attempts,datetime.now(timezone.utc).isoformat(),event_id))

    def mark_result(self, event_id: str, status: str, next_attempt: float = 0, error: str | None = None):
        with self.connection() as db:
            db.execute("UPDATE events SET status=?,next_attempt=?,last_error=?,updated_at=? WHERE event_id=?",
                (status,next_attempt,error,datetime.now(timezone.utc).isoformat(),event_id))

    def get_event(self, event_id: str):
        with self.connection() as db:
            row=db.execute("SELECT * FROM events WHERE event_id=?",(event_id,)).fetchone()
            return dict(row) if row else None

    def stats(self):
        with self.connection() as db:
            counts={row[0]:row[1] for row in db.execute("SELECT status,COUNT(*) FROM events GROUP BY status")}
        return {"queued":counts.get("queued",0),"delivered":counts.get("delivered",0),"failed":counts.get("failed",0),"retrying":counts.get("retrying",0)+counts.get("sending",0)}
