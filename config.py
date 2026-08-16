from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application-wide configuration loaded from environment variables / .env file."""

    # --- Database ---
    database_url: str = "postgresql://localhost:5432/event_scrapper"

    # --- LLM ---
    gemini_api_key: Optional[str] = None
    llm_model: str = "gemini-1.5-flash"
    llm_temperature: float = 0.0
    llm_max_retries: int = 3

    # --- Embeddings (local, free) ---
    # Sentence-transformer model. all-MiniLM-L6-v2 outputs 384-dim vectors.
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dimensions: int = 384

    # --- Deduplication ---
    dedup_similarity_threshold: float = 0.92

    # --- Scraping ---
    firecrawl_api_key: Optional[str] = None
    markdown_max_chars: int = 12000  # truncate scraped markdown before sending to LLM

    # --- AWS S3 (poster uploads) ---
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    aws_s3_bucket: str = "event-scrapper-posters"
    aws_s3_region: str = "ap-south-1"

    # --- Geocoding ---
    geocoding_user_agent: str = "event-scrapper/1.0"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


settings = Settings()
