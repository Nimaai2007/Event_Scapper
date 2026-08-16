import pytest
from pydantic import ValidationError
from schemas import EventExtractionSchema

def test_event_extraction_schema_valid():
    data = {
        "event_name": "Test Hackathon",
        "college_name": "Test College",
        "event_type": "Hackathon",
        "date_confidence": "confirmed",
        "start_date": "2026-10-10T10:00:00Z"
    }
    event = EventExtractionSchema(**data)
    assert event.event_name == "Test Hackathon"
    assert event.event_type == "Hackathon"

def test_event_extraction_schema_invalid_type():
    data = {
        "event_name": "Test Hackathon",
        "college_name": "Test College",
        "event_type": "InvalidType",  # not in enum
        "date_confidence": "confirmed"
    }
    with pytest.raises(ValidationError):
        EventExtractionSchema(**data)

def test_poster_extraction_schema():
    from schemas import PosterExtractionSchema
    data = {
        "candidates": [
            {"image_url": "http://example.com/1.jpg", "likely_poster": False},
            {"image_url": "http://example.com/2.jpg", "likely_poster": True, "reasoning": "Big text"}
        ],
        "best_guess_url": "http://example.com/2.jpg"
    }
    schema = PosterExtractionSchema(**data)
    assert len(schema.candidates) == 2
    assert schema.best_guess_url == "http://example.com/2.jpg"
