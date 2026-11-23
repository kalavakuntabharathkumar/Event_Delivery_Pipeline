import json
from app.store import EventStore

def make_store(tmp_path): return EventStore(str(tmp_path/"events.db"))
def test_insert_event(tmp_path):
    s=make_store(tmp_path);assert s.add_event("e1","created",json.dumps({"x":1}),"https://example.com")
def test_duplicate_id_is_ignored(tmp_path):
    s=make_store(tmp_path);assert s.add_event("e1","created","{}","https://example.com");assert not s.add_event("e1","updated","{}","https://example.com")
def test_event_can_be_read(tmp_path):
    s=make_store(tmp_path);s.add_event("e1","created","{}","https://example.com");assert s.get_event("e1")["event_id"]=="e1"
def test_missing_event_returns_none(tmp_path):
    assert make_store(tmp_path).get_event("missing") is None
def test_due_events_only_returns_queue(tmp_path):
    s=make_store(tmp_path);s.add_event("e1","created","{}","https://example.com");assert len(s.claim_due_events(9999999999))==1
def test_claim_increments_attempt_count(tmp_path):
    s=make_store(tmp_path);s.add_event("e1","created","{}","https://example.com");rows=s.claim_due_events(9999999999);assert rows[0]["attempts"]==1 and rows[0]["status"]=="sending"
def test_mark_attempt_changes_state(tmp_path):
    s=make_store(tmp_path);s.add_event("e1","created","{}","https://example.com");s.mark_attempt("e1",1);assert s.get_event("e1")["status"]=="sending"
def test_mark_delivered(tmp_path):
    s=make_store(tmp_path);s.add_event("e1","created","{}","https://example.com");s.mark_result("e1","delivered");assert s.get_event("e1")["status"]=="delivered"
def test_mark_retry(tmp_path):
    s=make_store(tmp_path);s.add_event("e1","created","{}","https://example.com");s.mark_result("e1","retrying",next_attempt=123);assert s.get_event("e1")["next_attempt"]==123
def test_stats_count_statuses(tmp_path):
    s=make_store(tmp_path);s.add_event("e1","created","{}","https://example.com");assert s.stats()["queued"]==1
def test_stats_empty_database(tmp_path):
    assert make_store(tmp_path).stats()=={"queued":0,"delivered":0,"failed":0,"retrying":0}
