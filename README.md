# Event Scrapper

A pipeline that scrapes college fest, hackathon, and workshop listings from multiple platforms, normalizes them into structured data using an LLM, deduplicates near-identical events across sources, and serves the results through a FastAPI backend.

## What it does

- **Scrapes** event listings from Knowafest, Unstop, AllCollegeEvents, and Eventopia using `crawl4ai` (with `firecrawl-py` as an optional fallback for JS-heavy or anti-bot-resistant pages).
- **Normalizes** raw scraped Markdown into a structured schema (event name, college, dates, location, registration info, social links) using Gemini via `instructor`.
- **Deduplicates** events that appear across multiple platforms using a 3-stage pipeline: exact source-URL match, cheap name/college fingerprint filtering, then vector similarity search over embeddings (`pgvector`).
- **Geocodes** venue addresses into lat/lng using Nominatim (free, no API key).
- **Identifies event posters** from page images via a separate LLM call, with optional upload to S3.
- **Orchestrates** the scrape → extract → dedupe pipeline as a Temporal workflow, so individual page failures retry independently without restarting the whole run.
- **Serves** results through a FastAPI backend with filtering, search, and pagination.

## Tech stack

- **API**: FastAPI, Uvicorn
- **Orchestration**: Temporal
- **Database**: PostgreSQL + `pgvector` (tested against Supabase)
- **LLM**: Gemini, called through `instructor` via the OpenAI-compatible endpoint
- **Scraping**: `crawl4ai` (primary, Playwright-based), `firecrawl-py` (optional fallback)
- **Embeddings**: `sentence-transformers` (`all-MiniLM-L6-v2`, local — no API key needed)
- **Geocoding**: `geopy` / Nominatim

## Prerequisites

- Python 3.11+
- Rust (some dependencies may build from source on Windows — `winget install Rustlang.Rustup`)
- A Supabase project (or any Postgres instance with the `vector` extension enabled)
- A Gemini API key (Google AI Studio)

Docker is **not** required — this project doesn't use it.

## Setup

1. **Clone and create a virtual environment**
   ```bash
   git clone <your-repo-url>
   cd Event_Scrapper
   python -m venv .venv
   .\.venv\Scripts\activate   # Windows
   pip install -r requirements.txt
   ```

2. **Install Playwright browser binaries** (needed by `crawl4ai`)
   ```bash
   crawl4ai-setup
   # or: python -m playwright install chromium
   ```

3. **Install Temporal CLI**
   ```powershell
   .\install_temporal.ps1
   ```

4. **Configure environment variables**

   Copy `.env.example` to `.env` and fill in:
   ```
   DATABASE_URL=<your Supabase/Postgres connection string>
   GEMINI_API_KEY=<your Gemini API key>
   LLM_MODEL=gemini-1.5-flash
   ```
   `FIRECRAWL_API_KEY` and the `AWS_*` S3 variables are optional — the app degrades gracefully without them (fallback scraper and poster uploads simply won't be available).

5. **Enable `pgvector` on your database.** In Supabase: Database → Extensions → enable `vector`.

6. **Start Temporal**
   ```bash
   temporal server start-dev
   ```

7. **Start the worker and API server** (separate terminals, both with the venv active)
   ```bash
   python worker.py
   uvicorn app.main:app --reload
   ```
   Database tables are created automatically on API server startup.

8. Open **http://localhost:8000/docs** to explore the API.

See `Setup_Guide_updated.md` for a more detailed walkthrough.

## API

| Endpoint | Description |
|---|---|
| `GET /events` | List events, with optional `event_type`, `college`, `skip`, `limit` filters |
| `GET /events/search?q=` | Search events by name or college |
| `GET /events/{event_id}` | Fetch a single event |
| `POST /events/trigger-scrape` | Intended to kick off the Temporal scrape workflow |
| `GET /health` | Health check |

> **Note:** `POST /events/trigger-scrape` is currently a placeholder — it returns a static message and does not yet call the Temporal client to start `ScrapeAllWorkflow`. To run a scrape today, trigger the workflow directly (e.g. via the Temporal CLI/Web UI or a short script using `temporalio.client.Client`) rather than this endpoint.

## Project structure

```
├── app/
│   ├── main.py              # FastAPI app, lifespan DB init
│   └── routes/events.py     # API endpoints
├── scrapers/                 # One scraper per platform
├── activities.py             # Temporal activities (discover, scrape, process)
├── workflows.py              # Temporal workflow definitions
├── worker.py                 # Temporal worker entrypoint
├── llm_normalizer.py         # LLM-based extraction (Gemini via instructor)
├── deduplication.py          # 3-stage dedup pipeline
├── embedding.py              # Sentence-transformer embeddings
├── geocoding.py               # Nominatim geocoding
├── poster_handler.py         # Poster image extraction + optional S3 upload
├── schemas.py                 # Pydantic extraction schemas
├── database_models.py         # SQLAlchemy models
├── db.py                      # DB engine/session, init_db()
├── config.py                   # Settings (env-driven)
└── tests/
```

## Known limitations

- `POST /events/trigger-scrape` doesn't yet wire up to the Temporal client (see above).
- Deduplication relies on a fixed cosine-similarity threshold (`dedup_similarity_threshold`, default `0.92`) — may need tuning based on real data.
- No Alembic migrations are set up yet, despite `alembic` being in `requirements.txt`; schema changes currently require dropping/recreating tables.

## License

Not yet specified — add a `LICENSE` file if you intend to open-source this.
