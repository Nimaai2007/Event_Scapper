# Event Scrapper — Setup Guide (Updated)

Reflects the current project state: Gemini as the LLM (no OpenAI key needed), the `install_temporal.ps1` helper script, and the earlier `deduplication.py` fix.

---

### Step 1: Install Prerequisites

You need on your machine:

1. **Python 3.11+**
2. **Rust** (some dependencies may build from source on Windows):
   ```powershell
   winget install Rustlang.Rustup
   ```

Docker Desktop is **not** needed — no Dockerfile/docker-compose exists in the project, and the database step uses Supabase's cloud Postgres.

---

### Step 2: Set Up Your Python Environment

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

Install the Playwright browser binaries needed by `crawl4ai`:

```powershell
crawl4ai-setup
```

If that fails or hangs, fall back to:

```powershell
python -m playwright install chromium
```

---

### Step 3: Install Temporal CLI

Run the included helper script — it downloads `temporal.exe` straight from GitHub releases and drops it into `.venv\Scripts\`, so it's available whenever your venv is active:

```powershell
.\install_temporal.ps1
```

(No separate `winget install` needed — this replaces that step from the original guide.)

---

### Step 4: Configure Environment Variables

Copy `.env.example` to `.env` in the project root, then fill in:

**Required:**
```
DATABASE_URL=<your Supabase connection string>
GEMINI_API_KEY=<your Google AI Studio / Gemini API key>
LLM_MODEL=gemini-1.5-flash
```

You only need a **Gemini key** — the project uses Gemini's OpenAI-compatibility endpoint under the hood (`instructor.from_openai(...)` pointed at `https://generativelanguage.googleapis.com/v1beta/openai/`), so the `openai` Python package is just acting as a client shell. It never talks to OpenAI's actual servers and never needs an OpenAI key. I'd suggest double-checking Google AI Studio for the current valid model name before setting `LLM_MODEL`, since I can't confirm which Gemini model names are live right now.

**Optional — leave blank if you don't have them:**
- `FIRECRAWL_API_KEY` — fallback scraper for sites that block `crawl4ai`. Without it, just those specific sites fail to scrape.
- `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` / `AWS_S3_BUCKET` / `AWS_S3_REGION` — poster image uploads. Without them, posters just don't upload; nothing else breaks.

**Ignore/remove if present:**
- `DIRECT_URL` — not read anywhere in the code (`config.py`'s `Settings` class has no field for it). Harmless if left in `.env`, but does nothing.

---

### Step 5: Set Up Supabase (Database)

1. Go to [supabase.com](https://supabase.com), sign in, click **New Project**.
2. Once created: **Settings → Database → Connection String → URI** → copy it into `.env` as `DATABASE_URL`, replacing `[YOUR-PASSWORD]`.
3. **Enable pgvector manually**: **Database → Extensions** → search `vector` → enable. The app also tries `CREATE EXTENSION IF NOT EXISTS vector;` on startup, but I'm not fully certain that always succeeds on every Supabase plan/pooler setup — enabling it here first avoids relying on that.

---

### Step 6: Start Temporal

New terminal:
```powershell
temporal server start-dev
```
Leave running. `worker.py` connects to `localhost:7233`, which this starts.

---

### Step 7: Start the Worker and API Server

Two more terminals, both with `.venv` activated.

**Worker:**
```powershell
python worker.py
```

**API server** (also auto-creates DB tables on startup — no separate init command needed):
```powershell
uvicorn app.main:app --reload
```

---

### Step 8: Test It

1. Open **http://localhost:8000/docs**.
2. `POST /events/trigger-scrape` → Try it out → Execute.
3. Watch the `worker.py` terminal for logs.
4. `GET /events` to see results.

---

### Notes / stray files

- `package.json` (with only `prisma` listed) has no matching `.prisma` schema and nothing in the Python code references it — safe to ignore or delete, it has no effect on setup.
