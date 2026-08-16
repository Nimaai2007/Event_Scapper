import structlog
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderServiceError
import time

from config import settings

logger = structlog.get_logger(__name__)

# Maintain a single global geolocator to respect the 1 request/second Nominatim policy
_geolocator = None
_last_request_time = 0.0

def _get_geolocator() -> Nominatim:
    global _geolocator
    if _geolocator is None:
        _geolocator = Nominatim(user_agent=settings.geocoding_user_agent)
    return _geolocator

def geocode_address(address_text: str) -> tuple[float, float] | None:
    """
    Convert an address string into (latitude, longitude) coordinates.
    Uses geopy's Nominatim with built-in rate-limiting logic (1 req/sec).
    Returns None if geocoding fails or address is invalid.
    """
    if not address_text or not address_text.strip():
        return None

    global _last_request_time
    now = time.time()
    elapsed = now - _last_request_time
    if elapsed < 1.0:
        time.sleep(1.0 - elapsed)

    geolocator = _get_geolocator()
    _last_request_time = time.time()

    try:
        location = geolocator.geocode(address_text, timeout=5)
        if location:
            return (location.latitude, location.longitude)
        else:
            logger.info("geocode_not_found", address=address_text)
            return None
    except (GeocoderTimedOut, GeocoderServiceError) as e:
        logger.warning("geocode_service_error", address=address_text, error=str(e))
        return None
    except Exception as e:
        logger.error("geocode_unexpected_error", address=address_text, error=str(e))
        return None
