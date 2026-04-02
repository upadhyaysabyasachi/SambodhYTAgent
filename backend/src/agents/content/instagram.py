"""InstagramAgent: Generates Instagram carousels, reels, stories from mapped articles."""

import json

from src.agents.content.base_content import BaseContentAgent
from src.prompts.instagram import SYSTEM_PROMPT, INSTAGRAM_USER_PROMPT


class InstagramAgent(BaseContentAgent):
    platform = "instagram"

    def generate_content(self, article_data: dict) -> list[dict]:
        user_prompt = INSTAGRAM_USER_PROMPT.format(
            title=article_data["title"],
            summary=(article_data.get("summary") or article_data["content"][:1500]),
            gs_paper=article_data.get("gs_paper", "General"),
            syllabus_tags=json.dumps(article_data.get("syllabus_tags", [])),
        )

        result = self.call_llm_json(
            system=SYSTEM_PROMPT,
            user=user_prompt,
            temperature=0.7,
        )

        pieces = []

        # Carousel
        if "carousel" in result:
            pieces.append({
                "content_format": "ig_carousel",
                "title": article_data["title"],
                "content_body": result["carousel"],
            })

        # Reel script
        if "reel" in result:
            pieces.append({
                "content_format": "ig_reel_script",
                "title": f"[REEL] {article_data['title']}",
                "content_body": result["reel"],
            })

        # Story
        if "story" in result:
            pieces.append({
                "content_format": "ig_story",
                "title": article_data["title"],
                "content_body": result["story"],
            })

        return pieces
