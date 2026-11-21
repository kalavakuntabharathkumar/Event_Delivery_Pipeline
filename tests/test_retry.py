from app.retry import RetryQueue

def test_heap_returns_earliest_item_first():
    q=RetryQueue();q.schedule("later",20);q.schedule("soon",10)
    assert q.pop_due(10)=="soon"

def test_heap_waits_until_due():
    q=RetryQueue();q.schedule("one",50)
    assert q.pop_due(49) is None

def test_heap_can_be_empty():
    assert RetryQueue().pop_due(100) is None

def test_same_time_items_are_stable():
    q=RetryQueue();q.schedule("a",5);q.schedule("b",5)
    assert [q.pop_due(5),q.pop_due(5)]==["a","b"]
