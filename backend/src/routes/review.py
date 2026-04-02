"""Review and engagement routes."""

from fastapi import APIRouter, Query

from src.db import get_supabase
from src.models.engagement import EngagementItemUpdate

router = APIRouter(prefix="/api", tags=["review"])


@router.get("/engagement")
async def list_engagement_items(
    item_type: str | None = None,
    status: str | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
):
    """List engagement items."""
    db = get_supabase()
    query = db.table("ca_engagement_items").select("*")

    if item_type:
        query = query.eq("item_type", item_type)
    if status:
        query = query.eq("status", status)

    query = query.order("created_at", desc=True).range(offset, offset + limit - 1)
    result = query.execute()
    return result.data


@router.patch("/engagement/{item_id}")
async def update_engagement_item(item_id: str, update: EngagementItemUpdate):
    """Update an engagement item."""
    db = get_supabase()
    update_data = update.model_dump(exclude_none=True)
    result = (
        db.table("ca_engagement_items")
        .update(update_data)
        .eq("id", item_id)
        .execute()
    )
    return result.data[0] if result.data else None
