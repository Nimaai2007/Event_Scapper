import contextlib
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db import init_db
from app.routes import events

@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    # Run DB setup on startup
    init_db()
    yield
    # Cleanup on shutdown

app = FastAPI(
    title="College Event Aggregator",
    description="API for accessing college fest and hackathon data.",
    version="1.0.0",
    lifespan=lifespan
)

# Allow CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(events.router, prefix="/events", tags=["Events"])

@app.get("/health")
def health_check():
    return {"status": "ok"}
