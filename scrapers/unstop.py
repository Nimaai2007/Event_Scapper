import re
from urllib.parse import urljoin
import structlog
from crawl4ai import AsyncWebCrawler
from firecrawl import FirecrawlApp

from config import settings
from .base import BaseScraper, ScrapeResult

logger = structlog.get_logger(__name__)

class UnstopScraper(BaseScraper):
    name = "unstop"
    base_url = "https://unstop.com/hackathons"

    async def discover_event_urls(self) -> list[str]:
        """
        Unstop is heavily JS-rendered. We try Crawl4AI first.
        """
        event_urls = set()
        
        async with AsyncWebCrawler(verbose=True) as crawler:
            result = await crawler.arun(url=self.base_url)
            links = re.findall(r'href="([^"]+)"', result.html)
            
            for link in links:
                full_url = urljoin("https://unstop.com", link)
                # Unstop event URLs typically look like /hackathons/event-name...
                if "/hackathons/" in full_url and full_url != self.base_url:
                    event_urls.add(full_url)
                    
        return list(event_urls)[:10]

    async def scrape_page(self, url: str) -> ScrapeResult:
        """
        Try Crawl4AI. If blocked or empty, fallback to Firecrawl.
        """
        try:
            async with AsyncWebCrawler(verbose=True) as crawler:
                result = await crawler.arun(url=url)
                
                # Check if it was blocked (e.g., Cloudflare check)
                if len(result.markdown) < 500 and "cloudflare" in result.markdown.lower():
                    raise ValueError("Crawl4AI blocked by Cloudflare")
                    
                image_urls = []
                img_tags = re.findall(r'<img[^>]+src="([^">]+)"', result.html)
                for img_url in img_tags:
                    image_urls.append(urljoin(url, img_url))
                    
                return ScrapeResult(source_url=url, markdown=result.markdown, image_urls=image_urls)
                
        except Exception as e:
            logger.warning("crawl4ai_failed_using_firecrawl_fallback", url=url, error=str(e))
            
            # Fallback to Firecrawl
            if not settings.firecrawl_api_key:
                raise RuntimeError("Firecrawl API key not set, cannot use fallback")
                
            app = FirecrawlApp(api_key=settings.firecrawl_api_key)
            scrape_result = app.scrape_url(url, params={'formats': ['markdown', 'html']})
            
            html = scrape_result.get('html', '')
            image_urls = []
            img_tags = re.findall(r'<img[^>]+src="([^">]+)"', html)
            for img_url in img_tags:
                image_urls.append(urljoin(url, img_url))
                
            return ScrapeResult(
                source_url=url,
                markdown=scrape_result.get('markdown', ''),
                image_urls=image_urls
            )
