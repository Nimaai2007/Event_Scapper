from datetime import timedelta
from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from activities import discover_urls, process_event_page

@workflow.defn
class ScrapeSourceWorkflow:
    @workflow.run
    async def run(self, scraper_name: str) -> list[str]:
        # 1. Discover URLs
        urls = await workflow.execute_activity(
            discover_urls,
            scraper_name,
            start_to_close_timeout=timedelta(minutes=5),
            retry_policy=workflow.RetryPolicy(maximum_attempts=3)
        )
        
        results = []
        # 2. Process each URL concurrently
        # Limit concurrency to avoid getting blocked by sites
        # For simplicity in this demo, we run them sequentially or use asyncio.gather
        # but Temporal recommends creating child workflows or separate activities.
        
        # We will dispatch them as separate activities concurrently
        futures = []
        for url in urls:
            fut = workflow.execute_activity(
                process_event_page,
                args=[scraper_name, url],
                start_to_close_timeout=timedelta(minutes=10),
                retry_policy=workflow.RetryPolicy(
                    initial_interval=timedelta(seconds=10),
                    maximum_attempts=3
                )
            )
            futures.append(fut)
            
        # Wait for all to finish
        for fut in futures:
            try:
                res = await fut
                results.append(res)
            except Exception as e:
                results.append(f"failed: {e}")
                
        return results


@workflow.defn
class ScrapeAllWorkflow:
    @workflow.run
    async def run(self) -> dict[str, list[str]]:
        scrapers = ["knowafest", "unstop", "allcollegeevents", "eventopia"]
        
        # Start a child workflow for each scraper
        futures = {}
        for s in scrapers:
            fut = workflow.execute_child_workflow(
                ScrapeSourceWorkflow.run,
                s,
                id=f"scrape-{s}-{workflow.info().run_id}",
            )
            futures[s] = fut
            
        # Gather results
        out = {}
        for s, fut in futures.items():
            try:
                out[s] = await fut
            except Exception as e:
                out[s] = [f"Workflow failed: {e}"]
                
        return out
