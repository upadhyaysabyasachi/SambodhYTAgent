"""Article browsing routes."""

from fastapi import APIRouter, Query

from src.db import get_supabase

router = APIRouter(prefix="/api/articles", tags=["articles"])


@router.get("")
async def list_articles(
    date: str | None = None,
    source: str | None = None,
    relevant: bool | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
):
    """List articles with optional filters."""
    db = get_supabase()
    query = db.table("articles").select("*")

    if source:
        query = query.eq("source", source)

    query = query.order("scraped_at", desc=True).range(offset, offset + limit - 1)
    result = query.execute()
    return result.data


@router.get("/{article_id}")
async def get_article(article_id: str):
    """Get a single article with its processing metadata."""
    db = get_supabase()
    article = (
        db.table("articles")
        .select("*")
        .eq("id", article_id)
        .single()
        .execute()
    )

    # Get content agent processing data if available
    processing = (
        db.table("ca_article_processing")
        .select("*")
        .eq("article_id", article_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )

    return {
        "article": article.data,
        "processing": processing.data[0] if processing.data else None,
    }
