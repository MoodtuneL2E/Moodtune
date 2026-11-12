from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from models.database import init_db
from routes.mood_routes import router as mood_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("moodtune")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager: initialize database and resources on startup."""
    logger.info("Initializing MoodTune database...")
    init_db()
    logger.info("MoodTune API initialized and ready.")
    yield
    logger.info("MoodTune API shutting down.")


app = FastAPI(
    title="MoodTune API",
    description=(
        "Backend API for MoodTune: Detects emotions from user feelings, finds uncommon "
        "thematic songs, resolves in-app playable audio (Audius / YouTube), and evaluates "
        "whether the listener feels better."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Enable CORS so Streamlit (default port 8501) or web clients can call the API freely
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(mood_router)


@app.get("/", tags=["General"])
def root():
    return {
        "service": "MoodTune API",
        "version": "1.0.0",
        "status": "online",
        "documentation": "/docs",
        "endpoints": {
            "recommend": "POST /api/mood/recommend",
            "next_song": "POST /api/mood/next",
            "feedback": "POST /api/mood/feedback",
            "sessions": "GET /api/mood/sessions",
            "health": "GET /api/health",
        },
    }


@app.get("/api/health", tags=["General"])
def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)

