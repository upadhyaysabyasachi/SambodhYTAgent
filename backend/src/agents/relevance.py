"""RelevanceAgent: Filters articles for UPSC relevance using Claude."""

import json
import logging
from datetime import datetime, timezone

from src.agents.base import BaseAgent, AgentResult
from src.config import settings
from src.prompts.relevance import SYSTEM_PROMPT, BATCH_USER_PROMPT

logger = logging.getLogger(__name__)

BATCH_SIZE = 20  # Articles per LLM call


class RelevanceAgent(BaseAgent):
    """Scores articles for UPSC relevance and updates ca_article_processing."""

    async def execute(self, **kwargs) -> AgentResult:
        # Get all unscored articles for this pipeline run (paginated to avoid 1000-row limit)
        processing_records = []
        page_size = 500
        offset = 0
        while True:
            result = (
                self.db.table("ca_article_processing")
                .select("id, article_id")
                .eq("pipeline_run_id", self.run_id)
                .eq("processing_status", "fetched")
                .range(offset, offset + page_size - 1)
                .execute()
            )
            if not result.data:
                break
            processing_records.extend(result.data)
            if len(result.data) < page_size:
                break
            offset += page_size

        if not processing_records:
            return AgentResult(success=True, stats={"articles_scored": 0})

        # Build lookup from article_id -> processing record id
        article_ids = [r["article_id"] for r in processing_records]
        proc_by_article = {r["article_id"]: r["id"] for r in processing_records}

        # Fetch article content in DB-safe batches (max 100 per query)
        DB_BATCH = 100
        articles_by_id = {}
        for j in range(0, len(article_ids), DB_BATCH):
            chunk = article_ids[j : j + DB_BATCH]
            articles_result = (
                self.db.table("articles")
                .select("id, title, content, source, section")
                .in_("id", chunk)
                .execute()
            )
            for a in articles_result.data:
                articles_by_id[a["id"]] = a

        # Process in LLM batches
        total_scored = 0
        total_relevant = 0
        errors = []

        for i in range(0, len(article_ids), BATCH_SIZE):
            batch_ids = article_ids[i : i + BATCH_SIZE]
            batch_articles = []

            for aid in batch_ids:
                article = articles_by_id.get(aid)
                if not article:
                    continue
                # Truncate content for cost efficiency
                content_preview = (article.get("content") or "")[:800]
                batch_articles.append({
                    "article_id": aid,
                    "title": article.get("title", ""),
                    "content_preview": content_preview,
                    "source": article.get("source", ""),
                    "section": article.get("section", ""),
                })

            if not batch_articles:
                continue

            try:
                scored = self._score_batch(batch_articles)
                for item in scored:
                    proc_id = proc_by_article.get(item.get("article_id"))
                    if not proc_id:
                        continue

                    try:
                        score = float(item.get("score", 0))
                    except (TypeError, ValueError):
                        score = 0.0

                    is_relevant = item.get("is_relevant", score >= settings.relevance_threshold)
                    topics = item.get("topics", [])
                    if not isinstance(topics, list):
                        topics = []

                    self.db.table("ca_article_processing").update({
                        "relevance_score": score,
                        "is_relevant": bool(is_relevant),
                        "relevance_reasoning": str(item.get("reasoning", ""))[:1000],
                        "extracted_topics": topics,
                        "processing_status": "scored",
                        "processed_at": datetime.now(timezone.utc).isoformat(),
                    }).eq("id", proc_id).execute()

                    total_scored += 1
                    if is_relevant:
                        total_relevant += 1

            except Exception as e:
                msg = f"Error scoring batch starting at index {i}: {e}"
                logger.error(msg)
                errors.append(msg)
                # Mark failed articles
                for aid in batch_ids:
                    proc_id = proc_by_article.get(aid)
                    if proc_id:
                        self.db.table("ca_article_processing").update({
                            "processing_status": "failed",
                            "error_message": str(e),
                        }).eq("id", proc_id).execute()

        return AgentResult(
            success=len(errors) == 0,
            stats={
                "articles_scored": total_scored,
                "articles_relevant": total_relevant,
                "articles_irrelevant": total_scored - total_relevant,
            },
            errors=errors,
        )

    def _score_batch(self, articles: list[dict]) -> list[dict]:
        """Score a batch of articles using Claude."""
        articles_json = json.dumps(articles, indent=2)
        user_prompt = BATCH_USER_PROMPT.format(
            count=len(articles),
            articles_json=articles_json,
        )

        response = self.call_llm_json(
            system=SYSTEM_PROMPT,
            user=user_prompt,
            temperature=0.2,
        )

        return response.get("results", [])
