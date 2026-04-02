"""TwitterAgent: Generates Twitter/X content from mapped articles."""

import json

from src.agents.content.base_content import BaseContentAgent
from src.prompts.twitter import SYSTEM_PROMPT, TWEET_USER_PROMPT


class TwitterAgent(BaseContentAgent):
    platform = "twitter"

    def generate_content(self, article_data: dict) -> list[dict]:
        user_prompt = TWEET_USER_PROMPT.format(
            title=article_data["title"],
            summary=(article_data.get("summary") or article_data["content"][:1000]),
            gs_paper=article_data.get("gs_paper", "General"),
            syllabus_tags=json.dumps(article_data.get("syllabus_tags", [])),
        )

        result = self.call_llm_json(
            system=SYSTEM_PROMPT,
            user=user_prompt,
            temperature=0.7,
        )

        pieces = []

        # Standalone tweet
        if "tweet" in result:
            pieces.append({
                "content_format": "tweet",
                "title": article_data["title"],
                "content_body": result["tweet"],
            })

        # Thread
        if "thread" in result:
            pieces.append({
                "content_format": "thread",
                "title": article_data["title"],
                "content_body": result["thread"],
            })

        return pieces
