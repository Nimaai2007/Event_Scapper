from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List

@dataclass
class ScrapeResult:
    """The raw data extracted from a single event page."""
    source_url: str
    markdown: str
    image_urls: List[str]

class BaseScraper(ABC):
    """
    Abstract base class for all per-site scraper adapters.
    Each adapter is responsible for navigating its specific site's layout
    to discover events and extract raw markdown/images.
    """
    name: str
    base_url: str
    
    @abstractmethod
    async def discover_event_urls(self) -> List[str]:
        """
        Scrape the site's main listing pages to find individual event URLs.
        Should handle pagination if applicable.
        """
        pass
        
    @abstractmethod
    async def scrape_page(self, url: str) -> ScrapeResult:
        """
        Fetch a single event page and extract its main content as markdown,
        plus a list of candidate poster image URLs.
        """
        pass
