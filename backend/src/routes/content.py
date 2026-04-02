"""Content piece routes for dashboard."""

from fastapi import APIRouter, Query

from src.db import get_supabase
from src.models.content import ContentPieceUpdate

router = APIRouter(prefix="/api/content", tags=["content"])


@router.get("")
async def list_content(
    platform: str | None = None,
    status: str | None = None,
    gs_paper: str | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
):
    """List content pieces with filters."""
    db = get_supabase()
    query = db.table("ca_content_pieces").select("*")

    if platform:
        query = query.eq("platform", platform)
    if status:
        query = query.eq("status", status)
    if gs_paper:
        query = query.eq("gs_paper", gs_paper)

    query = query.order("created_at", desc=True).range(offset, offset + limit - 1)
    result = query.execute()
    return result.data


@router.get("/{content_id}")
async def get_content(content_id: str):
    """Get a content piece with its version history."""
    db = get_supabase()
    piece = (
        db.table("ca_content_pieces")
        .select("*")
        .eq("id", content_id)
        .single()
        .execute()
    )
    versions = (
        db.table("ca_content_versions")
        .select("*")
        .eq("content_piece_id", content_id)
        .order("version_number", desc=True)
        .execute()
    )
    return {"piece": piece.data, "versions": versions.data}


@router.patch("/{content_id}")
async def update_content(content_id: str, update: ContentPieceUpdate):
    """Update a content piece. Creates a version record."""
    db = get_supabase()

    # Get current content for versioning
    current = (
        db.table("ca_content_pieces")
        .select("title, content_body")
        .eq("id", content_id)
        .single()
        .execute()
    )

    # Get latest version number
    latest_version = (
        db.table("ca_content_versions")
        .select("version_number")
        .eq("content_piece_id", content_id)
        .order("version_number", desc=True)
        .limit(1)
        .execute()
    )
    next_version = (latest_version.data[0]["version_number"] + 1) if latest_version.data else 1

    # Save current state as a version
    db.table("ca_content_versions").insert({
        "content_piece_id": content_id,
        "version_number": next_version,
        "edited_by": "human",
        "title": update.title or current.data["title"],
        "content_body": update.content_body or current.data["content_body"],
    }).execute()

    # Apply update
    update_data = update.model_dump(exclude_none=True)
    result = (
        db.table("ca_content_pieces")
        .update(update_data)
        .eq("id", content_id)
        .execute()
    )
    return result.data[0] if result.data else None


@router.post("/{content_id}/approve")
async def approve_content(content_id: str):
    """Approve a content piece for publishing."""
    db = get_supabase()
    result = (
        db.table("ca_content_pieces")
        .update({"status": "approved"})
        .eq("id", content_id)
        .execute()
    )
    return result.data[0] if result.data else None


@router.post("/{content_id}/reject")
async def reject_content(content_id: str):
    """Reject a content piece."""
    db = get_supabase()
    result = (
        db.table("ca_content_pieces")
        .update({"status": "archived"})
        .eq("id", content_id)
        .execute()
    )
    return result.data[0] if result.data else None
