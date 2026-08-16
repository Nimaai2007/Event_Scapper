import re
from urllib.parse import urljoin
from crawl4ai import AsyncWebCrawler
from .base import BaseScraper, ScrapeResult

class AllCollegeEventsScraper(BaseScraper):
    name = "allcollegeevents"
    base_url = "https://www.allcollegeevents.in"

    async def discover_event_urls(self) -> list[str]:
        event_urls = set()
        
        async with AsyncWebCrawler(verbose=True) as crawler:
            result = await crawler.arun(url=self.base_url)
            
            links = re.findall(r'href="([^"]+)"', result.html)
            for link in links:
                full_url = urljoin(self.base_url, link)
                # Event pages usually have a post ID or specific path
                # Simplified check for demo
                if "/events/" in full_url or ".html" in full_url:
                    event_urls.add(full_url)
                    
        return list(event_urls)[:10]

    async def scrape_page(self, url: str) -> ScrapeResult:
        async with AsyncWebCrawler(verbose=True) as crawler:
            result = await crawler.arun(url=url)
            
            image_urls = []
            img_tags = re.findall(r'<img[^>]+src="([^">]+)"', result.html)
            for img_url in img_tags:
                image_urls.append(urljoin(url, img_url))
                
            return ScrapeResult(
                source_url=url,
                markdown=result.markdown,
                image_urls=image_urls
            )
