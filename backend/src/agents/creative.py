"""CreativeAgent: Renders visual content from HTML templates and uploads to storage."""

import logging
import os
import tempfile
from pathlib import Path

from html2image import Html2Image
from jinja2 import Environment, FileSystemLoader

from src.agents.base import BaseAgent, AgentResult

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"

# Background color palette for stories
STORY_COLORS = [
    "linear-gradient(135deg, #667eea 0%, #764ba2 100%)",
    "linear-gradient(135deg, #f093fb 0%, #f5576c 100%)",
    "linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)",
    "linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)",
    "linear-gradient(135deg, #fa709a 0%, #fee140 100%)",
]


class CreativeAgent(BaseAgent):
    """Renders HTML templates to PNG and uploads to Supabase Storage."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.jinja = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)))
        self._tmp_dir = tempfile.mkdtemp(prefix="sambodh_creatives_")
        self.hti = Html2Image(output_path=self._tmp_dir, browser="chrome")

    async def execute(self, **kwargs) -> AgentResult:
        # Get content pieces that need visuals
        pieces = self._get_visual_pieces()
        if not pieces:
            return AgentResult(success=True, stats={"images_rendered": 0})

        total_images = 0
        errors = []

        for piece in pieces:
            try:
                image_urls = self._render_piece(piece)
                if image_urls:
                    # Patch content_body with image_urls
                    existing_body = piece.get("content_body", {})
                    existing_body["image_urls"] = image_urls
                    self.db.table("ca_content_pieces").update({
                        "content_body": existing_body,
                    }).eq("id", piece["id"]).execute()
                    total_images += len(image_urls)
            except Exception as e:
                msg = f"Error rendering creative for {piece['id']}: {e}"
                logger.error(msg)
                errors.append(msg)

        return AgentResult(
            success=len(errors) == 0,
            stats={"images_rendered": total_images},
            errors=errors,
        )

    def _get_visual_pieces(self) -> list[dict]:
        """Get content pieces that need visual rendering."""
        formats = ["ig_carousel", "ig_story", "yt_seo"]
        pieces = []
        for fmt in formats:
            result = (
                self.db.table("ca_content_pieces")
                .select("id, content_format, content_body, gs_paper, title")
                .eq("pipeline_run_id", self.run_id)
                .eq("content_format", fmt)
                .range(0, 499)
                .execute()
            )
            # Only process pieces without existing image_urls
            for p in result.data:
                body = p.get("content_body", {})
                if not body.get("image_urls"):
                    pieces.append(p)
        return pieces

    def _render_piece(self, piece: dict) -> list[str]:
        """Render a content piece to images. Returns list of local file paths."""
        fmt = piece["content_format"]
        body = piece.get("content_body", {})
        piece_id = piece["id"]

        if fmt == "ig_carousel":
            return self._render_carousel(piece_id, body, piece.get("gs_paper"))
        elif fmt == "yt_seo":
            return self._render_thumbnail(piece_id, body, piece.get("gs_paper"))
        elif fmt == "ig_story":
            return self._render_story(piece_id, body)
        return []

    def _render_carousel(self, piece_id: str, body: dict, gs_paper: str | None) -> list[str]:
        """Render Instagram carousel slides."""
        slides = body.get("slides", [])
        if not slides:
            return []

        template = self.jinja.get_template("carousel_slide.html")
        paths = []
        total = len(slides)

        for i, slide in enumerate(slides):
            html = template.render(
                heading=slide.get("heading", ""),
                body=slide.get("body", ""),
                gs_paper=gs_paper or "",
                slide_number=i + 1,
                total_slides=total,
            )
            filename = f"{piece_id[:8]}_carousel_{i+1}.png"
            self.hti.screenshot(html_str=html, save_as=filename, size=(1080, 1080))
            paths.append(os.path.join(self._tmp_dir, filename))

        # Upload and return URLs
        return [self._upload(p, piece_id) for p in paths if os.path.exists(p)]

    def _render_thumbnail(self, piece_id: str, body: dict, gs_paper: str | None) -> list[str]:
        """Render YouTube thumbnail."""
        template = self.jinja.get_template("youtube_thumbnail.html")
        html = template.render(
            title=body.get("thumbnail_text") or body.get("title", ""),
            subtitle=body.get("description", "")[:80] if body.get("description") else "",
            gs_paper=gs_paper or "",
        )
        filename = f"{piece_id[:8]}_thumbnail.png"
        self.hti.screenshot(html_str=html, save_as=filename, size=(1280, 720))
        path = os.path.join(self._tmp_dir, filename)
        if os.path.exists(path):
            return [self._upload(path, piece_id)]
        return []

    def _render_story(self, piece_id: str, body: dict) -> list[str]:
        """Render Instagram story frames."""
        frames = body.get("frames", [])
        if not frames:
            return []

        template = self.jinja.get_template("ig_story_frame.html")
        paths = []

        for i, frame in enumerate(frames):
            bg = frame.get("background", STORY_COLORS[i % len(STORY_COLORS)])
            # Convert simple color names to gradients
            if not bg.startswith("linear-gradient") and not bg.startswith("#"):
                color_map = {
                    "blue": "linear-gradient(135deg, #667eea 0%, #764ba2 100%)",
                    "red": "linear-gradient(135deg, #f5576c 0%, #ff6b6b 100%)",
                    "green": "linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)",
                    "purple": "linear-gradient(135deg, #a18cd1 0%, #fbc2eb 100%)",
                    "orange": "linear-gradient(135deg, #fa709a 0%, #fee140 100%)",
                }
                bg = color_map.get(bg.lower().replace("gradient ", ""), STORY_COLORS[i % len(STORY_COLORS)])

            html = template.render(
                text=frame.get("text", ""),
                background_color=bg,
                sticker_type=frame.get("sticker_type", ""),
            )
            filename = f"{piece_id[:8]}_story_{i+1}.png"
            self.hti.screenshot(html_str=html, save_as=filename, size=(1080, 1920))
            paths.append(os.path.join(self._tmp_dir, filename))

        return [self._upload(p, piece_id) for p in paths if os.path.exists(p)]

    def _upload(self, local_path: str, piece_id: str) -> str:
        """Upload image to Supabase Storage. Returns public URL."""
        filename = os.path.basename(local_path)
        storage_path = f"{self.run_id}/{piece_id}/{filename}"

        with open(local_path, "rb") as f:
            file_bytes = f.read()

        try:
            self.db.storage.from_("content-images").upload(
                storage_path, file_bytes,
                file_options={"content-type": "image/png"},
            )
        except Exception as e:
            # May already exist — try upsert
            if "Duplicate" in str(e) or "already exists" in str(e):
                self.db.storage.from_("content-images").update(
                    storage_path, file_bytes,
                    file_options={"content-type": "image/png"},
                )
            else:
                raise

        # Return public URL
        url = self.db.storage.from_("content-images").get_public_url(storage_path)
        return url
