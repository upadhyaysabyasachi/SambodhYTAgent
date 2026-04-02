"""MapperAgent: Maps relevant articles to UPSC syllabus topics and concepts."""

import json
import logging

from src.agents.base import BaseAgent, AgentResult
from src.prompts.mapping import SYSTEM_PROMPT, MAPPING_USER_PROMPT

logger = logging.getLogger(__name__)


class MapperAgent(BaseAgent):
    """Maps relevant articles to syllabus topics and concepts."""

    async def execute(self, **kwargs) -> AgentResult:
        # Get all scored-but-not-yet-mapped relevant articles (paginated)
        processing_records = []
        page_size = 500
        offset = 0
        while True:
            result = (
                self.db.table("ca_article_processing")
                .select("id, article_id, extracted_topics")
                .eq("pipeline_run_id", self.run_id)
                .eq("processing_status", "scored")
                .eq("is_relevant", True)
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
            return AgentResult(success=True, stats={"articles_mapped": 0})

        # Load syllabus topics and concepts from DB (cached for the run)
        syllabus_topics = self._load_syllabus_topics()
        concepts = self._load_concepts()

        # Build valid ID sets for FK validation
        valid_topic_ids = {t["id"] for t in syllabus_topics}
        valid_concept_ids = {c["id"] for c in concepts}

        # Fetch article content in batches (avoid PostgREST payload limits)
        article_ids = [r["article_id"] for r in processing_records]
        articles_by_id = {}
        DB_BATCH = 50
        for j in range(0, len(article_ids), DB_BATCH):
            chunk = article_ids[j : j + DB_BATCH]
            articles_result = (
                self.db.table("articles")
                .select("id, title, content")
                .in_("id", chunk)
                .execute()
            )
            for a in articles_result.data:
                articles_by_id[a["id"]] = a

        total_mapped = 0
        total_mappings = 0
        errors = []

        for proc_record in processing_records:
            article = articles_by_id.get(proc_record["article_id"])
            if not article:
                continue

            try:
                mapping_result = self._map_article(
                    article=article,
                    proc_record=proc_record,
                    syllabus_topics=syllabus_topics,
                    concepts=concepts,
                )

                # Insert syllabus mappings
                gs_paper = mapping_result.get("gs_paper")
                for mapping in mapping_result.get("mappings", []):
                    mapping_row = {
                        "article_processing_id": proc_record["id"],
                        "mapping_confidence": mapping.get("confidence", 0.5),
                        "mapping_reasoning": mapping.get("reasoning", ""),
                        "gs_paper": gs_paper,
                    }

                    if mapping["type"] == "syllabus_topic":
                        if mapping["id"] not in valid_topic_ids:
                            continue  # Skip hallucinated IDs
                        mapping_row["syllabus_topic_id"] = mapping["id"]
                    elif mapping["type"] == "concept":
                        if mapping["id"] not in valid_concept_ids:
                            continue  # Skip hallucinated IDs
                        mapping_row["concept_id"] = mapping["id"]
                    else:
                        continue

                    self.db.table("ca_syllabus_mappings").insert(mapping_row).execute()
                    total_mappings += 1

                # Update processing record
                ai_summary = mapping_result.get("ai_summary", "")
                self.db.table("ca_article_processing").update({
                    "processing_status": "mapped",
                    "ai_summary": ai_summary,
                }).eq("id", proc_record["id"]).execute()

                total_mapped += 1

            except Exception as e:
                msg = f"Error mapping article {proc_record['article_id']}: {e}"
                logger.error(msg)
                errors.append(msg)
                self.db.table("ca_article_processing").update({
                    "processing_status": "failed",
                    "error_message": str(e),
                }).eq("id", proc_record["id"]).execute()

        return AgentResult(
            success=len(errors) == 0,
            stats={
                "articles_mapped": total_mapped,
                "syllabus_mappings_created": total_mappings,
            },
            errors=errors,
        )

    def _load_syllabus_topics(self) -> list[dict]:
        """Load all syllabus topics (lightweight, no embeddings)."""
        result = (
            self.db.table("syllabus_topics")
            .select("id, topic, category, description, keywords")
            .execute()
        )
        return result.data

    def _load_concepts(self) -> list[dict]:
        """Load all concepts (lightweight)."""
        result = (
            self.db.table("concepts")
            .select("id, concept_id, name, subject, topic, subtopic, difficulty_level")
            .execute()
        )
        return result.data

    def _map_article(
        self,
        article: dict,
        proc_record: dict,
        syllabus_topics: list[dict],
        concepts: list[dict],
    ) -> dict:
        """Map a single article to syllabus using Claude."""
        # Truncate content for prompt
        content_summary = (article.get("content") or "")[:1500]

        # Format syllabus topics for prompt (id + name only to save tokens)
        topics_for_prompt = [
            {"id": t["id"], "topic": t["topic"], "category": t.get("category", "")}
            for t in syllabus_topics
        ]

        # Format concepts for prompt
        concepts_for_prompt = [
            {"id": c["id"], "name": c["name"], "subject": c.get("subject", ""), "topic": c.get("topic", "")}
            for c in concepts
        ]

        user_prompt = MAPPING_USER_PROMPT.format(
            title=article.get("title", ""),
            summary=content_summary,
            topics=json.dumps(proc_record.get("extracted_topics", [])),
            suggested_gs_paper=", ".join(proc_record.get("extracted_topics", [])[:3]),
            syllabus_topics_json=json.dumps(topics_for_prompt, indent=2),
            concepts_json=json.dumps(concepts_for_prompt, indent=2),
        )

        return self.call_llm_json(
            system=SYSTEM_PROMPT,
            user=user_prompt,
            temperature=0.2,
        )
