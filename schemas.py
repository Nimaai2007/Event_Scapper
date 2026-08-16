import enum
from typing import Optional, List, Literal
from datetime import datetime
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class EventTypeEnum(str, enum.Enum):
    HACKATHON = "Hackathon"
    CULTURAL = "Cultural"
    WORKSHOP = "Workshop"
    TECHNICAL = "Technical"
    SPORTS = "Sports"
    SEMINAR = "Seminar"
    NETWORKING = "Networking"
    OTHER = "Other"


# ---------------------------------------------------------------------------
# Sub-models (used inside the extraction schema)
# ---------------------------------------------------------------------------

class SocialMediaLinks(BaseModel):
    """Known social-media and web-presence links for the event."""
    instagram: Optional[str] = Field(None, description="Instagram handle or full URL")
    off_website: Optional[str] = Field(None, description="Official event/college website URL")
    twitter: Optional[str] = Field(None, description="Twitter/X handle or URL")
    linkedin: Optional[str] = Field(None, description="LinkedIn page URL")
    whatsapp: Optional[str] = Field(None, description="WhatsApp group invite link")
    telegram: Optional[str] = Field(None, description="Telegram group/channel link")
    discord: Optional[str] = Field(None, description="Discord server invite link")


class EventLocation(BaseModel):
    """
    Location as extracted from the page.  Only ``address_text`` is LLM-extracted;
    lat/lng are populated later by a deterministic geocoding step.
    """
    address_text: str = Field(
        ...,
        description="Venue / address exactly as written on the page, "
                    "e.g. 'Main Auditorium, KCT, Coimbatore'",
    )
    latitude: Optional[float] = Field(None, description="Filled by geocoding, NOT by LLM")
    longitude: Optional[float] = Field(None, description="Filled by geocoding, NOT by LLM")


# ---------------------------------------------------------------------------
# Primary extraction schema — fed to Instructor / LLM
# ---------------------------------------------------------------------------

class EventExtractionSchema(BaseModel):
    """
    Schema that the LLM must populate from raw scraped Markdown.
    Fields the LLM cannot reliably produce (event_id, poster_s3_url,
    lat/lng coordinates) are deliberately excluded or marked optional.
    """

    event_name: str = Field(
        ..., description="The name of the event or festival."
    )
    college_name: str = Field(
        ..., description="The name of the college or university hosting the event."
    )
    phone_no: Optional[str] = Field(
        None, description="Contact phone number for the event organisers."
    )
    social_media: Optional[SocialMediaLinks] = Field(
        None, description="Social media profiles or website for the event."
    )
    location: Optional[EventLocation] = Field(
        None,
        description="Physical venue/address as written on the page. "
                    "Omit entirely for online-only events.",
    )

    # --- Dates (tolerant of missing / ambiguous data) ---
    start_date: Optional[datetime] = Field(
        None,
        description="Start date and time (ISO 8601). "
                    "Set to null if the page says 'TBA' or dates are unclear.",
    )
    date_confidence: Literal["confirmed", "tentative", "unknown"] = Field(
        "unknown",
        description="How confident you are in the start_date: "
                    "'confirmed' = explicit date on page, "
                    "'tentative' = inferred/partial date, "
                    "'unknown' = no date found or 'TBA'.",
    )
    end_date: Optional[datetime] = Field(
        None, description="End date and time (ISO 8601), if provided."
    )

    # --- Classification (single primary + free-text subtype) ---
    event_type: EventTypeEnum = Field(
        ..., description="Primary category of the event."
    )
    event_subtype: Optional[str] = Field(
        None,
        description="Optional free-text secondary tag for nuance the primary "
                    "category misses, e.g. 'Coding Workshop', 'Dance Competition'.",
    )

    # --- Registration ---
    registration_url: Optional[str] = Field(
        None,
        description="Direct link to register/apply, if different from the source page.",
    )
    registration_deadline: Optional[datetime] = Field(
        None, description="Last date to register (ISO 8601), if specified."
    )


# ---------------------------------------------------------------------------
# Poster extraction schema — separate LLM call
# ---------------------------------------------------------------------------

class PosterCandidate(BaseModel):
    """A single candidate image that might be the event poster."""
    image_url: str = Field(..., description="Absolute URL of the image.")
    likely_poster: bool = Field(
        ...,
        description="True if this looks like the official event poster "
                    "(not a logo, banner ad, avatar, or sponsor image).",
    )
    reasoning: Optional[str] = Field(
        None, description="Brief explanation of why this is/isn't likely the poster."
    )


class PosterExtractionSchema(BaseModel):
    """Result of the poster-identification LLM call."""
    candidates: List[PosterCandidate] = Field(
        default_factory=list,
        description="All image URLs found on the page with poster likelihood.",
    )
    best_guess_url: Optional[str] = Field(
        None, description="URL of the single most likely poster image."
    )
