"""YouTubeAgent: Generates YouTube scripts, SEO, slides from mapped articles."""

import json

from src.agents.content.base_content import BaseContentAgent
from src.prompts.youtube import SYSTEM_PROMPT, SCRIPT_USER_PROMPT


class YouTubeAgent(BaseContentAgent):
    platform = "youtube"

    def generate_content(self, article_data: dict) -> list[dict]:
        user_prompt = SCRIPT_USER_PROMPT.format(
            title=article_data["title"],
            summary=(article_data.get("summary") or article_data["content"][:2000]),
            gs_paper=article_data.get("gs_paper", "General"),
            syllabus_tags=json.dumps(article_data.get("syllabus_tags", [])),
            key_concepts=json.dumps(article_data.get("key_concepts", [])),
        )

        result = self.call_llm_json(
            system=SYSTEM_PROMPT,
            user=user_prompt,
            temperature=0.7,
            max_tokens=8192,
        )

        pieces = []

        # Full video script
        if "script" in result:
            pieces.append({
                "content_format": "yt_script",
                "title": result.get("seo", {}).get("title", article_data["title"]),
                "content_body": result["script"],
            })

        # Shorts script
        if "shorts_script" in result:
            pieces.append({
                "content_format": "yt_shorts_script",
                "title": f"[SHORT] {article_data['title']}",
                "content_body": result["shorts_script"],
            })

        # SEO metadata
        if "seo" in result:
            pieces.append({
                "content_format": "yt_seo",
                "title": result["seo"].get("title", article_data["title"]),
                "content_body": result["seo"],
            })

        # Slides
        if "slides" in result:
            slides_body = {"slides": result["slides"]}
            if "filmora_notes" in result:
                slides_body["filmora_notes"] = result["filmora_notes"]
            pieces.append({
                "content_format": "yt_slides",
                "title": article_data["title"],
                "content_body": slides_body,
            })

        return pieces
