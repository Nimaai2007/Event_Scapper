import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from scrapers.base import ScrapeResult
from scrapers.unstop import UnstopScraper

@pytest.mark.asyncio
async def test_unstop_scraper_fallback():
    scraper = UnstopScraper()
    
    # Mock crawl4ai throwing an exception to trigger the fallback
    with patch("scrapers.unstop.AsyncWebCrawler", autospec=True) as mock_crawler_class:
        mock_instance = AsyncMock()
        mock_instance.arun.side_effect = Exception("Crawl4AI blocked")
        mock_crawler_class.return_value.__aenter__.return_value = mock_instance
        
        # Mock firecrawl
        with patch("scrapers.unstop.FirecrawlApp", autospec=True) as mock_firecrawl:
            mock_app = MagicMock()
            mock_app.scrape_url.return_value = {
                "html": '<html><body><img src="/image.jpg"></body></html>',
                "markdown": "# Fallback successful"
            }
            mock_firecrawl.return_value = mock_app
            
            with patch("scrapers.unstop.settings") as mock_settings:
                mock_settings.firecrawl_api_key = "test_key"
                
                result = await scraper.scrape_page("https://unstop.com/hackathons/test")
                
                assert result.markdown == "# Fallback successful"
                assert len(result.image_urls) == 1
                assert "image.jpg" in result.image_urls[0]
