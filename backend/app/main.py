"""
Mega AI — FastAPI Application Entry Point

Real-Time Face Detection Video Streaming System.
Provides REST API and WebSocket endpoints for video processing.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import init_db
from app.api.endpoints import router as api_router
from app.api.websocket import ws_router
from app.utils.errors import MegaAIError

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events."""
    # Startup
    logger.info("Starting Mega AI v%s", settings.API_VERSION)
    init_db()
    logger.info("Database initialized")
    yield
    # Shutdown
    logger.info("Shutting down Mega AI")


app = FastAPI(
    title="Mega AI",
    description=(
        "Real-Time Face Detection Video Streaming System. "
        "Upload videos, stream processed output with face bounding boxes, "
        "and retrieve ROI data via REST API."
    ),
    version=settings.API_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ─── CORS Middleware ────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Global Exception Handler ──────────────────────────────────────────────


@app.exception_handler(MegaAIError)
async def mega_ai_error_handler(request: Request, exc: MegaAIError):
    """Handle custom application exceptions without leaking internals."""
    logger.warning("Application error: %s (status=%d)", exc.message, exc.status_code)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.message, "status_code": exc.status_code},
    )


@app.exception_handler(Exception)
async def generic_error_handler(request: Request, exc: Exception):
    """Catch-all handler that prevents internal details from leaking."""
    logger.error("Unhandled exception: %s", exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "status_code": 500},
    )


# ─── Include Routers ───────────────────────────────────────────────────────

app.include_router(api_router)
app.include_router(ws_router)


# ─── Root Endpoint ──────────────────────────────────────────────────────────


@app.get("/", tags=["root"])
async def root():
    """API root — returns service info and available endpoints."""
    return {
        "service": "Mega AI",
        "version": settings.API_VERSION,
        "description": "Real-Time Face Detection Video Streaming System",
        "endpoints": {
            "upload_video": "POST /api/v1/video/upload",
            "stream_video": "GET /api/v1/video/stream/{session_id}",
            "roi_data": "GET /api/v1/roi/{session_id}",
            "sessions": "GET /api/v1/sessions",
            "health": "GET /api/v1/health",
            "websocket": "WS /ws/video/stream",
            "docs": "GET /docs",
        },
    }


# ─── Direct Run ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
