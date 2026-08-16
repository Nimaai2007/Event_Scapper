import re
from urllib.parse import urljoin
from crawl4ai import AsyncWebCrawler
from .base import BaseScraper, ScrapeResult

class KnowafestScraper(BaseScraper):
    name = "knowafest"
    base_url = "https://www.knowafest.com/college-festivals/upcomingfests"

    async def discover_event_urls(self) -> list[str]:
        """
        Scrapes the main upcoming festivals page for individual event links.
        """
        event_urls = set()
        
        async with AsyncWebCrawler(verbose=True) as crawler:
            result = await crawler.arun(url=self.base_url)
            
            # Use regex to find all links that look like event pages
            # Knowafest typically uses /college-festivals/events/...
            html = result.html
            links = re.findall(r'href="([^"]+)"', html)
            
            for link in links:
                full_url = urljoin(self.base_url, link)
                if "/college-festivals/events/" in full_url or "/college-festivals/" in full_url:
                    # filter out the base URLs and generic pages
                    if full_url != self.base_url and "upcomingfests" not in full_url:
                        event_urls.add(full_url)
                        
        return list(event_urls)[:10]  # Limit to 10 for demo purposes

    async def scrape_page(self, url: str) -> ScrapeResult:
        async with AsyncWebCrawler(verbose=True) as crawler:
            result = await crawler.arun(url=url)
            
            # Extract image URLs using regex from html
            # Crawl4AI returns both markdown and raw HTML
            image_urls = []
            img_tags = re.findall(r'<img[^>]+src="([^">]+)"', result.html)
            for img_url in img_tags:
                full_img_url = urljoin(url, img_url)
                image_urls.append(full_img_url)
                
            return ScrapeResult(
                source_url=url,
                markdown=result.markdown,
                image_urls=image_urls
            )
