import hashlib
import re
from typing import Optional, List

import instructor
import structlog
from openai import OpenAI
from pydantic import ValidationError

from config import settings
from schemas import EventExtractionSchema, PosterExtractionSchema

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Instructor client (patched OpenAI)
# ---------------------------------------------------------------------------

_client: Optional[instructor.Instructor] = None


def _get_client() -> instructor.Instructor:
    """Lazy-init the Instructor client using Gemini's OpenAI Compatibility API."""
    global _client
    if _client is None:
        _client = instructor.from_openai(
            OpenAI(
                api_key=settings.gemini_api_key,
                base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
            )
        )
    return _client


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------

class ExtractionError(Exception):
    """Base for extraction failures."""

class NoEventFoundError(ExtractionError):
    """Page clearly isn't an event listing — don't retry."""

class SchemaExtractionError(ExtractionError):
    """
    Page is likely an event, but the LLM couldn't produce valid structured
    output (unusual format, partial info, truncated content). Log for review;
    may be worth a retry with a relaxed prompt or human review, not a silent drop.
    """

class ExtractionRetryableError(ExtractionError):
    """Transient failure (API timeout, rate-limit) — safe to retry."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

NAV_LINK_TEXT = {
    "home", "about", "about us", "contact", "contact us",
    "login", "sign in", "sign up", "privacy", "privacy policy",
    "terms", "terms of service", "legal", "faq", "events", "dashboard",
    "competitions", "hackathons", "workshops", "guidelines"
}

COOKIE_KEYWORDS = {"cookie", "privacy", "policy", "consent", "gdpr"}

def _looks_like_nav_link(line: str) -> bool:
    """
    Returns True if the whole line is a single markdown link whose
    link-text is a known navigation word.
    """
    m = re.fullmatch(r"\[([^\]]+)\]\([^)]+\)", line.strip())
    if not m:
        return False
    link_text = m.group(1).strip().lower()
    return link_text in NAV_LINK_TEXT

def _looks_like_cookie_notice(line: str) -> bool:
    """
    Very short lines that only contain a cookie-related keyword.
    Allows longer sentences that merely *mention* the word.
    """
    stripped = line.strip().lower()
    if len(stripped.split()) > 10:
        return False
    return any(kw in stripped for kw in COOKIE_KEYWORDS)

def _truncate_markdown(markdown: str, max_chars: int | None = None) -> str:
    """
    Truncate raw markdown to a token-budget-friendly length.
    Strips common noise (nav menus, cookie banners) via simple heuristics
    before hard-truncating to max_chars.
    """
    limit = max_chars or settings.markdown_max_chars

    lines = markdown.splitlines()
    filtered: List[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        if _looks_like_nav_link(stripped):
            continue
        
        if _looks_like_cookie_notice(stripped):
            continue
            
        filtered.append(line)

    cleaned = "\n".join(filtered)
    if len(cleaned) > limit:
        cleaned = cleaned[: limit - 3] + "..."
    return cleaned


def _content_hash(text: str) -> str:
    """Short hash for audit-logging the markdown that was sent to the LLM."""
    return hashlib.sha256(text.encode()).hexdigest()[:12]

# Quick Event Check
def _quick_event_check(markdown: str) -> bool:
    """
    Very cheap LLM call that only returns 'yes' or 'no'.
    Returns True if the page *looks* like an event.
    """
    try:
        resp = _get_client().chat.completions.create(
            model=settings.llm_model,
            response_model=str,               # raw string
            messages=[{
                "role": "system",
                "content": "Answer only 'yes' or 'no'. Is the following markdown describing a public event, competition, workshop, or hackathon?"
            },
            {"role": "user", "content": markdown}],
            temperature=0,
            max_retries=1,
        )
        return resp.strip().lower() == "yes"
    except Exception:
        # If the quick check fails (e.g. network), we default to True so we don't accidentally skip a real event
        return True

# ---------------------------------------------------------------------------
# Event extraction
# ---------------------------------------------------------------------------

def normalize_event_data(
    markdown_content: str,
    source_url: str = "",
) -> EventExtractionSchema:
    """
    Extract structured event data from raw scraped Markdown.

    Raises:
        NoEventFoundError        — page isn't an event; caller should NOT retry.
        SchemaExtractionError    — page is an event, but LLM failed to match schema.
        ExtractionRetryableError — transient LLM failure; caller MAY retry.
    """
    truncated = _truncate_markdown(markdown_content)
    md_hash = _content_hash(truncated)
    md_len = len(truncated)

    logger.info(
        "llm_extraction_start",
        source_url=source_url,
        markdown_hash=md_hash,
        markdown_chars=md_len,
        model=settings.llm_model,
    )

    # 1. Quick gating step
    if not _quick_event_check(truncated[:4000]): # only need first bit to tell if event
        raise NoEventFoundError(f"{source_url} does not appear to be an event page")

    prompt = (
        "You are an expert data-extraction assistant. "
        "I will provide raw Markdown scraped from a college event website. "
        "Extract the event details strictly according to the provided schema.\n\n"
        "Rules:\n"
        "- Only extract information explicitly stated on the page.\n"
        "- Do NOT guess or hallucinate coordinates, dates, or URLs.\n"
        "- If a date is unclear or says 'TBA', set start_date to null and "
        "date_confidence to 'unknown'.\n"
        "- For location, copy the venue/address text verbatim; leave lat/lng null.\n\n"
        f"--- RAW MARKDOWN ---\n{truncated}\n--- END ---"
    )

    try:
        result = _get_client().chat.completions.create(
            model=settings.llm_model,
            response_model=EventExtractionSchema,
            messages=[
                {"role": "system", "content": "You are a highly accurate data extraction system."},
                {"role": "user", "content": prompt},
            ],
            temperature=settings.llm_temperature,
            max_retries=settings.llm_max_retries,
        )
        logger.info(
            "llm_extraction_success",
            source_url=source_url,
            event_name=result.event_name,
            date_confidence=result.date_confidence,
        )
        return result

    except ValidationError as exc:
        logger.warning(
            "llm_extraction_validation_failed",
            source_url=source_url,
            markdown_hash=md_hash,
            error=str(exc),
        )
        raise SchemaExtractionError(
            f"Schema mismatch for {source_url} (md_hash={md_hash}): {exc}"
        ) from exc

    except Exception as exc:
        logger.error(
            "llm_extraction_transient_error",
            source_url=source_url,
            markdown_hash=md_hash,
            error=str(exc),
        )
        raise ExtractionRetryableError(
            f"Transient LLM failure for {source_url}: {exc}"
        ) from exc


# ---------------------------------------------------------------------------
# Poster candidate extraction (separate, focused LLM call)
# ---------------------------------------------------------------------------

def extract_poster_candidates(
    image_urls: list[str],
    page_context: str = "",
    source_url: str = "",
) -> PosterExtractionSchema:
    """
    Given a list of image URLs found on the page (with optional surrounding
    context like alt-text), ask the LLM to identify which is most likely the
    official event poster.
    """
    if not image_urls:
        return PosterExtractionSchema(candidates=[], best_guess_url=None)

    image_list = "\n".join(f"- {url}" for url in image_urls)
    prompt = (
        "Below is a list of image URLs found on a college event page, plus "
        "optional page context. Identify which image is most likely the "
        "official event poster (not a logo, sponsor banner, or avatar).\n\n"
        f"Image URLs:\n{image_list}\n\n"
        f"Page context:\n{page_context[:2000]}\n"
    )

    try:
        return _get_client().chat.completions.create(
            model=settings.llm_model,
            response_model=PosterExtractionSchema,
            messages=[
                {"role": "system", "content": "You classify images on event web pages."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
            max_retries=2,
        )
    except Exception as exc:
        logger.warning(
            "poster_extraction_failed",
            source_url=source_url,
            error=str(exc),
        )
        return PosterExtractionSchema(candidates=[], best_guess_url=None)
