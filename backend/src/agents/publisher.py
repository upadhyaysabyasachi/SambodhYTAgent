"""PublisherAgent: Publishes approved content to Twitter, YouTube, Instagram."""

import logging
from datetime import datetime, timezone

import httpx
import tweepy

from src.agents.base import BaseAgent, AgentResult
from src.config import settings

logger = logging.getLogger(__name__)


class PublisherAgent(BaseAgent):
    """Publishes approved content pieces to social media platforms."""

    async def execute(self, content_id: str | None = None, platform: str | None = None, **kwargs) -> AgentResult:
        """Publish a single piece or all approved pieces."""
        if content_id:
            return await self._publish_single(content_id, platform, **kwargs)
        return await self._publish_all_approved()

    async def _publish_single(self, content_id: str, platform: str | None = None, **kwargs) -> AgentResult:
        """Publish a single content piece."""
        piece = (
            self.db.table("ca_content_pieces")
            .select("*")
            .eq("id", content_id)
            .single()
            .execute()
        ).data

        if not piece:
            return AgentResult(success=False, errors=["Content piece not found"])

        if piece["status"] not in ("approved", "draft"):
            return AgentResult(success=False, errors=[f"Content status is '{piece['status']}', must be 'approved'"])

        target_platform = platform or piece["platform"]
        try:
            result = await self._dispatch(piece, target_platform, **kwargs)
            return AgentResult(success=True, stats={"published": 1}, data=result)
        except Exception as e:
            return AgentResult(success=False, errors=[str(e)])

    async def _publish_all_approved(self) -> AgentResult:
        """Publish all approved content pieces."""
        pieces = (
            self.db.table("ca_content_pieces")
            .select("*")
            .eq("status", "approved")
            .range(0, 99)
            .execute()
        ).data

        published = 0
        errors = []
        for piece in pieces:
            try:
                await self._dispatch(piece, piece["platform"])
                published += 1
            except Exception as e:
                errors.append(f"{piece['id'][:8]}: {e}")

        return AgentResult(
            success=len(errors) == 0,
            stats={"published": published, "failed": len(errors)},
            errors=errors,
        )

    async def _dispatch(self, piece: dict, platform: str, **kwargs) -> dict:
        """Route to platform-specific publisher."""
        # Update piece status
        self.db.table("ca_content_pieces").update({"status": "publishing"}).eq("id", piece["id"]).execute()

        try:
            if platform == "twitter":
                result = await self._publish_twitter(piece)
            elif platform == "youtube":
                result = await self._publish_youtube(piece, **kwargs)
            elif platform == "instagram":
                result = await self._publish_instagram(piece)
            else:
                raise ValueError(f"Unknown platform: {platform}")

            # Mark published
            self.db.table("ca_content_pieces").update({"status": "published"}).eq("id", piece["id"]).execute()

            # Record publication
            self._record(piece["id"], platform, result)
            return result

        except Exception as e:
            self.db.table("ca_content_pieces").update({"status": "failed"}).eq("id", piece["id"]).execute()
            self._record(piece["id"], platform, {}, status="failed", error=str(e))
            raise

    # --- Twitter ---
    async def _publish_twitter(self, piece: dict) -> dict:
        """Publish tweet or thread to Twitter/X."""
        if not settings.twitter_bearer_token:
            raise ValueError("Twitter bearer token not configured")

        client = tweepy.Client(
            bearer_token=settings.twitter_bearer_token,
            consumer_key=settings.twitter_api_key,
            consumer_secret=settings.twitter_api_secret,
            access_token=settings.twitter_access_token,
            access_token_secret=settings.twitter_access_token_secret,
        )
        body = piece.get("content_body", {})
        fmt = piece["content_format"]

        if fmt == "tweet":
            text = body.get("text", "")
            hashtags = body.get("hashtags", [])
            full_text = f"{text}\n\n{' '.join(hashtags)}" if hashtags else text
            response = client.create_tweet(text=full_text[:280])
            tweet_id = response.data["id"]
            return {
                "tweet_id": tweet_id,
                "url": f"https://x.com/i/status/{tweet_id}",
            }

        elif fmt == "thread":
            tweets = body.get("tweets", [])
            hashtags = body.get("hashtags", [])
            tweet_ids = []
            reply_to = None

            for i, t in enumerate(tweets):
                text = t.get("text", "")
                # Add hashtags to last tweet
                if i == len(tweets) - 1 and hashtags:
                    text = f"{text}\n\n{' '.join(hashtags)}"
                response = client.create_tweet(
                    text=text[:280],
                    in_reply_to_tweet_id=reply_to,
                )
                tid = response.data["id"]
                tweet_ids.append(tid)
                reply_to = tid

            return {
                "tweet_ids": tweet_ids,
                "thread_url": f"https://x.com/i/status/{tweet_ids[0]}",
            }

        raise ValueError(f"Cannot publish {fmt} to Twitter")

    # --- YouTube ---
    async def _publish_youtube(self, piece: dict, video_id: str | None = None, **kwargs) -> dict:
        """Update YouTube video metadata and thumbnail."""
        if not video_id:
            raise ValueError("video_id is required for YouTube publishing")

        if not settings.youtube_api_key:
            raise ValueError("YouTube API key not configured")

        from googleapiclient.discovery import build

        youtube = build("youtube", "v3", developerKey=settings.youtube_api_key)
        body = piece.get("content_body", {})

        # Update video metadata
        update_body = {
            "id": video_id,
            "snippet": {
                "title": body.get("title", piece.get("title", "")),
                "description": body.get("description", ""),
                "tags": body.get("tags", []),
                "categoryId": "27",  # Education
            },
        }

        youtube.videos().update(part="snippet", body=update_body).execute()

        # Upload thumbnail if available
        image_urls = body.get("image_urls", [])
        if image_urls:
            async with httpx.AsyncClient() as client:
                img_response = await client.get(image_urls[0])
                if img_response.status_code == 200:
                    import tempfile, os
                    from googleapiclient.http import MediaFileUpload
                    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
                    tmp.write(img_response.content)
                    tmp.close()
                    media = MediaFileUpload(tmp.name, mimetype="image/png")
                    youtube.thumbnails().set(videoId=video_id, media_body=media).execute()
                    os.unlink(tmp.name)

        return {
            "video_id": video_id,
            "url": f"https://www.youtube.com/watch?v={video_id}",
        }

    # --- Instagram ---
    async def _publish_instagram(self, piece: dict) -> dict:
        """Publish to Instagram via Graph API."""
        if not settings.instagram_access_token or not settings.instagram_business_account_id:
            raise ValueError("Instagram access token and business account ID required")

        body = piece.get("content_body", {})
        image_urls = body.get("image_urls", [])
        caption = body.get("caption", piece.get("title", ""))
        hashtags = body.get("hashtags", [])
        full_caption = f"{caption}\n\n{' '.join(hashtags)}" if hashtags else caption
        ig_id = settings.instagram_business_account_id
        token = settings.instagram_access_token

        async with httpx.AsyncClient() as client:
            if len(image_urls) > 1:
                # Carousel post
                children_ids = []
                for url in image_urls[:10]:  # Max 10 images
                    resp = await client.post(
                        f"https://graph.facebook.com/v18.0/{ig_id}/media",
                        params={
                            "image_url": url,
                            "is_carousel_item": "true",
                            "access_token": token,
                        },
                    )
                    resp.raise_for_status()
                    children_ids.append(resp.json()["id"])

                # Create carousel container
                resp = await client.post(
                    f"https://graph.facebook.com/v18.0/{ig_id}/media",
                    params={
                        "media_type": "CAROUSEL",
                        "children": ",".join(children_ids),
                        "caption": full_caption[:2200],
                        "access_token": token,
                    },
                )
                resp.raise_for_status()
                container_id = resp.json()["id"]

            elif len(image_urls) == 1:
                # Single image post
                resp = await client.post(
                    f"https://graph.facebook.com/v18.0/{ig_id}/media",
                    params={
                        "image_url": image_urls[0],
                        "caption": full_caption[:2200],
                        "access_token": token,
                    },
                )
                resp.raise_for_status()
                container_id = resp.json()["id"]
            else:
                raise ValueError("No image_urls available for Instagram post")

            # Publish
            resp = await client.post(
                f"https://graph.facebook.com/v18.0/{ig_id}/media_publish",
                params={"creation_id": container_id, "access_token": token},
            )
            resp.raise_for_status()
            post_id = resp.json()["id"]

        return {
            "post_id": post_id,
            "url": f"https://www.instagram.com/p/{post_id}/",
        }

    # --- Recording ---
    def _record(self, content_piece_id: str, platform: str, result: dict,
                status: str = "published", error: str | None = None):
        """Record publication in ca_publications."""
        self.db.table("ca_publications").insert({
            "content_piece_id": content_piece_id,
            "platform": platform,
            "platform_post_id": result.get("tweet_id") or result.get("video_id") or result.get("post_id"),
            "platform_post_url": result.get("url") or result.get("thread_url"),
            "platform_metadata": result,
            "status": status,
            "error_message": error,
            "published_at": datetime.now(timezone.utc).isoformat() if status == "published" else None,
        }).execute()
