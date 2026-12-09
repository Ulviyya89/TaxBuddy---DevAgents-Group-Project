"""TaxBuddy API entry point. Run with ``./scripts/dev`` (docs at http://localhost:8000/docs).

On startup it creates missing tables and starts the scheduled alerts job
(every ``ALERTS_INTERVAL_MINUTES``, default 60; ``0`` turns it off).
"""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.ai_routes import router as ai_router
from app.api.auth_routes import router as auth_router
from app.api.dashboard_routes import router as dashboard_router
from app.api.ml_routes import router as ml_router
from app.api.profile_routes import router as profile_router
from app.api.status_routes import router as status_router
from app.api.transaction_routes import router as transaction_router
from app.db.database import get_engine, get_sessionmaker, init_db
from app.jobs.alerts import generate_all_alerts

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("taxbuddy")


def run_alerts_job() -> None:
    generate_all_alerts(get_sessionmaker())


async def alerts_schedule(minutes: float) -> None:
    """Run the alerts job now and then every ``minutes``; a failed run is logged, not fatal."""
    while True:
        try:
            await asyncio.to_thread(run_alerts_job)
        except Exception:
            log.exception("scheduled alerts job failed")
        await asyncio.sleep(minutes * 60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    minutes = float(os.getenv("ALERTS_INTERVAL_MINUTES", "60"))
    task = asyncio.create_task(alerts_schedule(minutes)) if minutes > 0 else None
    yield
    if task:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="TaxBuddy API", version="1.0.0", lifespan=lifespan)
_cors_origins = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
for router in (
    auth_router,
    profile_router,
    transaction_router,
    dashboard_router,
    ai_router,
    ml_router,
    status_router,
):
    app.include_router(router)


@app.get("/health", tags=["health"])
def health() -> JSONResponse:
    """Liveness check for local runs and CI: the API is up and the database answers."""
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        log.exception("health check: database unreachable")
        return JSONResponse(status_code=503, content={"status": "degraded", "database": "unreachable"})
    return JSONResponse({"status": "ok", "database": "ok"})


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Log unexpected errors and return a readable message instead of a stack trace."""
    log.exception("unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on our side."})
