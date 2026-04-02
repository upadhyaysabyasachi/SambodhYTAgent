"""Pipeline orchestrator: coordinates all agents in sequence."""

import logging
from datetime import datetime, timezone

from supabase import Client

from src.agents.fetcher import FetcherAgent
from src.agents.relevance import RelevanceAgent
from src.agents.mapper import MapperAgent
from src.agents.content import TwitterAgent, YouTubeAgent, InstagramAgent
from src.agents.engagement import EngagementAgent
from src.agents.creative import CreativeAgent

logger = logging.getLogger(__name__)


class PipelineOrchestrator:
    """Runs the full content agent pipeline."""

    def __init__(self, db: Client):
        self.db = db

    async def run(
        self,
        triggered_by: str = "manual",
        sources: list[str] | None = None,
        max_articles: int | None = None,
    ) -> dict:
        """Execute the pipeline. Returns the pipeline run record."""
        # Create pipeline run record
        run_result = (
            self.db.table("ca_pipeline_runs")
            .insert({
                "status": "fetching",
                "triggered_by": triggered_by,
                "started_at": datetime.now(timezone.utc).isoformat(),
                "stats": {},
                "error_log": [],
            })
            .execute()
        )
        run = run_result.data[0]
        run_id = run["id"]
        all_stats = {}
        all_errors = []

        try:
            # Resolve max_articles from param or config
            from src.config import settings
            limit = max_articles if max_articles is not None else settings.max_articles

            # Step 1: Fetch articles
            self._update_status(run_id, "fetching")
            fetcher = FetcherAgent(self.db, run_id)
            fetch_result = await fetcher.execute(sources=sources, max_articles=limit)
            all_stats.update(fetch_result.stats)
            all_errors.extend(fetch_result.errors)

            # Step 2: Relevance filtering
            self._update_status(run_id, "filtering", all_stats)
            relevance_agent = RelevanceAgent(self.db, run_id)
            relevance_result = await relevance_agent.execute()
            all_stats.update(relevance_result.stats)
            all_errors.extend(relevance_result.errors)

            # Step 3: Syllabus mapping
            self._update_status(run_id, "mapping", all_stats)
            mapper = MapperAgent(self.db, run_id)
            mapper_result = await mapper.execute()
            all_stats.update(mapper_result.stats)
            all_errors.extend(mapper_result.errors)

            # Step 4: Content generation (all 3 platforms)
            self._update_status(run_id, "generating", all_stats)
            for AgentClass in (TwitterAgent, YouTubeAgent, InstagramAgent):
                agent = AgentClass(self.db, run_id)
                result = await agent.execute()
                all_stats.update(result.stats)
                all_errors.extend(result.errors)

            # Mark all mapped articles as content_generated
            self.db.table("ca_article_processing").update({
                "processing_status": "content_generated",
            }).eq("pipeline_run_id", run_id).eq("processing_status", "mapped").execute()

            # Step 4.5: Render visual creatives
            self._update_status(run_id, "generating_visuals", all_stats)
            creative = CreativeAgent(self.db, run_id)
            creative_result = await creative.execute()
            all_stats.update(creative_result.stats)
            all_errors.extend(creative_result.errors)

            # Step 5: Engagement generation
            engagement = EngagementAgent(self.db, run_id)
            engagement_result = await engagement.execute()
            all_stats.update(engagement_result.stats)
            all_errors.extend(engagement_result.errors)

            # Mark completed
            self._update_status(run_id, "completed", all_stats, all_errors)

        except Exception as e:
            logger.exception(f"Pipeline run {run_id} failed")
            all_errors.append(str(e))
            self._update_status(run_id, "failed", all_stats, all_errors)

        # Return the final run record
        try:
            result = (
                self.db.table("ca_pipeline_runs")
                .select("*")
                .eq("id", run_id)
                .single()
                .execute()
            )
            return result.data
        except Exception as e:
            logger.error(f"Failed to fetch pipeline run {run_id}: {e}")
            return {"id": run_id, "status": "unknown", "error": str(e)}

    def _update_status(
        self,
        run_id: str,
        status: str,
        stats: dict | None = None,
        errors: list[str] | None = None,
    ):
        try:
            update = {"status": status}
            if stats is not None:
                # Ensure all values are JSON-safe primitives
                update["stats"] = {k: int(v) if isinstance(v, (int, float)) else str(v) for k, v in stats.items()}
            if errors is not None:
                update["error_log"] = [{"error": str(e)[:500]} for e in errors]
            if status in ("completed", "failed", "cancelled"):
                update["completed_at"] = datetime.now(timezone.utc).isoformat()
            self.db.table("ca_pipeline_runs").update(update).eq("id", run_id).execute()
        except Exception as e:
            logger.error(f"Failed to update pipeline status to {status}: {e}")
