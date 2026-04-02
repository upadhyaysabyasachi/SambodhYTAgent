"""FetcherAgent: Pulls news from RSS feeds and stores in articles table."""

import logging
from datetime import datetime, timezone

import feedparser
import httpx
from newspaper import Article as NewsArticle

from src.agents.base import BaseAgent, AgentResult
from src.utils.rss import RSS_FEEDS, should_skip_entry, is_hindi_text

logger = logging.getLogger(__name__)

# Source name mapping
SOURCE_NAMES = {
    "the_hindu": "The Hindu",
    "indian_express": "Indian Express",
    "pib": "PIB",
}


class FetcherAgent(BaseAgent):
    """Fetches articles from RSS feeds and stores them in the articles table."""

    async def execute(self, sources: list[str] | None = None, max_articles: int = 0, **kwargs) -> AgentResult:
        sources = sources or list(RSS_FEEDS.keys())
        total_fetched = 0
        total_new = 0
        total_skipped = 0
        errors = []

        for source_key in sources:
            if max_articles and total_new >= max_articles:
                break

            if source_key not in RSS_FEEDS:
                errors.append(f"Unknown source: {source_key}")
                continue

            feeds = RSS_FEEDS[source_key]
            source_name = SOURCE_NAMES.get(source_key, source_key)

            for feed_url in feeds:
                if max_articles and total_new >= max_articles:
                    break
                try:
                    remaining = (max_articles - total_new) if max_articles else 0
                    fetched, new, skipped = await self._process_feed(
                        feed_url, source_name, max_new=remaining
                    )
                    total_fetched += fetched
                    total_new += new
                    total_skipped += skipped
                except Exception as e:
                    msg = f"Error processing feed {feed_url}: {e}"
                    logger.error(msg)
                    errors.append(msg)

        return AgentResult(
            success=len(errors) == 0,
            stats={
                "articles_fetched": total_fetched,
                "articles_new": total_new,
                "articles_skipped": total_skipped,
            },
            errors=errors,
        )

    async def _process_feed(
        self, feed_url: str, source_name: str, max_new: int = 0
    ) -> tuple[int, int, int]:
        """Process a single RSS feed. Returns (fetched, new, skipped)."""
        logger.info(f"Fetching feed: {feed_url}")

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(feed_url, follow_redirects=True)
            response.raise_for_status()

        feed = feedparser.parse(response.text)
        fetched = len(feed.entries)
        new = 0
        skipped = 0

        for entry in feed.entries:
            if max_new and new >= max_new:
                break

            if should_skip_entry(entry, source=source_name):
                skipped += 1
                continue

            url = entry.get("link", "")
            if not url:
                skipped += 1
                continue

            # Extract full article content
            title = entry.get("title", "").strip()
            content = await self._extract_content(url)

            # Post-download Hindi check (catches cases where RSS title was English but body is Hindi)
            if content and is_hindi_text(content[:500]):
                skipped += 1
                continue
            section = self._extract_section(entry)
            published_at = entry.get("published", "")

            # Insert into articles table (ON CONFLICT DO NOTHING for dedup)
            article_data = {
                "title": title,
                "content": content or entry.get("summary", ""),
                "source": source_name,
                "url": url,
                "section": section,
                "is_political": False,
                "scraped_at": datetime.now(timezone.utc).isoformat(),
                "metadata": {
                    "published_at": published_at,
                    "feed_url": feed_url,
                    "tags": [t.get("term", "") for t in entry.get("tags", [])],
                },
            }

            try:
                # Check if article already exists
                existing = (
                    self.db.table("articles")
                    .select("id")
                    .eq("url", url)
                    .execute()
                )

                if existing.data:
                    article_id = existing.data[0]["id"]
                else:
                    # Insert new article
                    result = (
                        self.db.table("articles")
                        .insert(article_data)
                        .execute()
                    )
                    if not result.data:
                        continue
                    article_id = result.data[0]["id"]

                # Create ca_article_processing record (ignore if exists)
                try:
                    self.db.table("ca_article_processing").insert({
                        "article_id": article_id,
                        "pipeline_run_id": self.run_id,
                        "processing_status": "fetched",
                    }).execute()
                    new += 1
                except Exception:
                    pass  # Duplicate (article_id, pipeline_run_id) — skip

            except Exception as e:
                logger.warning(f"Error inserting article {url}: {e}")

        logger.info(
            f"Feed {feed_url}: {fetched} entries, {new} new, {skipped} skipped"
        )
        return fetched, new, skipped

    async def _extract_content(self, url: str) -> str | None:
        """Extract full article text using newspaper3k."""
        try:
            article = NewsArticle(url)
            article.download()
            article.parse()
            return article.text if article.text else None
        except Exception as e:
            logger.debug(f"Could not extract content from {url}: {e}")
            return None

    def _extract_section(self, entry: dict) -> str | None:
        """Extract section/category from RSS entry."""
        tags = entry.get("tags", [])
        if tags:
            return tags[0].get("term", None)
        return None
