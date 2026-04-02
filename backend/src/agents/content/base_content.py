"""Base class for platform-specific content generation agents."""

import logging
from abc import abstractmethod

from src.agents.base import BaseAgent, AgentResult
from src.config import settings

logger = logging.getLogger(__name__)


class BaseContentAgent(BaseAgent):
    """Shared logic for content generation agents."""

    platform: str  # Override in subclass: 'twitter', 'youtube', 'instagram'

    async def execute(self, **kwargs) -> AgentResult:
        # Load all mapped articles for this pipeline run
        mapped_articles = self._load_mapped_articles()
        if not mapped_articles:
            return AgentResult(success=True, stats={f"{self.platform}_pieces": 0})

        total_pieces = 0
        errors = []

        for article_data in mapped_articles:
            try:
                pieces = self.generate_content(article_data)
                for piece in pieces:
                    self.db.table("ca_content_pieces").insert({
                        "pipeline_run_id": self.run_id,
                        "platform": self.platform,
                        "content_format": piece["content_format"],
                        "status": "draft",
                        "title": piece.get("title"),
                        "content_body": piece["content_body"],
                        "gs_paper": article_data.get("gs_paper"),
                        "syllabus_tags": article_data.get("syllabus_tags", []),
                        "source_article_ids": [article_data["article_id"]],
                        "ai_model": settings.openai_model,
                    }).execute()
                    total_pieces += 1

            except Exception as e:
                msg = f"Error generating {self.platform} content for article {article_data['article_id']}: {e}"
                logger.error(msg)
                errors.append(msg)

        return AgentResult(
            success=len(errors) == 0,
            stats={f"{self.platform}_pieces": total_pieces},
            errors=errors,
        )

    def _load_mapped_articles(self) -> list[dict]:
        """Load all mapped articles with their summaries and syllabus data."""
        proc_result = (
            self.db.table("ca_article_processing")
            .select("id, article_id, ai_summary, extracted_topics")
            .eq("pipeline_run_id", self.run_id)
            .eq("processing_status", "mapped")
            .range(0, 999)
            .execute()
        )
        if not proc_result.data:
            return []

        articles_out = []
        for proc in proc_result.data:
            # Get article title
            article = (
                self.db.table("articles")
                .select("title, content")
                .eq("id", proc["article_id"])
                .single()
                .execute()
            )

            # Get syllabus mappings
            mappings = (
                self.db.table("ca_syllabus_mappings")
                .select("gs_paper, mapping_reasoning, syllabus_topic_id, concept_id")
                .eq("article_processing_id", proc["id"])
                .execute()
            )

            gs_papers = list({m["gs_paper"] for m in mappings.data if m.get("gs_paper")})
            syllabus_tags = proc.get("extracted_topics", [])

            articles_out.append({
                "processing_id": proc["id"],
                "article_id": proc["article_id"],
                "title": article.data.get("title", ""),
                "content": article.data.get("content", ""),
                "summary": proc.get("ai_summary", ""),
                "gs_paper": gs_papers[0] if gs_papers else None,
                "syllabus_tags": syllabus_tags,
                "key_concepts": [m.get("mapping_reasoning", "") for m in mappings.data],
            })

        return articles_out

    @abstractmethod
    def generate_content(self, article_data: dict) -> list[dict]:
        """Generate platform-specific content pieces. Returns list of {content_format, content_body, title}."""
        pass
