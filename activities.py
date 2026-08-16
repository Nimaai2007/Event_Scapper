import structlog
from temporalio import activity
from sqlalchemy.orm import Session

from db import engine
from database_models import Event
from scrapers import get_all_scrapers
from scrapers.base import ScrapeResult
from llm_normalizer import (
    normalize_event_data, 
    NoEventFoundError, 
    SchemaExtractionError, 
    ExtractionRetryableError
)
from embedding import generate_embedding
from deduplication import deduplicate_and_upsert
from geocoding import geocode_address
from poster_handler import process_poster

logger = structlog.get_logger(__name__)

# Map scraper name to instance
_scrapers = {s.name: s for s in get_all_scrapers()}

@activity.defn
async def discover_urls(scraper_name: str) -> list[str]:
    scraper = _scrapers.get(scraper_name)
    if not scraper:
        raise ValueError(f"Unknown scraper: {scraper_name}")
    return await scraper.discover_event_urls()

@activity.defn
async def scrape_page(scraper_name: str, url: str) -> ScrapeResult:
    scraper = _scrapers.get(scraper_name)
    if not scraper:
        raise ValueError(f"Unknown scraper: {scraper_name}")
    return await scraper.scrape_page(url)

@activity.defn
async def process_event_page(scraper_name: str, url: str) -> str:
    """
    All-in-one activity to process a single URL.
    This avoids passing large markdown strings across Temporal history.
    """
    scraper = _scrapers.get(scraper_name)
    
    # 1. Scrape
    scrape_result = await scraper.scrape_page(url)
    
    # 2. Extract
    try:
        event_schema = normalize_event_data(scrape_result.markdown, url)
    except NoEventFoundError:
        return "skip: not an event"
    except SchemaExtractionError as e:
        logger.warning("schema_extraction_error", url=url, error=str(e))
        return "skip: schema extraction error"
    except ExtractionRetryableError as e:
        # Temporal will automatically retry this activity
        raise

    # 3. Geocode
    lat, lng = None, None
    if event_schema.location and event_schema.location.address_text:
        coords = geocode_address(event_schema.location.address_text)
        if coords:
            lat, lng = coords

    # 4. Poster handling
    # We pass a snippet of markdown as context
    context = scrape_result.markdown[:2000] if scrape_result.markdown else ""
    # We don't have the UUID yet, so we'll generate one
    import uuid
    event_id = str(uuid.uuid4())
    
    poster_url = await process_poster(scrape_result.image_urls, context, event_id, url)

    # 5. Embedding
    text_for_embedding = f"{event_schema.event_name} {event_schema.college_name}"
    embedding_vec = generate_embedding(text_for_embedding)

    # 6. Database Upsert
    db_event = Event(
        id=event_id,
        source_urls=[url],
        event_name=event_schema.event_name,
        college_name=event_schema.college_name,
        phone_no=event_schema.phone_no,
        social_media=event_schema.social_media.model_dump() if event_schema.social_media else None,
        address_text=event_schema.location.address_text if event_schema.location else None,
        latitude=lat,
        longitude=lng,
        start_date=event_schema.start_date,
        date_confidence=event_schema.date_confidence,
        end_date=event_schema.end_date,
        event_type=event_schema.event_type.value,
        event_subtype=event_schema.event_subtype,
        registration_url=event_schema.registration_url,
        registration_deadline=event_schema.registration_deadline,
        poster_s3_url=poster_url,
        embedding=embedding_vec
    )

    with Session(engine) as db:
        result = deduplicate_and_upsert(db, db_event, embedding_vec)

    return f"processed: {result}"
