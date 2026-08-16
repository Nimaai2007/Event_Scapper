from .base import BaseScraper
from .knowafest import KnowafestScraper
from .unstop import UnstopScraper
from .allcollegeevents import AllCollegeEventsScraper
from .eventopia import EventopiaScraper

def get_all_scrapers() -> list[BaseScraper]:
    """Returns initialized instances of all active scraper adapters."""
    return [
        KnowafestScraper(),
        UnstopScraper(),
        AllCollegeEventsScraper(),
        EventopiaScraper(),
    ]
