import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from openai import OpenAI, APIError as OpenAIError
from supabase import Client

from src.config import settings

logger = logging.getLogger(__name__)


@dataclass
class AgentResult:
    success: bool
    data: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)


class BaseAgent(ABC):
    """Base class for all content agent pipeline agents."""

    def __init__(self, db: Client, run_id: str):
        self.db = db
        self.run_id = run_id
        self._openai = OpenAI(api_key=settings.openai_api_key, timeout=120.0)
        self._groq = None
        if settings.groq_api_key:
            self._groq = OpenAI(
                api_key=settings.groq_api_key,
                base_url="https://api.groq.com/openai/v1",
                timeout=60.0,
            )
        # OpenAI primary, Groq fallback
        self._primary = self._openai
        self._primary_model = settings.openai_model
        self._fallback = self._groq
        self._fallback_model = settings.groq_model if self._groq else None
        self.logger = logging.getLogger(self.__class__.__name__)

    @abstractmethod
    async def execute(self, **kwargs) -> AgentResult:
        pass

    def call_llm(
        self,
        system: str,
        user: str,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.3,
        max_retries: int = 3,
    ) -> str:
        """Call primary LLM with retries (for rate limits), fall back to secondary on non-rate errors."""
        import time

        primary_model = model or self._primary_model
        last_error = None

        for attempt in range(max_retries):
            try:
                response = self._primary.chat.completions.create(
                    model=primary_model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                )
                return response.choices[0].message.content
            except Exception as e:
                last_error = e
                error_str = str(e)
                # Retry on rate limits with exponential backoff
                if "429" in error_str or "rate" in error_str.lower():
                    wait = (attempt + 1) * 15  # 15s, 30s, 45s
                    self.logger.warning(f"Rate limited ({primary_model}), waiting {wait}s (attempt {attempt+1}/{max_retries})")
                    time.sleep(wait)
                    continue
                # Non-rate error — break and try fallback
                self.logger.warning(f"Primary ({primary_model}) failed: {e}")
                break

        # Fallback on non-rate errors only
        if self._fallback:
            fallback_model = self._fallback_model
            try:
                self.logger.info(f"Falling back to {fallback_model}")
                response = self._fallback.chat.completions.create(
                    model=fallback_model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                )
                return response.choices[0].message.content
            except Exception as fallback_err:
                self.logger.error(f"Fallback ({fallback_model}) also failed: {fallback_err}")
                raise fallback_err

        raise last_error

    def call_llm_json(
        self,
        system: str,
        user: str,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.3,
    ) -> dict | list:
        """Call LLM and parse JSON response."""
        raw = self.call_llm(system, user, model, max_tokens, temperature)
        # Strip markdown code fences if present
        text = raw.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
        if text.endswith("```"):
            text = text[: text.rfind("```")]
        return json.loads(text.strip())

    def update_pipeline_status(self, status: str, stats: dict | None = None):
        """Update the pipeline run status and optional stats."""
        update = {"status": status}
        if stats:
            update["stats"] = stats
        if status in ("completed", "failed", "cancelled"):
            from datetime import datetime, timezone
            update["completed_at"] = datetime.now(timezone.utc).isoformat()
        self.db.table("ca_pipeline_runs").update(update).eq("id", self.run_id).execute()
