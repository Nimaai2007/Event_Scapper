import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column, String, Index, JSON,
    DateTime, Float,
)
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import declarative_base
from pgvector.sqlalchemy import Vector

Base = declarative_base()


def _utcnow() -> datetime:
    """Timezone-aware UTC timestamp (replaces deprecated datetime.utcnow)."""
    return datetime.now(timezone.utc)


class Event(Base):
    """
    Canonical event record.  One row per *unique* event; duplicate sources
    are merged into the ``source_urls`` array by the dedup pipeline.
    """

    __tablename__ = "events"

    # ---- identity ----
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Array of source URLs — dedup merges new URLs into existing rows
    source_urls = Column(ARRAY(String), nullable=False)

    # ---- core fields ----
    event_name = Column(String, nullable=False)
    college_name = Column(String, nullable=False)
    phone_no = Column(String, nullable=True)

    # Structured social links stored as JSON
    # e.g. {"instagram": "...", "off_website": "...", "discord": "..."}
    social_media = Column(JSON, nullable=True)

    # Location: address text + optional geocoded lat/lng.
    # Kept as simple columns rather than PostGIS — geospatial queries
    # can be added later via migration if "events near me" becomes a feature.
    address_text = Column(String, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    # ---- dates (timezone-aware) ----
    start_date = Column(DateTime(timezone=True), nullable=True)
    date_confidence = Column(
        String, nullable=False, default="unknown",
        comment="confirmed | tentative | unknown",
    )
    end_date = Column(DateTime(timezone=True), nullable=True)

    # ---- classification ----
    # Stored as plain String instead of native PG ENUM to avoid painful
    # ALTER TYPE migrations when adding new event categories.
    event_type = Column(String, nullable=False)
    event_subtype = Column(String, nullable=True)

    # ---- registration ----
    registration_url = Column(String, nullable=True)
    registration_deadline = Column(DateTime(timezone=True), nullable=True)

    # ---- poster ----
    poster_s3_url = Column(String, nullable=True)

    # ---- deduplication embedding ----
    # Sized for all-MiniLM-L6-v2 (384 dims).  Free, local model.
    # ⚠ If you switch embedding models, this column requires a migration.
    embedding = Column(Vector(384), nullable=True)

    # ---- audit / debugging ----
    extraction_metadata = Column(
        JSON, nullable=True,
        comment='e.g. {"model": "gpt-4o-mini", "markdown_chars": 8400, '
                '"extracted_at": "...", "date_confidence": "..."}',
    )
    created_at = Column(DateTime(timezone=True), default=_utcnow)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    # ---- indexes ----
    __table_args__ = (
        # GIN index for fast "does this source URL already exist?" checks
        # before the more expensive embedding-similarity dedup pass.
        Index("ix_events_source_urls", "source_urls", postgresql_using="gin"),
    )
