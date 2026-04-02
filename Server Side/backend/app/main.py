"""
IAA Indoor Air Quality — Server-side Application
==================================================
FastAPI app with MQTT ingestion, REST API, mould analysis, and notifications.
"""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.database import engine
from app.models import Base
from app.mqtt_client import start_mqtt, stop_mqtt
from app.scheduler import aggregate_hourly, aggregate_daily, run_all_assessments, compute_rankings
from app.routers import devices, readings, analysis, notifications, owner

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger("main")

scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    # Create all ORM tables (idempotent — safe if tables already exist)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database schema verified / created")

    # Start MQTT subscriber
    start_mqtt()
    logger.info("MQTT subscriber started")

    # Schedule recurring jobs
    scheduler.add_job(aggregate_hourly, "interval", minutes=30, id="hourly_agg")
    scheduler.add_job(aggregate_daily, "cron", hour=0, minute=15, id="daily_agg")
    scheduler.add_job(run_all_assessments, "cron", hour=1, minute=0, id="daily_assessment")
    scheduler.add_job(compute_rankings, "cron", hour=1, minute=30, id="daily_ranking")
    scheduler.start()
    logger.info("Scheduler started with 4 jobs")

    yield

    # Shutdown
    scheduler.shutdown(wait=False)
    stop_mqtt()
    logger.info("Shutdown complete")


app = FastAPI(
    title="IAA Indoor Air Quality Server",
    description="Receives sensor telemetry from Raspberry Pi devices, analyses mould/damp risk, "
                "and provides notifications and rankings for multiple homes.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow web dashboard and mobile app
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(devices.router)
app.include_router(readings.router)
app.include_router(analysis.router)
app.include_router(notifications.router)
app.include_router(owner.router)


@app.get("/", tags=["Health"])
async def root():
    return {
        "service": "IAA Indoor Air Quality Server",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "ok"}
