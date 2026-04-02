"""Sambodh IAS Content Agent - FastAPI Application."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.routes import articles, content, pipeline, publish, review

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)-25s | %(levelname)-7s | %(message)s",
)

app = FastAPI(
    title="Sambodh IAS Content Agent",
    description="AI-powered content creation pipeline for UPSC-focused social media",
    version="0.1.0",
)

# CORS for dashboard (allow any localhost port)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://localhost:\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(pipeline.router)
app.include_router(articles.router)
app.include_router(content.router)
app.include_router(review.router)
app.include_router(publish.router)


@app.get("/")
async def root():
    return {"service": "Sambodh IAS Content Agent", "version": "0.1.0"}


@app.get("/api/stats/today")
async def today_stats():
    """Quick overview of today's pipeline activity."""
    from datetime import date

    from src.db import get_supabase

    db = get_supabase()
    today = date.today().isoformat()

    runs = (
        db.table("ca_pipeline_runs")
        .select("id, status, stats, created_at")
        .gte("created_at", today)
        .order("created_at", desc=True)
        .execute()
    )

    processing = (
        db.table("ca_article_processing")
        .select("id, is_relevant, processing_status")
        .gte("created_at", today)
        .execute()
    )

    content_pieces = (
        db.table("ca_content_pieces")
        .select("id, platform, status")
        .gte("created_at", today)
        .execute()
    )

    relevant_count = sum(1 for p in processing.data if p.get("is_relevant"))

    return {
        "date": today,
        "pipeline_runs": len(runs.data),
        "latest_run": runs.data[0] if runs.data else None,
        "articles_processed": len(processing.data),
        "articles_relevant": relevant_count,
        "content_pieces": len(content_pieces.data),
        "content_by_platform": _count_by(content_pieces.data, "platform"),
        "content_by_status": _count_by(content_pieces.data, "status"),
    }


def _count_by(items: list[dict], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        val = item.get(key, "unknown")
        counts[val] = counts.get(val, 0) + 1
    return counts
