import asyncio
import structlog
from temporalio.client import Client
from temporalio.worker import Worker

from activities import discover_urls, scrape_page, process_event_page
from workflows import ScrapeSourceWorkflow, ScrapeAllWorkflow

logger = structlog.get_logger(__name__)

async def main():
    logger.info("Connecting to Temporal server...")
    # Update with your Temporal server address if not local
    client = await Client.connect("localhost:7233")
    
    logger.info("Starting worker...")
    worker = Worker(
        client,
        task_queue="event-scrape-queue",
        workflows=[ScrapeSourceWorkflow, ScrapeAllWorkflow],
        activities=[discover_urls, scrape_page, process_event_page],
    )
    
    await worker.run()

if __name__ == "__main__":
    asyncio.run(main())
