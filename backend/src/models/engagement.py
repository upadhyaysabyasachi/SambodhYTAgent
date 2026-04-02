from pydantic import BaseModel


class EngagementItemResponse(BaseModel):
    id: str
    content_piece_id: str | None = None
    item_type: str
    target_platforms: list[str] = []
    question_text: str
    options: dict | list | None = None
    answer_explanation: str | None = None
    difficulty: str
    syllabus_tags: list[str] = []
    gs_paper: str | None = None
    status: str
    created_at: str


class EngagementItemUpdate(BaseModel):
    question_text: str | None = None
    options: dict | list | None = None
    answer_explanation: str | None = None
    status: str | None = None
