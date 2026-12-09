from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path
# from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    memorylens_mode: str = "cpu"
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    database_url: str = "sqlite:///./memorylens.db"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret_key: str = "development-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 30
    cors_origins: str = "http://localhost:5173"

    hf_vision_model: str = "google/gemma-4-E4B-it"

    gemini_api_key: str = ""
    gemini_model: str = ""

    hf_token: str = ""
    replicate_api_token: str = ""
    openrouter_api_key: str = ""
    anthropic_api_key: str = ""
    vision_provider: str = "hf"
    clip_model: str = "openai/clip-vit-base-patch32"
    clip_endpoint_url: str = ""
    blip_model: str = "Salesforce/blip-image-captioning-base"
    blip_endpoint_url: str = ""
    whisper_model: str = "openai/whisper-small"
    whisper_endpoint_url: str = ""
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_endpoint_url: str = ""
    story_provider: str = "local_demo"
    story_model: str = "google/gemma-4-E4B-it"

    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "ap-south-1"
    aws_s3_bucket: str = ""
    s3_required: bool = False

    frontend_url: str = "http://localhost:5173"
    backend_url: str = "http://localhost:8000"


settings = Settings()


