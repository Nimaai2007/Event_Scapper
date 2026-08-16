import re
import string
import structlog
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from config import settings
from database_models import Event

logger = structlog.get_logger(__name__)


def _normalize_name(name: str) -> str:
    """Lower-case and strip punctuation for a cheap fingerprint."""
    name = name.lower()
    name = re.sub(f"[{re.escape(string.punctuation)}]", "", name)
    return name.strip()


def deduplicate_and_upsert(
    db: Session,
    new_event: Event,
    new_embedding: list[float],
) -> str:
    """
    Runs the 3-stage deduplication pipeline.
    Returns: "merged (exact URL)", "merged (already had URL)", 
             "inserted (no cheap candidates)", "merged (vector sim X.XX)",
             or "inserted (no similar vectors)".
    """
    source_url = new_event.source_urls[0]

    # --------------------------------------------------------------
    # 1. Exact-URL match – cheap GIN index lookup.
    # --------------------------------------------------------------
    exact_match_stmt = (
        select(Event)
        .where(Event.source_urls.contains([source_url]))
        .limit(1)
    )
    existing = db.execute(exact_match_stmt).scalar_one_or_none()
    if existing:
        if source_url not in existing.source_urls:
            existing.source_urls = list(existing.source_urls) + [source_url]
            db.add(existing)
            db.commit()
            return "merged (exact URL)"
        return "merged (already had URL)"

    # --------------------------------------------------------------
    # 2. Cheap name/college fingerprint filter.
    # --------------------------------------------------------------
    name_fp = _normalize_name(new_event.event_name)
    college_fp = _normalize_name(new_event.college_name)

    possible_candidates = (
        db.query(Event)
        .filter(
            func.lower(func.replace(Event.event_name, " ", "")) == name_fp,
            func.lower(func.replace(Event.college_name, " ", "")) == college_fp,
        )
        .all()
    )
    
    if not possible_candidates:
        db.add(new_event)
        db.commit()
        return "inserted (no cheap candidates)"

    # --------------------------------------------------------------
    # 3. Vector similarity search (pgvector <=> query vector)
    # --------------------------------------------------------------
    # Build a temporary table of candidates with their cosine similarity.
    candidate_ids = [c.id for c in possible_candidates]
    similarity_stmt = (
        select(
            Event,
            func.cosine_distance(Event.embedding, new_embedding).label("dist"),
        )
        .where(Event.id.in_(candidate_ids))
        .order_by(func.cosine_distance(Event.embedding, new_embedding))
        .limit(5)
    )
    rows = db.execute(similarity_stmt).all()

    # --------------------------------------------------------------
    # 4. Decision logic
    # --------------------------------------------------------------
    for row, dist in rows:
        similarity = 1 - dist
        if similarity >= settings.dedup_similarity_threshold:
            # Additional guard: dates must be close (within 31 days)
            if (
                row.start_date
                and new_event.start_date
                and abs((row.start_date - new_event.start_date).days) > 31
            ):
                continue

            # Merge source URLs
            combined_urls = list(set(row.source_urls + new_event.source_urls))
            row.source_urls = combined_urls
            
            # Optionally fill in missing data from the new event (e.g. registration_url)
            if not row.registration_url and new_event.registration_url:
                row.registration_url = new_event.registration_url
            if not row.poster_s3_url and new_event.poster_s3_url:
                row.poster_s3_url = new_event.poster_s3_url
                
            db.add(row)
            db.commit()
            return f"merged (vector sim {similarity:.2f})"

    # --------------------------------------------------------------
    # 5. No match -> insert as brand-new event.
    # --------------------------------------------------------------
    db.add(new_event)
    db.commit()
    return "inserted (no similar vectors)"
