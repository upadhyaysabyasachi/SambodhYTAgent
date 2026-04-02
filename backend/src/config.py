from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Supabase
    supabase_url: str
    supabase_service_role_key: str

    # LLM Providers
    openai_api_key: str
    groq_api_key: str = ""

    # Twitter/X (optional until Phase 5)
    twitter_api_key: str = ""
    twitter_api_secret: str = ""
    twitter_access_token: str = ""
    twitter_access_token_secret: str = ""
    twitter_bearer_token: str = ""

    # YouTube (optional until Phase 5)
    youtube_api_key: str = ""
    youtube_client_id: str = ""
    youtube_client_secret: str = ""

    # Instagram Graph API
    instagram_access_token: str = ""
    instagram_business_account_id: str = ""

    # YouTube OAuth
    youtube_refresh_token: str = ""

    # Pipeline
    pipeline_schedule_cron: str = "0 6 * * *"
    log_level: str = "INFO"

    # AI model defaults
    openai_model: str = "gpt-4o-mini"
    groq_model: str = "llama-3.3-70b-versatile"
    relevance_threshold: float = 0.7
    confidence_auto_approve: float = 0.85

    # Pipeline limits (cost control)
    max_articles: int = 10  # 0 = unlimited

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


# Lazy accessor — only resolves when actually accessed at runtime
class _SettingsProxy:
    def __getattr__(self, name: str):
        return getattr(get_settings(), name)


settings = _SettingsProxy()
