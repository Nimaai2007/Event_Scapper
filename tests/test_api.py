def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_get_events_empty(client):
    response = client.get("/events")
    assert response.status_code == 200
    assert response.json() == []

def test_create_and_search_event(db_session, client):
    from database_models import Event
    e = Event(
        event_name="Mega Hackathon 2026",
        college_name="Engineering Institute",
        event_type="Hackathon",
        source_urls=["http://example.com"]
    )
    db_session.add(e)
    db_session.commit()

    # Search
    response = client.get("/events/search?q=Mega")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["event_name"] == "Mega Hackathon 2026"
