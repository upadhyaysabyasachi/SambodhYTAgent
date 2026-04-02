"""APScheduler setup for daily pipeline runs."""

import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from src.config import settings
from src.db import get_supabase
from src.pipeline.orchestrator import PipelineOrchestrator

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


async def run_daily_pipeline():
    """Scheduled job: run the full content agent pipeline."""
    logger.info("Starting scheduled daily pipeline run")
    try:
        db = get_supabase()
        orchestrator = PipelineOrchestrator(db)
        result = await orchestrator.run(triggered_by="scheduled")
        logger.info(f"Pipeline completed: {result.get('status')} — stats: {result.get('stats')}")
    except Exception as e:
        logger.exception(f"Scheduled pipeline run failed: {e}")


def start_scheduler():
    """Start the APScheduler with the configured cron schedule."""
    cron = settings.pipeline_schedule_cron
    parts = cron.split()
    if len(parts) == 5:
        trigger = CronTrigger(
            minute=parts[0],
            hour=parts[1],
            day=parts[2],
            month=parts[3],
            day_of_week=parts[4],
            timezone="Asia/Kolkata",
        )
        scheduler.add_job(run_daily_pipeline, trigger, id="daily_pipeline", replace_existing=True)
        scheduler.start()
        logger.info(f"Scheduler started with cron: {cron} (IST)")
    else:
        logger.warning(f"Invalid cron expression: {cron}, scheduler not started")


def stop_scheduler():
    """Shutdown the scheduler gracefully."""
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Scheduler stopped")
