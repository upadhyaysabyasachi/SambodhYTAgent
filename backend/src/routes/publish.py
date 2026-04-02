"""Publishing routes."""

from fastapi import APIRouter
from pydantic import BaseModel

from src.db import get_supabase
from src.agents.publisher import PublisherAgent

router = APIRouter(prefix="/api/publish", tags=["publish"])


class PublishRequest(BaseModel):
    platform: str | None = None  # Override platform (twitter/youtube/instagram)
    video_id: str | None = None  # Required for YouTube


@router.post("/{content_id}")
async def publish_content(content_id: str, request: PublishRequest | None = None):
    """Publish a single content piece to a platform."""
    db = get_supabase()
    publisher = PublisherAgent(db, run_id="manual")

    platform = request.platform if request else None
    video_id = request.video_id if request else None

    result = await publisher.execute(
        content_id=content_id,
        platform=platform,
        video_id=video_id,
    )

    return {
        "success": result.success,
        "stats": result.stats,
        "data": result.data,
        "errors": result.errors,
    }


@router.post("/batch")
async def batch_publish():
    """Publish all approved content."""
    db = get_supabase()
    publisher = PublisherAgent(db, run_id="batch")
    result = await publisher.execute()

    return {
        "success": result.success,
        "stats": result.stats,
        "errors": result.errors,
    }


@router.get("/status")
async def publish_status():
    """Get publishing status overview."""
    db = get_supabase()
    publications = (
        db.table("ca_publications")
        .select("*, ca_content_pieces(title, platform, content_format)")
        .order("created_at", desc=True)
        .range(0, 49)
        .execute()
    )
    return publications.data
