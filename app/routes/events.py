from typing import List, Optional
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, or_, func
from pydantic import BaseModel

from db import get_db
from database_models import Event

router = APIRouter()

# ----------------- Schemas -----------------
class EventResponse(BaseModel):
    id: UUID
    event_name: str
    college_name: str
    event_type: str
    event_subtype: Optional[str]
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    address_text: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]
    registration_url: Optional[str]
    poster_s3_url: Optional[str]
    source_urls: List[str]

    class Config:
        from_attributes = True

# ----------------- Routes -----------------

@router.get("/", response_model=List[EventResponse])
def get_events(
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 50,
    event_type: Optional[str] = None,
    college: Optional[str] = None,
):
    """List events with optional filtering and pagination."""
    query = db.query(Event)
    
    if event_type:
        query = query.filter(Event.event_type == event_type)
    if college:
        query = query.filter(Event.college_name.ilike(f"%{college}%"))
        
    events = query.order_by(Event.start_date.desc().nullslast()).offset(skip).limit(limit).all()
    return events

@router.get("/search", response_model=List[EventResponse])
def search_events(
    q: str = Query(..., description="Search term for event name or college"),
    db: Session = Depends(get_db)
):
    """Full-textish search across event name and college name."""
    events = db.query(Event).filter(
        or_(
            Event.event_name.ilike(f"%{q}%"),
            Event.college_name.ilike(f"%{q}%")
        )
    ).limit(20).all()
    return events

@router.get("/{event_id}", response_model=EventResponse)
def get_event(event_id: UUID, db: Session = Depends(get_db)):
    """Get a specific event by ID."""
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return event

@router.post("/trigger-scrape")
def trigger_scrape():
    """
    Manually triggers the Temporal scraping workflow.
    In a real implementation, this would use temporalio client to start the workflow.
    """
    # Placeholder for temporalio client logic
    # client.execute_workflow(ScrapeAllWorkflow.run, ...)
    return {"message": "Scrape triggered (placeholder)"}
