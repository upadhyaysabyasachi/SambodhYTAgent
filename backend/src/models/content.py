from pydantic import BaseModel


class ContentPieceResponse(BaseModel):
    id: str
    platform: str
    content_format: str
    status: str
    title: str | None = None
    content_body: dict
    gs_paper: str | None = None
    syllabus_tags: list[str] = []
    source_article_ids: list[str] = []
    created_at: str


class ContentPieceUpdate(BaseModel):
    title: str | None = None
    content_body: dict | None = None
    status: str | None = None


class PipelineRunResponse(BaseModel):
    id: str
    status: str
    started_at: str | None = None
    completed_at: str | None = None
    stats: dict = {}
    error_log: list = []
    triggered_by: str
    created_at: str


class PipelineTriggerRequest(BaseModel):
    date: str | None = None  # ISO date string, defaults to today
    sources: list[str] | None = None  # filter specific sources
    max_articles: int | None = None  # limit articles processed (overrides config)
