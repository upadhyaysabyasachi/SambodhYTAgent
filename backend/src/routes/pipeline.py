"""Pipeline trigger and status routes."""

import asyncio
from fastapi import APIRouter, BackgroundTasks

from src.db import get_supabase
from src.models.content import PipelineTriggerRequest, PipelineRunResponse
from src.pipeline.orchestrator import PipelineOrchestrator

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


@router.post("/trigger")
async def trigger_pipeline(
    request: PipelineTriggerRequest | None = None,
    background_tasks: BackgroundTasks = None,
):
    """Trigger a pipeline run. Runs in background and returns the run ID immediately."""
    db = get_supabase()
    orchestrator = PipelineOrchestrator(db)

    sources = request.sources if request else None

    # Create a pending run and return immediately
    run_result = (
        db.table("ca_pipeline_runs")
        .insert({
            "status": "pending",
            "triggered_by": "manual",
            "stats": {},
            "error_log": [],
        })
        .execute()
    )
    run_id = run_result.data[0]["id"]

    # Run pipeline in background
    async def _run():
        await orchestrator.run(triggered_by="manual", sources=sources)

    background_tasks.add_task(asyncio.ensure_future, _run())

    return {"run_id": run_id, "status": "pending", "message": "Pipeline triggered"}


@router.post("/trigger/sync")
async def trigger_pipeline_sync(
    request: PipelineTriggerRequest | None = None,
):
    """Trigger a pipeline run and wait for completion. For testing."""
    db = get_supabase()
    orchestrator = PipelineOrchestrator(db)
    sources = request.sources if request else None
    max_articles = request.max_articles if request else None
    result = await orchestrator.run(triggered_by="manual", sources=sources, max_articles=max_articles)
    return result


@router.get("/runs")
async def list_pipeline_runs(limit: int = 20, offset: int = 0):
    """List recent pipeline runs."""
    db = get_supabase()
    result = (
        db.table("ca_pipeline_runs")
        .select("*")
        .order("created_at", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )
    return result.data


@router.get("/runs/{run_id}")
async def get_pipeline_run(run_id: str):
    """Get details of a specific pipeline run."""
    db = get_supabase()
    result = (
        db.table("ca_pipeline_runs")
        .select("*")
        .eq("id", run_id)
        .single()
        .execute()
    )
    return result.data
