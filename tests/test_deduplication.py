import pytest
from database_models import Event
from deduplication import deduplicate_and_upsert
from datetime import datetime, timezone, timedelta

def test_dedup_exact_url(db_session):
    e1 = Event(
        event_name="Test Event",
        college_name="Test College",
        event_type="Hackathon",
        source_urls=["http://example.com/1"]
    )
    db_session.add(e1)
    db_session.commit()

    e2 = Event(
        event_name="Test Event 2",  # Different name, but same URL
        college_name="Test College",
        event_type="Hackathon",
        source_urls=["http://example.com/1"]
    )
    res = deduplicate_and_upsert(db_session, e2, [0.0]*384)
    assert res == "merged (already had URL)"

def test_dedup_no_candidates(db_session):
    e1 = Event(
        event_name="Test Event",
        college_name="Test College",
        event_type="Hackathon",
        source_urls=["http://example.com/1"]
    )
    res = deduplicate_and_upsert(db_session, e1, [0.0]*384)
    assert res == "inserted (no cheap candidates)"

def test_dedup_vector_sim_merge(db_session):
    # This test requires real embeddings or mocked distances.
    # Since we use testcontainers pgvector, we can test exact match.
    e1 = Event(
        event_name="Test Event",
        college_name="Test College",
        event_type="Hackathon",
        source_urls=["http://example.com/1"],
        embedding=[0.5]*384,
        start_date=datetime.now(timezone.utc)
    )
    db_session.add(e1)
    db_session.commit()

    e2 = Event(
        event_name="Test Event", # Same cheap fingerprint
        college_name="Test College",
        event_type="Hackathon",
        source_urls=["http://example.com/2"],
        start_date=datetime.now(timezone.utc)
    )
    # Give it the exact same embedding to force a merge
    res = deduplicate_and_upsert(db_session, e2, [0.5]*384)
    assert "merged (vector sim" in res
    
    # Verify DB state
    db_session.refresh(e1)
    assert "http://example.com/2" in e1.source_urls

def test_dedup_vector_sim_conflict_dates(db_session):
    now = datetime.now(timezone.utc)
    e1 = Event(
        event_name="Test Event",
        college_name="Test College",
        event_type="Hackathon",
        source_urls=["http://example.com/1"],
        embedding=[0.5]*384,
        start_date=now
    )
    db_session.add(e1)
    db_session.commit()

    e2 = Event(
        event_name="Test Event",
        college_name="Test College",
        event_type="Hackathon",
        source_urls=["http://example.com/2"],
        start_date=now + timedelta(days=40) # More than 31 days apart
    )
    res = deduplicate_and_upsert(db_session, e2, [0.5]*384)
    assert res == "inserted (no similar vectors)"
