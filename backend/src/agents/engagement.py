"""EngagementAgent: Generates MCQs, Mains questions, and discussion prompts."""

import json
import logging

from src.agents.base import BaseAgent, AgentResult
from src.config import settings
from src.prompts.engagement import SYSTEM_PROMPT, ENGAGEMENT_USER_PROMPT

logger = logging.getLogger(__name__)


class EngagementAgent(BaseAgent):
    """Generates engagement items (MCQ, Mains Q, discussion prompt) per mapped article."""

    async def execute(self, **kwargs) -> AgentResult:
        # Load content pieces generated in this run to find source articles
        pieces_result = (
            self.db.table("ca_content_pieces")
            .select("id, source_article_ids, gs_paper, syllabus_tags, title")
            .eq("pipeline_run_id", self.run_id)
            .eq("content_format", "tweet")  # Use tweet pieces as anchor (one per article)
            .execute()
        )
        if not pieces_result.data:
            return AgentResult(success=True, stats={"engagement_items": 0})

        # Deduplicate by article — one engagement set per article
        seen_articles = set()
        unique_pieces = []
        for piece in pieces_result.data:
            article_ids = piece.get("source_article_ids", [])
            key = tuple(sorted(article_ids))
            if key not in seen_articles:
                seen_articles.add(key)
                unique_pieces.append(piece)

        total_items = 0
        errors = []

        for piece in unique_pieces:
            article_ids = piece.get("source_article_ids", [])
            if not article_ids:
                continue

            # Fetch article for context
            article = (
                self.db.table("articles")
                .select("title, content")
                .eq("id", article_ids[0])
                .single()
                .execute()
            )

            try:
                items = self._generate_engagement(
                    title=article.data.get("title", piece.get("title", "")),
                    content=article.data.get("content", "")[:1500],
                    gs_paper=piece.get("gs_paper", "General"),
                    syllabus_tags=piece.get("syllabus_tags", []),
                    content_piece_id=piece["id"],
                    article_ids=article_ids,
                )
                total_items += items
            except Exception as e:
                msg = f"Error generating engagement for piece {piece['id']}: {e}"
                logger.error(msg)
                errors.append(msg)

        return AgentResult(
            success=len(errors) == 0,
            stats={"engagement_items": total_items},
            errors=errors,
        )

    def _generate_engagement(
        self,
        title: str,
        content: str,
        gs_paper: str,
        syllabus_tags: list[str],
        content_piece_id: str,
        article_ids: list[str],
    ) -> int:
        """Generate engagement items for one article. Returns count of items created."""
        user_prompt = ENGAGEMENT_USER_PROMPT.format(
            title=title,
            summary=content,
            gs_paper=gs_paper,
            syllabus_tags=json.dumps(syllabus_tags),
        )

        result = self.call_llm_json(
            system=SYSTEM_PROMPT,
            user=user_prompt,
            temperature=0.5,
        )

        count = 0

        # MCQ
        if "mcq" in result:
            mcq = result["mcq"]
            self.db.table("ca_engagement_items").insert({
                "content_piece_id": content_piece_id,
                "pipeline_run_id": self.run_id,
                "item_type": "mcq",
                "target_platforms": ["twitter", "instagram"],
                "question_text": mcq.get("question_text", ""),
                "options": mcq.get("options", []),
                "answer_explanation": mcq.get("answer_explanation", ""),
                "difficulty": mcq.get("difficulty", "moderate"),
                "syllabus_tags": syllabus_tags,
                "gs_paper": gs_paper,
                "source_article_ids": article_ids,
            }).execute()
            count += 1

        # Mains question
        if "mains_question" in result:
            mains = result["mains_question"]
            self.db.table("ca_engagement_items").insert({
                "content_piece_id": content_piece_id,
                "pipeline_run_id": self.run_id,
                "item_type": "mains_question",
                "target_platforms": ["twitter", "youtube"],
                "question_text": mains.get("question_text", ""),
                "options": {
                    "word_limit": mains.get("word_limit", 250),
                    "marks": mains.get("marks", 15),
                    "key_points": mains.get("key_points", []),
                },
                "difficulty": mains.get("difficulty", "hard"),
                "syllabus_tags": syllabus_tags,
                "gs_paper": gs_paper,
                "source_article_ids": article_ids,
            }).execute()
            count += 1

        # Discussion prompt
        if "discussion_prompt" in result:
            disc = result["discussion_prompt"]
            self.db.table("ca_engagement_items").insert({
                "content_piece_id": content_piece_id,
                "pipeline_run_id": self.run_id,
                "item_type": "discussion_prompt",
                "target_platforms": ["twitter", "instagram", "youtube"],
                "question_text": disc.get("question_text", ""),
                "options": {"context": disc.get("context", "")},
                "difficulty": disc.get("difficulty", "easy"),
                "syllabus_tags": syllabus_tags,
                "gs_paper": gs_paper,
                "source_article_ids": article_ids,
            }).execute()
            count += 1

        return count
