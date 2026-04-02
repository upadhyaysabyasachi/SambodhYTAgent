from datetime import datetime
from pydantic import BaseModel


class ArticleInsert(BaseModel):
    title: str
    content: str
    source: str
    url: str
    section: str | None = None
    is_political: bool = False
    scraped_at: str | None = None
    metadata: dict | None = None


class ArticleProcessingInsert(BaseModel):
    article_id: str
    pipeline_run_id: str
    processing_status: str = "fetched"


class ArticleResponse(BaseModel):
    id: str
    title: str
    source: str
    url: str
    section: str | None = None
    scraped_at: str | None = None
    created_at: str


class ArticleProcessingResponse(BaseModel):
    id: str
    article_id: str
    relevance_score: float | None = None
    is_relevant: bool
    processing_status: str
    ai_summary: str | None = None
    extracted_topics: list[str] = []
    created_at: str
