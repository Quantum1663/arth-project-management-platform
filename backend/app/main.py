"""
Application entry point.

This file only wires things together: logging, CORS, request logging,
exception handlers and routers. No business logic lives here.
"""
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.routers import activity, attachments, auth, dashboard, projects, realtime, tasks, users

setup_logging()
logger = logging.getLogger("app.request")

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Lightweight Jira/Trello-style project management API with policy-based access control.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log every request with a short id and how long it took."""
    request_id = uuid.uuid4().hex[:8]
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    logger.info(
        "[%s] %s %s -> %s (%.1f ms)",
        request_id, request.method, request.url.path, response.status_code, duration_ms,
    )
    response.headers["X-Request-ID"] = request_id
    return response


register_exception_handlers(app)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(dashboard.router)
app.include_router(activity.router)
app.include_router(realtime.router)
app.include_router(attachments.router)


@app.get("/api/health", tags=["Health"])
def health():
    return {"success": True, "message": "ok", "data": {"environment": settings.ENVIRONMENT}}
