import io
import uuid
import httpx
import boto3
import structlog
from PIL import Image, UnidentifiedImageError

from config import settings
from llm_normalizer import extract_poster_candidates

logger = structlog.get_logger(__name__)

# Initialize S3 client if credentials are provided
_s3_client = None
if settings.aws_access_key_id and settings.aws_secret_access_key:
    _s3_client = boto3.client(
        's3',
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
        region_name=settings.aws_s3_region
    )

async def download_and_validate(url: str) -> bytes | None:
    """
    Downloads an image and validates its dimensions using Pillow.
    Requires at least 300x300px to filter out small logos and icons.
    """
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, timeout=10.0, follow_redirects=True)
            resp.raise_for_status()
            image_bytes = resp.content
            
        # Validate with Pillow
        img = Image.open(io.BytesIO(image_bytes))
        width, height = img.size
        
        if width < 300 or height < 300:
            logger.info("image_rejected_too_small", url=url, width=width, height=height)
            return None
            
        return image_bytes
    except UnidentifiedImageError:
        logger.info("image_rejected_invalid_format", url=url)
        return None
    except Exception as e:
        logger.warning("image_download_failed", url=url, error=str(e))
        return None

def upload_to_s3(image_bytes: bytes, event_id: str) -> str:
    """Uploads the image bytes to S3 and returns the public URL."""
    if not _s3_client:
        # Fallback for local testing if S3 is not configured
        logger.warning("s3_not_configured_saving_locally")
        # In a real app, save to a local 'static' directory. 
        # Returning a dummy URL for now.
        return f"https://dummy-s3-bucket.s3.amazonaws.com/{event_id}.jpg"
        
    file_name = f"posters/{event_id}.jpg"
    
    try:
        _s3_client.put_object(
            Bucket=settings.aws_s3_bucket,
            Key=file_name,
            Body=image_bytes,
            ContentType="image/jpeg",
            # ACL='public-read' # Uncomment if bucket allows public ACLs
        )
        return f"https://{settings.aws_s3_bucket}.s3.{settings.aws_s3_region}.amazonaws.com/{file_name}"
    except Exception as e:
        logger.error("s3_upload_failed", event_id=event_id, error=str(e))
        raise

async def process_poster(image_urls: list[str], page_context: str, event_id: str, source_url: str) -> str | None:
    """
    Orchestrates the poster pipeline:
    1. Ask LLM to pick the best candidate
    2. Download & validate
    3. Upload to S3
    """
    if not image_urls:
        return None
        
    poster_schema = extract_poster_candidates(image_urls, page_context, source_url)
    best_url = poster_schema.best_guess_url
    
    if not best_url:
        return None
        
    image_bytes = await download_and_validate(best_url)
    if not image_bytes:
        return None
        
    s3_url = upload_to_s3(image_bytes, event_id)
    return s3_url
